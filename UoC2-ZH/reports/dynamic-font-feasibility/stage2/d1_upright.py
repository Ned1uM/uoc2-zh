"""Upright three-width CFF experiment for the game-shipped Windows SDL_ttf."""
import argparse
from contextlib import ExitStack
import ctypes as ct
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_compressed as static
import d1_context as ctx

FAMILY = 'D1 Upright Trial'
THRESHOLDS = {'narrow': 14, 'extra': 17}
EXTRA_SCALE = 0.85
MODES = ('control', 'narrow', 'extra')
DENSE = '雅斯摩编装缺'
SPACE_PROBE = '第101“的里雅斯特”摩托化步兵师'
require = ctx.require


def load_sources(archives=None):
    """Read and verify pinned public release archives in memory."""
    sources = {key: static.upstream(pin, archives)[0] for key, pin in static.FONTS.items()}
    smiley_archive = Path(archives) / ctx.ARCHIVES['smiley'][2] if archives is not None else None
    sources['smiley'] = ctx.load_source(smiley_archive)
    return sources


def source_coverage(blob):
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(blob), lazy=True) as font:
        return {chr(cp) for cp, glyph in font.getBestCmap().items() if glyph != '.notdef'}


def save_font(font):
    out = BytesIO()
    font.save(out)
    return out.getvalue()


def build_faces(sources, chars):
    """Return control/narrow/extra/contextual OTF bytes. Whitespace ends a run."""
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.fontBuilder import FontBuilder
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    inputs = {key: TTFont(BytesIO(sources[key]), recalcTimestamp=False)
              for key in ('condensed', 'compressed')}
    base, narrow = (inputs[key] for key in ('condensed', 'compressed'))
    size = base['head'].unitsPerEm
    axes = ('ascent', 'descent', 'lineGap')
    horizontal = {key: getattr(base['hhea'], key) for key in axes}
    require(size == narrow['head'].unitsPerEm
            and horizontal == {key: getattr(narrow['hhea'], key) for key in axes},
            'Upstream em or line metrics differ')
    maps = {key: face.getBestCmap() for key, face in inputs.items()}
    points = sorted(map(ord, chars))
    for key, cmap in maps.items():
        missing = ''.join(chr(cp) for cp in points if cmap.get(cp, '.notdef') == '.notdef')
        require(not missing, f'Missing {key} glyphs: {missing!r}')
    cmap_out = {cp: f'u{cp:05X}' for cp in points}
    eligible = [name for cp, name in cmap_out.items() if not chr(cp).isspace()]
    require(eligible, 'No glyphs eligible for contextual substitution')

    order = ['.notdef', *cmap_out.values()]
    order += [f'{name}.{mode}' for mode in MODES[1:] for name in eligible]
    builder = FontBuilder(size, isTTF=False)
    builder.font.recalcTimestamp = False
    builder.setupHead(created=base['head'].created, modified=base['head'].modified)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap(cmap_out)
    outlines, metrics = {}, {}

    def take(source, glyph_set, name, alias, scale):
        advance, lsb = source['hmtx'].metrics[name]
        metrics[alias] = (otRound(advance * scale), otRound(lsb * scale))
        pen = T2CharStringPen(metrics[alias][0], glyph_set)
        glyph_set[name].draw(TransformPen(pen, Transform(xx=scale)))
        outlines[alias] = pen.getCharString()

    base_set, narrow_set = base.getGlyphSet(), narrow.getGlyphSet()
    take(base, base_set, '.notdef', '.notdef', 1)
    for cp, name in cmap_out.items():
        take(base, base_set, maps['condensed'][cp], name, 1)
        if chr(cp).isspace():
            continue
        take(narrow, narrow_set, maps['compressed'][cp], f'{name}.narrow', 1)
        take(narrow, narrow_set, maps['compressed'][cp], f'{name}.extra', EXTRA_SCALE)
    psname = 'D1UprightTrial-Bold'
    builder.setupCFF(psname, {'FullName': FAMILY + ' Bold', 'FamilyName': FAMILY, 'Weight': 'Bold'},
                     outlines, {})
    builder.setupHorizontalMetrics(metrics)
    builder.setupHorizontalHeader(**horizontal)
    builder.setupNameTable({
        'familyName': FAMILY, 'styleName': 'Bold', 'uniqueFontIdentifier': psname,
        'fullName': FAMILY + ' Bold', 'psName': psname, 'version': 'Version 1.000',
    })
    for record in base['name'].names:
        if record.nameID in (0, 13, 14):
            builder.font['name'].setName(record.toUnicode(), record.nameID, record.platformID,
                                         record.platEncID, record.langID)
    original_os2 = base['OS/2']
    keys = ('sTypoAscender', 'sTypoDescender', 'sTypoLineGap', 'usWinAscent', 'usWinDescent',
            'fsSelection', 'usWeightClass', 'sxHeight', 'sCapHeight')
    builder.setupOS2(**{key: getattr(original_os2, key) for key in keys})
    builder.font['head'].macStyle = base['head'].macStyle
    builder.setupPost(keepGlyphNames=False, underlinePosition=base['post'].underlinePosition,
                      underlineThickness=base['post'].underlineThickness)

    declarations = [
        'languagesystem DFLT dflt;', 'languagesystem hani dflt;', 'languagesystem latn dflt;',
        f"@Base = [{' '.join(eligible)}];",
        *(f"@{mode} = [{' '.join(f'{name}.{mode}' for name in eligible)}];" for mode in MODES[1:]),
    ]
    control = save_font(builder.font)
    faces = {'control': control}

    def feature_font(rules):
        face = TTFont(BytesIO(control), recalcTimestamp=False)
        feature = [*declarations, 'feature calt {', *rules, '} calt;']
        addOpenTypeFeaturesFromString(face, '\n'.join(feature), tables=['GSUB'])
        return save_font(face)

    for mode in MODES[1:]:
        faces[mode] = feature_font([f'sub @Base by @{mode};'])
    rules = []
    for mode, count in reversed(THRESHOLDS.items()):
        after = ' '.join(['@Base'] * (count - 1))
        rules += [
            f'lookup {mode}Run {{',
            f"  sub @Base' {after} by @{mode};",
            f"  sub @{mode} @Base' by @{mode};",
            f'}} {mode}Run;',
        ]
    faces['contextual'] = feature_font(rules)
    return faces


def expected_mode(length):
    return next((mode for mode, minimum in reversed(THRESHOLDS.items()) if length >= minimum), 'control')


def raster_metrics(rows, budget=None):
    result = ctx.metrics(rows)
    x0, y0, x1, y1 = result['ink_bounds']
    width, height = result['width'], result['height']
    result['surface_ink_margins_ltrb'] = [x0, y0, width - x1, height - y1]
    result['side_ink_pixels'] = [sum(row[0] > 0 for row in rows), sum(row[-1] > 0 for row in rows)]
    if budget is not None:
        result['horizontal_margin'] = budget - width
        result['ink_past_budget_at_right_anchor'] = max(0, width - budget - x0)
    return result


def measure(sdl, ttf, faces, titles, px, budget):
    draw = ctx.renderer(sdl, ttf)
    ctx.bind(ttf, 'TTF_FontAscent', ct.c_int, ct.c_void_p)
    ctx.bind(ttf, 'TTF_FontDescent', ct.c_int, ct.c_void_p)
    with ExitStack() as stack:
        handles = {key: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                   for key, blob in faces.items()}

        def render(key, text):
            return ctx.measured(ttf, draw, handles[key], text)

        align = {key: dict(ascent=ttf.TTF_FontAscent(handle), descent=ttf.TTF_FontDescent(handle))
                 for key, handle in handles.items()}
        require(all(align[key] == align['control'] for key in (*MODES, 'contextual')),
                'Upright stages do not share vertical font metrics')
        sequence = [render('contextual', titles[n]) for n in (14796, 10379, 14796)]
        require(sequence[0] == sequence[2] == render('control', titles[14796]),
                'Short title raster changed on reuse')
        report, images = {}, {}
        for n, title in titles.items():
            rows = {key: render(key, title) for key in handles}
            mode = expected_mode(len(title))
            require(rows['contextual'] == rows[mode], f'Upright tier mismatch for {n}')
            require(len({len(rows[key]) for key in (*MODES, 'contextual')}) == 1,
                    f'Upright stages changed surface height for {n}')
            preview = {key: raster_metrics(bitmap, budget) for key, bitmap in rows.items()}
            w = {key: entry['width'] for key, entry in preview.items()}
            require(w['control'] > w['narrow'] > w['extra'], f'Width stages out of order for {n}')
            report[str(n)] = dict(text=title, tier=mode, rasters=preview,
                                  widest_fits=next((key for key in MODES if w[key] <= budget), None))
            images[n] = rows

        long = titles[10379]
        boundaries = {}
        for length in (13, 14, 16, 17):
            text = long[:length]
            mode = expected_mode(length)
            actual = render('contextual', text)
            require(actual == render(mode, text), f'Upright boundary mismatch: {text}')
            boundaries[length] = dict(text=text, tier=mode, result=raster_metrics(actual, budget))
        dense_images = {key: {ch: render(key, ch) for ch in DENSE}
                        for key in (*MODES, 'smiley_narrow', 'smiley_extra')}
        dense_packets = {key: {ch: raster_metrics(bitmap) for ch, bitmap in items.items()}
                         for key, items in dense_images.items()}
        details = dict(budget=budget, titles=report, boundaries=boundaries, dense=dense_packets,
                       align=align, short_sequence_pixels=[
                           ctx.metrics(rows)['pixels_sha256'] for rows in sequence
                       ])
        return details, images, dense_images


def comparison_sheet(images, dense, label, px, budget):
    width, column, start, title_top = 1128, 546, 18, 66
    line = 64 if px == 33 else 48
    dense_top = title_top + len(images) * (2 * line + 11) + 20
    height = dense_top + 26 + len(dense) * line + 13
    background, shade = (23, 33, 45), (30, 44, 57)
    text, mint, amber = (239, 239, 229), (159, 227, 201), (255, 177, 115)
    canvas = [bytearray(bytes(background) * width) for _ in range(height)]

    def paint(rows, x, y, ink=text):
        require(0 <= x <= width - len(rows[0]) and 0 <= y <= height - len(rows), 'Sheet overflow')
        for j, row in enumerate(rows):
            target = canvas[y + j]
            for i, alpha in enumerate(row):
                if alpha:
                    k = (x + i) * 3
                    for channel, fill in enumerate(ink):
                        target[k + channel] = (target[k + channel] * (255 - alpha) + fill * alpha) // 255

    def mark(x, y):
        for row in canvas[y + 15:y + line - 3:4]:
            row[x * 3:x * 3 + 3] = bytes((82, 125, 120))

    paint(label(f'UoC2   /   {px} px   /   1:1   /   {budget} px simulated'), 16, 12, mint)
    paint(label('Upright source widths and contextual result'), 16, 40)
    order = [('control', 'Condensed'), ('narrow', 'Compressed'),
             ('contextual', 'Upright 14/17'), ('smiley_context', 'Smiley 14/17')]
    for index, (n, pair) in enumerate(images.items()):
        y = title_top + index * (2 * line + 11)
        if index % 2 == 0:
            for row in canvas[y:y + 2 * line + 5]:
                row[:] = bytes(shade) * width
        for i, (key, title) in enumerate(order):
            x = start + (i % 2) * column
            row_y = y + (i // 2) * line
            rows = pair[key]
            actual = len(rows[0])
            paint(label(f'{n}  {title}' if i == 0 else title), x, row_y)
            raster_x = x
            mark(raster_x + budget, row_y)
            require(actual <= column - 48, 'Title overlaps width label')
            paint(rows, raster_x, row_y + line - len(rows))
            paint(label(str(actual)), x + column - 37, row_y + line - 18,
                  mint if actual <= budget else amber)

    paint(label('Dense characters   /   same pixel size'), 16, dense_top, mint)
    dense_labels = {
        'control': 'Upright Condensed', 'narrow': 'Upright Compressed', 'extra': 'Upright extra',
        'smiley_narrow': 'Smiley narrow', 'smiley_extra': 'Smiley extra',
    }
    for index, (key, glyphs) in enumerate(dense.items()):
        y = dense_top + 25 + line * index
        paint(label(dense_labels[key]), 16, y + line // 2 - 9)
        for i, rows in enumerate(glyphs.values()):
            x = 175 + i * 65
            paint(rows, x, y + line - len(rows))
    return ctx.png(canvas)


def holdout_faces(sources, samples):
    chars = set('0123456789A ' + SPACE_PROBE + ''.join(row['text'] for row in samples))
    coverage = {key: ''.join(sorted(chars - source_coverage(blob))) for key, blob in sources.items()}
    require(not any(coverage.values()), f'Holdout missing source glyphs: {coverage}')
    upright = build_faces(sources, chars)
    with patch.dict(ctx.TIERS, extra=(17, 0.72)):
        smiley = ctx.build_faces(sources['smiley'], chars)
    return chars, coverage, {'upright': upright, 'smiley': smiley}


def measure_holdout(sdl, ttf, all_faces, samples, px, budget):
    draw = ctx.renderer(sdl, ttf)
    comparisons = {}
    summary = {}
    space_probe = {}
    for family, faces in all_faces.items():
        rows = comparisons[family] = {}
        stats = summary[family] = {
            limit: dict(fits=0, overcompressed=0, needed_more_compression=0, all_tiers_overflow=0)
            for limit in (budget, budget - 10)
        }
        with ExitStack() as stack:
            handles = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                       for mode, blob in faces.items()}
            for sample in samples:
                text = sample['text']
                raster = {mode: ctx.measured(ttf, draw, handle, text)
                          for mode, handle in handles.items()}
                modes = {expected_mode(len(run)) for run in text.split()}
                if family == 'upright' and len(modes) == 1:
                    expected = next(iter(modes))
                    require(raster['contextual'] == raster[expected],
                            f'Unexpected holdout substitution {sample["n"]}: {text}')
                matches = [mode for mode in MODES if raster[mode] == raster['contextual']]
                w = {mode: len(img[0]) for mode, img in raster.items()}
                widest = {}
                for limit, counts in stats.items():
                    first = next((mode for mode in MODES if w[mode] <= limit), None)
                    widest[limit] = first
                    if w['contextual'] <= limit:
                        counts['fits'] += 1
                        if first is not None and w[first] > w['contextual']:
                            counts['overcompressed'] += 1
                    elif first is None:
                        counts['all_tiers_overflow'] += 1
                    else:
                        counts['needed_more_compression'] += 1
                rows[sample['n']] = dict(width=w, exact_matches=matches, widest_fits=widest,
                                         context=raster_metrics(raster['contextual'], budget))
            spaced = SPACE_PROBE[:8] + ' ' + SPACE_PROBE[8:]
            results = space_probe[family] = {}
            for text in (SPACE_PROBE, spaced):
                raster = {mode: ctx.measured(ttf, draw, handle, text)
                          for mode, handle in handles.items()}
                results[text] = dict(
                    width={mode: len(img[0]) for mode, img in raster.items()},
                    exact_matches=[mode for mode in MODES if raster[mode] == raster['contextual']],
                )
            if family == 'upright':
                require(results[SPACE_PROBE]['exact_matches'] == ['extra']
                        and results[spaced]['exact_matches'] == ['control'],
                        'Space boundary control failed')
    return dict(summary=summary, families=comparisons, space_probe=space_probe)


def run_experiment(game, sources):
    import fontTools
    from d1_real_samples import read_samples

    titles, chars, probe = ctx.experiment_samples()
    upright = build_faces(sources, chars)
    with patch.dict(ctx.TIERS, extra=(17, 0.72)):
        smiley = ctx.build_faces(sources['smiley'], chars)
    faces = {
        **upright,
        'smiley_context': smiley['contextual'],
        'smiley_narrow': smiley['narrow'],
        'smiley_extra': smiley['extra'],
        'upstream_condensed': sources['condensed'],
        'upstream_compressed': sources['compressed'],
    }
    labels = (Path(game) / '_packages/base/assets/fonts/LiberationSans-Bold.ttf').read_bytes()
    sdl, ttf = ctx.bind_game(game)
    version = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(part) for part in version))
    report = dict(build=25892462, live=False, family=FAMILY, fonttools=fontTools.__version__,
                  harfbuzz=[part.value for part in version], dll_sha256=ctx.DLL_HASHES,
                  source_sha256={key: ctx.sha(blob) for key, blob in sources.items()},
                  label_sha256=ctx.sha(labels), cmap=''.join(sorted(chars)),
                  thresholds=THRESHOLDS, extra_scale_from_compressed=EXTRA_SCALE, sizes={})
    samples = read_samples()
    hold_chars, missing, by_family = holdout_faces(sources, samples)
    holdout = dict(cmap=''.join(sorted(hold_chars)), missing=missing,
                   samples={sample['n']: {key: sample[key] for key in ('text', 'category', 'length')}
                            for sample in samples}, sizes={})
    files = {}
    require(ttf.TTF_Init() == 0, 'SDL_ttf init failed')
    try:
        with ctx.font_handle(sdl, ttf, labels, 13) as handle:
            draw = ctx.renderer(sdl, ttf)
            for px, scale in ((22, 100), (33, 150)):
                budget = probe[f'unit_{scale}']['synthetic_safe_width']
                detail, images, dense = measure(sdl, ttf, faces, titles, px, budget)
                image = comparison_sheet(images, dense, lambda text: draw(handle, text), px, budget)
                files[f'd1-upright-{px}.png'] = image
                detail['png_sha256'] = ctx.sha(image)
                report['sizes'][px] = detail
                holdout['sizes'][px] = measure_holdout(sdl, ttf, by_family, samples, px, budget)
    finally:
        ttf.TTF_Quit()
    files['d1-upright.json'] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    files['d1-upright-holdout.json'] = (json.dumps(holdout, ensure_ascii=False, indent=2) + '\n').encode()
    return files


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sources = cli.add_mutually_exclusive_group(required=True)
    sources.add_argument('--archives', type=Path, help='Directory of the three pinned upstream ZIPs')
    sources.add_argument('--fetch', action='store_true', help='Read pinned ZIPs into memory')
    cli.add_argument('--game', type=Path, default=ctx.p.GAME, help='Local Windows game root')
    cli.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    cli.add_argument('--record', action='store_true', help='Archive JSON and PNGs instead of verifying')
    args = cli.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    for name, contents in run_experiment(args.game, load_sources(args.archives)).items():
        path = HERE / name
        require(path.resolve() == path and not path.is_symlink(), f'Unsafe output path: {path}')
        if args.record:
            path.write_bytes(contents)
        else:
            require(path.read_bytes() == contents, f'Archive differs: {path.name}')
        print(name, ctx.sha(contents))


if __name__ == '__main__':
    main()
