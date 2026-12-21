"""Proportional optical-size alternates with the surrounding font size fixed."""
import argparse
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_context as ctx
import d1_exact as exact
from d1_exact_cases import TARGET
import d1_population as pop
import d1_real_samples as samples
import d1_upright as upright

DESIGN_SIZES = (20, 18, 16)
DESIGN_BASE = 22
OPTICAL = {f'extra{px}': px for px in DESIGN_SIZES}
ALTERNATES = ('narrow', 'extra', *OPTICAL)
MODES = ('control', *ALTERNATES)
PANEL_MODES = ('extra', *OPTICAL)
DENSE = '雅摩编戈掷警'
require = ctx.require


def add_optical_glyphs(control):
    """Append unencoded proportional extra20/18/16 glyphs to a no-GSUB face."""
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    font = TTFont(BytesIO(control), recalcTimestamp=False)
    require('GSUB' not in font, 'Optical expansion requires a no-GSUB control face')
    use_cff = 'CFF ' in font
    require(use_cff != ('glyf' in font), 'Expected one supported outline format')
    order = font.getGlyphOrder().copy()
    require(not any(g.endswith(tuple(f'.{k}' for k in OPTICAL)) for g in order),
            'Font already has optical outlines')
    glyph_set = font.getGlyphSet()
    horizontal = font['hmtx'].metrics
    source_names = [name for name in order if name.endswith('.extra')]
    require(source_names, 'Expected existing extra outlines')
    if use_cff:
        top = font['CFF '].cff.topDictIndex[0]
        require(not hasattr(top, 'ROS'), 'Expected the existing non-CID upright prototype')
        charstrings = top.CharStrings
    else:
        glyf = font['glyf']

    for source in source_names:
        bounds = BoundsPen(glyph_set)
        glyph_set[source].draw(bounds)
        pivot = (bounds.bounds[1] + bounds.bounds[3]) / 2 if bounds.bounds else 0
        for mode, design in OPTICAL.items():
            ratio = design / DESIGN_BASE
            transform = Transform(xx=ratio, yy=ratio, dy=pivot * (1 - ratio))
            name = f'{source.removesuffix(".extra")}.{mode}'
            advance, lsb = horizontal[source]
            advance = otRound(advance * ratio)
            if use_cff:
                pen = T2CharStringPen(advance, glyph_set)
                glyph_set[source].draw(TransformPen(pen, transform))
                charstring = pen.getCharString(private=top.Private, globalSubrs=top.GlobalSubrs)
                if charstrings.charStringsAreIndexed:
                    index = charstrings.charStringsIndex
                    charstrings.charStrings[name] = len(index)
                    index.append(charstring)
                else:
                    charstrings[name] = charstring
                horizontal[name] = advance, otRound(lsb * ratio)
            else:
                pen = TTGlyphPen(glyph_set)
                glyph_set[source].draw(TransformPen(pen, transform))
                glyph = pen.glyph()
                glyf[name] = glyph
                glyph.recalcBounds(glyf)
                horizontal[name] = advance, getattr(glyph, 'xMin', 0)
            if 'vmtx' in font:
                font['vmtx'].metrics[name] = font['vmtx'].metrics[source]
            order.append(name)
    font.setGlyphOrder(order)
    if use_cff:
        top.charset = order
        font['maxp'].numGlyphs = len(order)
    encoded = upright.save_font(font)
    with TTFont(BytesIO(control), lazy=True) as original, TTFont(BytesIO(encoded), lazy=True) as augmented:
        for table in ('cmap', 'GPOS', 'OS/2'):
            require((table in original) == (table in augmented)
                    and (table not in original or original.reader[table] == augmented.reader[table]),
                    f'Optical glyph expansion changed {table}')
        for key in ('ascent', 'descent', 'lineGap'):
            require(getattr(original['hhea'], key) == getattr(augmented['hhea'], key),
                    f'Optical glyph expansion changed hhea {key}')
        require(augmented.getGlyphOrder()[:len(original.getGlyphOrder())] == original.getGlyphOrder(),
                'Optical glyph expansion moved existing glyphs')
    return encoded


def build_from_expanded(expanded, mapping):
    """Apply the same exact-run guards to a previously expanded control face."""
    with patch.object(exact, 'ALTERNATES', ALTERNATES), patch.object(pop, 'REFS', MODES):
        return exact.build_exact(expanded, mapping)


def build_optical(control, mapping):
    """Return a single font containing the requested exact-title width selections."""
    return build_from_expanded(add_optical_glyphs(control), mapping)


def optical_references(expanded):
    """Render reference optical tiers with unconditional GSUB and shared cmap."""
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.ttLib import TTFont

    refs = {'control': expanded}
    for mode in ALTERNATES:
        face = TTFont(BytesIO(expanded), recalcTimestamp=False, recalcBBoxes=False)
        inventory = set(face.getGlyphOrder())
        names = sorted({name for name in face.getBestCmap().values() if f'{name}.{mode}' in inventory})
        base = ' '.join(names)
        alternates = ' '.join(f'{name}.{mode}' for name in names)
        feature = ('languagesystem DFLT dflt; languagesystem hani dflt; languagesystem latn dflt;\n'
                   f'feature calt {{ sub [{base}] by [{alternates}]; }} calt;')
        addOpenTypeFeaturesFromString(face, feature, tables=['GSUB'])
        refs[mode] = upright.save_font(face)
    return refs


def paper_samples():
    historical, _chars, _probe = ctx.experiment_samples()
    extreme = {row['n']: row['text'] for row in samples.read_samples() if row['category'] == 'extreme'}
    require(len(historical) == 7 and len(extreme) == 6, 'Fixed pilot cohort changed')
    require(not set(historical) & set(extreme), 'Historical and extreme cases overlap')
    return {**historical, **extreme}, set(historical)


def measure(sdl, ttf, refs, shaped, originals, optical, titles, px):
    draw = ctx.renderer(sdl, ttf)
    with ExitStack() as stack:
        all_faces = {**refs, **{f'old_{mode}': originals[mode] for mode in pop.REFS},
                     **{f'shaped_{mode}': face for mode, face in shaped.items()}, 'optical': optical}
        handles = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                   for mode, blob in all_faces.items()}

        def render(mode, text):
            return ctx.measured(ttf, draw, handles[mode], text)

        rows, figures, unconditional_differences = {}, {}, {}
        for n, text in titles.items():
            raster = {mode: render(mode, text) for mode in handles}
            for mode in pop.REFS:
                require(raster[mode] == raster[f'old_{mode}'], f'Prior mode changed pixels: {n} {px} {mode}')
            panel = {mode: raster[f'shaped_{mode}'] if mode in shaped else raster[mode]
                     for mode in MODES}
            unconditional_differences[n] = [mode for mode in OPTICAL if panel[mode] != raster[mode]]
            require(all(len(panel[mode][0]) == len(raster[mode][0]) for mode in MODES),
                    f'Optical reference differs in width: {n} {px}')
            refs_by_width = [len(panel[mode][0]) for mode in PANEL_MODES]
            require(refs_by_width == sorted(refs_by_width, reverse=True), f'Unexpected width ordering: {n}')
            heights = {len(raster[mode]) for mode in MODES}
            require(len(heights) == 1, f'Optical tier changed line height: {n}')
            rows[n] = {mode: upright.raster_metrics(panel[mode]) for mode in MODES}
            figures[n] = {mode: panel[mode] for mode in PANEL_MODES}

        dense = {mode: {ch: render(f'shaped_{mode}' if mode in shaped else mode, ch) for ch in DENSE}
                 for mode in PANEL_MODES}
        dense_metrics = {mode: {ch: upright.raster_metrics(img) for ch, img in chars.items()}
                         for mode, chars in dense.items()}
        examples = {}
        for index, (n, text) in enumerate(titles.items()):
            mode = MODES[index % len(MODES)]
            actual = render('optical', text)
            reference = f'shaped_{mode}' if mode in shaped else mode
            require(actual == render(reference, text), f'Optical exact match missed: {n}, {px}')
            examples[n] = mode
        negatives = ('A' + TARGET, TARGET + 'A', TARGET + TARGET, TARGET[:8],
                     TARGET[8:], '\U0010FFFF' + TARGET)
        for text in negatives:
            require(render('optical', text) == render('control', text), 'Optical boundary false hit')
        no_hint_mismatches = []
        with ExitStack() as unhinted:
            for mode in OPTICAL:
                regular = unhinted.enter_context(ctx.font_handle(sdl, ttf, refs[mode], px))
                contextual = unhinted.enter_context(ctx.font_handle(sdl, ttf, shaped[mode], px))
                ttf.TTF_SetFontHinting(regular, 3)
                ttf.TTF_SetFontHinting(contextual, 3)
                for n, text in titles.items():
                    if ctx.measured(ttf, draw, regular, text) != ctx.measured(ttf, draw, contextual, text):
                        no_hint_mismatches.append([n, mode])
    return dict(titles=rows, dense=dense_metrics, exact_modes=examples,
                exact_boundary_controls=len(negatives), unconditional_light_hint_differences=unconditional_differences,
                unconditional_no_hint_mismatches=no_hint_mismatches), figures, dense


def sheet(figures, dense, caption, label, px):
    column, start = 568, 15
    width = 2 * column + 2 * start
    row_h = 65 if px == 33 else 49
    top = 46
    dense_y = top + len(figures) * (2 * row_h + 5) + 17
    height = dense_y + 26 + len(dense) * row_h + 9
    base, shade = (23, 33, 44), (30, 44, 58)
    white, mint = (240, 240, 234), (163, 228, 209)
    canvas = [bytearray(bytes(base) * width) for _ in range(height)]

    def paint(raster, x, y, ink=white):
        require(x >= 0 and x + len(raster[0]) <= width and y + len(raster) <= height, 'Sheet overflow')
        for j, row in enumerate(raster):
            target = canvas[y + j]
            for i, alpha in enumerate(row):
                if alpha:
                    k = (x + i) * 3
                    for channel, value in enumerate(ink):
                        target[k + channel] = (target[k + channel] * (255 - alpha) + value * alpha) // 255

    paint(label(f'{caption}   /   SDL {px} px   /   native pixels'), start, 12, mint)
    labels = {'extra': 'Base extra', **{mode: f'Design {sz}' for mode, sz in OPTICAL.items()}}
    for j, (n, panel) in enumerate(figures.items()):
        y = top + j * (2 * row_h + 5)
        if j % 2 == 0:
            for row in canvas[y:y + 2 * row_h]:
                row[:] = bytes(shade) * width
        for i, (mode, raster) in enumerate(panel.items()):
            x = start + (i % 2) * column
            yi = y + (i // 2) * row_h
            caption = f'{n}   {labels[mode]}' if i == 0 else labels[mode]
            paint(label(f'{caption}   {len(raster[0])} px'), x, yi + 1)
            require(len(raster[0]) <= column - 8, 'Raster exceeds panel')
            paint(raster, x, yi + row_h - len(raster) - 3)
    paint(label('Dense characters at the same SDL size'), start, dense_y, mint)
    for index, (mode, chars) in enumerate(dense.items()):
        y = dense_y + 23 + row_h * index
        paint(label(labels[mode]), start, y + 12)
        for i, raster in enumerate(chars.values()):
            paint(raster, start + 120 + i * 55, y + row_h - len(raster) - 3)
    return ctx.png(canvas)


def experiment(sources):
    import fontTools

    corpus, statistics = pop.population()
    chars = set('A ' + ''.join(row.text for row in corpus))
    titles, original = paper_samples()
    faces = pop.build_population_faces(sources, chars)
    label_blob = (ctx.p.FONT_DIR / 'LiberationSans-Bold.ttf').read_bytes()
    sdl, ttf = ctx.bind_game(ctx.p.GAME)
    result = dict(build=25892462, live=False, population=statistics['deduplicated_titles'],
                  fonttools=fontTools.__version__, codepoints=len(chars), design_base=DESIGN_BASE,
                  dll_sha256=ctx.DLL_HASHES,
                  source_sha256={name: ctx.sha(blob) for name, blob in sources.items()},
                  optical_designs=OPTICAL, raster_sizes=pop.SIZES,
                  cohort={n: dict(text=text, source='original' if n in original else 'extreme')
                          for n, text in titles.items()}, families={})
    files = {}
    require(ttf.TTF_Init() == 0, 'SDL_ttf init failed')
    try:
        with ctx.font_handle(sdl, ttf, label_blob, 13) as label_handle:
            draw = ctx.renderer(sdl, ttf)
            for family, originals in faces.items():
                expanded = add_optical_glyphs(originals['control'])
                refs = optical_references(expanded)
                witnesses = {*titles.values(), *DENSE}
                shaped = {mode: build_from_expanded(expanded, {text: mode for text in witnesses})
                          for mode in OPTICAL}
                chosen = {text: MODES[i % len(MODES)] for i, text in enumerate(titles.values())}
                optical = build_from_expanded(expanded, chosen)
                note = result['families'][family] = dict(
                    control_size=len(originals['control']), expanded_size=len(expanded),
                    example_font_size=len(optical), sizes={},
                )
                for px in pop.SIZES:
                    info, figures, dense = measure(sdl, ttf, refs, shaped, originals, optical, titles, px)
                    image = sheet(figures, dense, family, lambda text: draw(label_handle, text), px)
                    info['image_sha256'] = ctx.sha(image)
                    note['sizes'][px] = info
                    files[f'd1-optical-{family}-{px}.png'] = image
    finally:
        ttf.TTF_Quit()
    files['d1-optical.json'] = (json.dumps(result, ensure_ascii=False, indent=2) + '\n').encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', type=Path, required=True, help='Three verified upstream ZIPs')
    parser.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    for name, data in experiment(upright.load_sources(args.archives)).items():
        path = HERE / name
        require(path.resolve() == path and not path.is_symlink(), f'Unsafe output: {name}')
        if args.record:
            path.write_bytes(data)
        else:
            require(path.read_bytes() == data, f'Archive differs: {name}')
        print(name, ctx.sha(data))


if __name__ == '__main__':
    main()
