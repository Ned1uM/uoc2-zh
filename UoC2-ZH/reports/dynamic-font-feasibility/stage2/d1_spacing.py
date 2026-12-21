"""Exact-title punctuation-side whitespace trials on the optical Smiley face."""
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
import d1_optical as optical
import d1_paint as paint
import d1_population as pop
import d1_upright as upright

PUNCTUATION = '（）“”‘’「」『』'
BASE_MODES = ('extra', 'extra20', 'extra18')
TIGHT = {mode: f'{mode}tight' for mode in BASE_MODES}
ALL_MODES = (*optical.MODES, *TIGHT.values())
KEEP = 45
ARTIFICIAL = ('第“（装甲）”师', '第（“装甲”）师', '第“”师', '第（）（）师',
              '第A“师”B（缺编）', '第“（（装甲））”师')
require = ctx.require


def cuts(left, right, reserve):
    """Remove only positive side whitespace above the reserve."""
    from fontTools.misc.roundTools import otRound

    return (max(0, otRound(left - reserve)), max(0, otRound(right - reserve)))


def add_spacing_glyphs(expanded):
    """Append outline-identical punctuation and same-shape carrier glyph aliases."""
    from fontTools.misc.roundTools import otRound
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    font = TTFont(BytesIO(expanded), recalcTimestamp=False)
    require('GSUB' not in font and 'glyf' in font, 'Expected the no-GSUB TrueType optical face')
    order = font.getGlyphOrder().copy()
    old = set(order)
    glyph_set = font.getGlyphSet()
    cmap = font.getBestCmap()
    glyf, hmtx = font['glyf'], font['hmtx'].metrics
    reserve = otRound(font['head'].unitsPerEm * KEEP / 1000)
    punct_names = {cmap[ord(ch)] for ch in PUNCTUATION if ord(ch) in cmap}
    for mode, tight in TIGHT.items():
        for name in sorted(set(cmap.values())):
            source = f'{name}.{mode}'
            if source not in old:
                continue
            new = f'{name}.{tight}'
            require(new not in old, 'Punctuation alternates already present')
            advance, lsb = hmtx[source]
            trim_left = trim_right = 0
            if name in punct_names:
                bounds = BoundsPen(glyph_set)
                glyph_set[source].draw(bounds)
                if bounds.bounds:
                    trim_left, trim_right = cuts(bounds.bounds[0], advance - bounds.bounds[2], reserve)
            require(advance - trim_left - trim_right >= 0, f'Negative punctuation advance: {source}')
            pen = TTGlyphPen(glyph_set)
            if glyf[source].numberOfContours != 0:
                pen.addComponent(source, (1, 0, 0, 1, -trim_left, 0))
            glyph = pen.glyph()
            glyf[new] = glyph
            glyph.recalcBounds(glyf)
            hmtx[new] = (advance - trim_left - trim_right, lsb - trim_left)
            if 'vmtx' in font:
                font['vmtx'].metrics[new] = font['vmtx'].metrics[source]
            order.append(new)
    font.setGlyphOrder(order)
    data = upright.save_font(font)
    with TTFont(BytesIO(expanded), lazy=True) as original, TTFont(BytesIO(data), lazy=True) as current:
        for tag in ('cmap', 'GPOS', 'OS/2'):
            require((tag in original) == (tag in current)
                    and (tag not in original or original.reader[tag] == current.reader[tag]),
                    f'Spacing expansion changed {tag}')
        require(current.getGlyphOrder()[:len(original.getGlyphOrder())] == original.getGlyphOrder(),
                'Spacing expansion reordered existing glyphs')
    return data


def build_from_spaced(spaced, mapping):
    """Use explicit whole-title selection. The spelling of every title is unchanged."""
    with patch.object(exact, 'ALTERNATES', ALL_MODES[1:]), patch.object(pop, 'REFS', ALL_MODES):
        return exact.build_exact(spaced, mapping)


def contour_commands(font, glyphs, text, mode):
    """Replay unhinted glyph geometry with hmtx origins, including sidebearings."""
    from fontTools.pens.recordingPen import DecomposingRecordingPen

    cmap = font.getBestCmap()
    advance = 0
    result = []
    for char in text:
        name = cmap[ord(char)]
        alternate = f'{name}.{mode}'
        if alternate in glyphs:
            name = alternate
        pen = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(pen)
        result.append((pen, advance))
        advance += font['hmtx'].metrics[name][0]
    return result


def contour_overlap(cairo, font, glyphs, text, mode, px, sample=1, only=None):
    """Count Cairo outline-coverage pixels shared by adjacent glyphs only."""
    from fontTools.pens.cairoPen import CairoPen

    outlines = contour_commands(font, glyphs, text, mode)
    offset = 0
    if only is not None:
        offset = only
        outlines = outlines[only:only + 2]
    unit = sample * px / font['head'].unitsPerEm
    border = 2 * px * sample
    width = (len(outlines) + 4) * px * sample
    origin_shift = outlines[0][1] * unit
    origin_shift = int(origin_shift // sample) * sample
    masks = []
    buffer = cairo.ImageSurface(cairo.FORMAT_A8, width, border * 2)
    stride = buffer.get_stride()

    for outline, origin in outlines:
        canvas = cairo.Context(buffer)
        if sample > 1:
            canvas.set_antialias(cairo.ANTIALIAS_NONE)
        canvas.set_operator(cairo.OPERATOR_CLEAR)
        canvas.paint()
        canvas.set_operator(cairo.OPERATOR_OVER)
        canvas.translate(border + unit * origin - origin_shift, border)
        canvas.scale(unit, -unit)
        canvas.set_source_rgba(1, 1, 1, 1)
        outline.replay(CairoPen(None, canvas))
        canvas.fill()
        buffer.flush()
        raw = memoryview(buffer.get_data()).cast('B')
        masks.append({index: value for index, value in enumerate(raw) if value})
        require(len(raw) == stride * border * 2, 'Unexpected A8 buffer size')
    result = []
    for index, (left, right) in enumerate(zip(masks, masks[1:]), offset):
        pair = text[index:index + 2]
        if not any(char in PUNCTUATION for char in pair):
            continue
        shared = left.keys() & right.keys()
        result.append(dict(at=index, pair=pair, alpha_overlap=len(shared),
                           substantial_overlap=sum(left[i] >= 32 and right[i] >= 32 for i in shared)))
    return result


def compare_neighbors(cairo, font, glyphs, text, mode, tight, px):
    before = contour_overlap(cairo, font, glyphs, text, mode, px)
    after = contour_overlap(cairo, font, glyphs, text, tight, px)
    for original, compressed in zip(before, after, strict=True):
        if original['alpha_overlap'] or compressed['alpha_overlap']:
            index = original['at']
            for row, selection in ((original, mode), (compressed, tight)):
                crossing = contour_overlap(cairo, font, glyphs, text, selection, px, sample=8, only=index)
                row['unaliased_8x_overlap'] = crossing[0]['alpha_overlap']
    return before, after


def describe_trims(spaced):
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(spaced), lazy=True) as font:
        cmap, all_names = font.getBestCmap(), set(font.getGlyphOrder())
        hmtx = font['hmtx'].metrics
        data = {}
        for char in PUNCTUATION:
            name = cmap.get(ord(char))
            if name is None or name + '.extra18tight' not in all_names:
                continue
            row = data[char] = {}
            for mode, tight in TIGHT.items():
                advance, lsb = hmtx[f'{name}.{mode}']
                new_advance, new_lsb = hmtx[f'{name}.{tight}']
                left = lsb - new_lsb
                glyph = font['glyf'][f'{name}.{tight}']
                require(glyph.isComposite() and len(glyph.components) == 1,
                        f'Altered punctuation contour: {char}')
                component, transform = glyph.components[0].getComponentInfo()
                require(component == f'{name}.{mode}' and transform == (1, 0, 0, 1, -left, 0),
                        f'Punctuation shift altered geometry: {char}')
                row[mode] = dict(original_advance=advance, tight_advance=new_advance,
                                 trim_left=left, trim_right=advance - new_advance - left)
        return data


def sidebearing_census(spaced):
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(spaced), lazy=True) as font:
        glyphs = font.getGlyphSet()
        cmap = font.getBestCmap()
        data = {}
        for char in '10“”':
            name = f'{cmap[ord(char)]}.extra18'
            bounds = BoundsPen(glyphs)
            glyphs[name].draw(bounds)
            data[char] = [round(bounds.bounds[0], 3),
                          round(font['hmtx'].metrics[name][0] - bounds.bounds[2], 3)]
        return data


def around_subjects():
    originals, cohort = optical.paper_samples()
    around = {str(n): text for n, text in originals.items()}
    around.update({f'test{i}': text for i, text in enumerate(ARTIFICIAL, 1)})
    return around, cohort


def measure(rt, expanded, spaced, texts):
    from fontTools.ttLib import TTFont

    sdl, ttf = ctx.bind_game(rt.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    glyph_font = TTFont(BytesIO(spaced), lazy=True)
    glyphs = glyph_font.getGlyphSet()
    originals = {mode: optical.build_from_expanded(expanded, {text: mode for text in texts.values()})
                 for mode in BASE_MODES}
    original_after = {mode: build_from_spaced(spaced, {text: mode for text in texts.values()})
                      for mode in BASE_MODES}
    tight = {mode: build_from_spaced(spaced, {text: tight for text in texts.values()})
             for mode, tight in TIGHT.items()}
    selected = next(text for n, text in texts.items() if n == '10798')
    isolated = build_from_spaced(spaced, {selected: TIGHT['extra18']})
    report, images = {}, {}
    for px in pop.SIZES:
        detail = report[px] = {}
        figures = images[px] = {}
        with ExitStack() as stack:
            old = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                   for mode, blob in originals.items()}
            baseline = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                        for mode, blob in original_after.items()}
            compressed = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                          for mode, blob in tight.items()}
            single = stack.enter_context(ctx.font_handle(sdl, ttf, isolated, px))
            plain = stack.enter_context(ctx.font_handle(sdl, ttf, expanded, px))
            expanded_plain = stack.enter_context(ctx.font_handle(sdl, ttf, spaced, px))
            for value in ('A' + selected, selected + 'A', selected + selected, *texts.values()):
                if value != selected:
                    require(ctx.measured(ttf, draw, single, value) == ctx.measured(ttf, draw, plain, value)
                            == ctx.measured(ttf, draw, expanded_plain, value), 'Non-target title changed')
            for n, text in texts.items():
                result = detail[n] = {}
                for mode, tag in TIGHT.items():
                    before = ctx.measured(ttf, draw, baseline[mode], text)
                    after = ctx.measured(ttf, draw, compressed[mode], text)
                    require(before == ctx.measured(ttf, draw, old[mode], text), 'Existing mode changed')
                    require(len(before) == len(after), 'Punctuation spacing changed the line height')
                    control_width = len(before[0])
                    tight_width = len(after[0])
                    require(control_width >= tight_width, 'Tight mode increased surface width')
                    before_pairs, after_pairs = compare_neighbors(
                        rt.cairo, glyph_font, glyphs, text, mode, tag, px,
                    )
                    require(not any(pair['substantial_overlap'] or pair.get('unaliased_8x_overlap')
                                    for pair in after_pairs),
                            f'Adjacent contours overlap: {n}, {mode}, {px} px')
                    result[mode] = dict(
                        before=ctx.metrics(before), after=ctx.metrics(after),
                        saved=control_width - tight_width,
                        adjacent_before=before_pairs, adjacent_after=after_pairs,
                    )
                    if mode == 'extra18':
                        figures[n] = (before, after)
                        if n == '10798':
                            require(ctx.measured(ttf, draw, single, text) == after,
                                    'Exact spacing differs from same-structure reference')
    return report, images


def sheet(images, label, px):
    col, start = 486, 18
    width = 2 * col + 2 * start
    top, line = 56, 46 if px == 22 else 62
    height = top + len(images) * (line + 2) + 8
    dark, stripe = (22, 32, 43), (30, 42, 54)
    white, teal = (235, 236, 229), (163, 225, 205)
    canvas = [bytearray(bytes(dark) * width) for _ in range(height)]

    def paint_mask(rows, x, y, ink=white):
        require(x + len(rows[0]) <= width and y + len(rows) <= height, 'Sheet overflow')
        for j, line_data in enumerate(rows):
            target = canvas[y + j]
            for i, alpha in enumerate(line_data):
                if alpha:
                    k = 3 * (x + i)
                    for channel, value in enumerate(ink):
                        target[k + channel] = (target[k + channel] * (255 - alpha) + value * alpha) // 255

    paint_mask(label(f'Smiley   /   extra18   /   SDL {px}px   /   native pixels'), start, 10, teal)
    for i, caption in enumerate(('Original spacing', 'Tight punctuation')):
        paint_mask(label(caption), start + i * col, 34, teal)
    for index, (n, pair) in enumerate(images.items()):
        y = top + index * (line + 2)
        if not index % 2:
            for row in canvas[y:y + line]:
                row[:] = bytes(stripe) * width
        for i, raster in enumerate(pair):
            x = start + i * col
            require(len(raster[0]) < col - 8, 'Title exceeds one panel')
            paint_mask(label(f'{n}   {len(raster[0])} px'), x, y + 1)
            paint_mask(raster, x, y + line - len(raster))
    return ctx.png(canvas)


def experiment(sources):
    corpus, _ = pop.population()
    chars = set('A ' + ''.join(t.text for t in corpus))
    texts, original = around_subjects()
    require(set(''.join(texts.values())) <= chars, 'Trial text outside the 662-point inventory')
    controls = pop.build_population_faces(sources, chars)
    expanded = optical.add_optical_glyphs(controls['smiley']['control'])
    spaced = add_spacing_glyphs(expanded)
    report = dict(build=25892462, live=False, codepoints=len(chars), reserve_em=KEEP / 1000,
                  modes=TIGHT, expanded_bytes=len(expanded), spaced_bytes=len(spaced),
                  shapes=describe_trims(spaced),
                  extra18_sidebearings_10379=sidebearing_census(spaced),
                  cohort={n: dict(text=text, source='artificial' if n.startswith('test')
                                  else 'original' if int(n) in original else 'extreme')
                          for n, text in texts.items()})
    files = {}
    with paint.runtime() as rt:
        data, images = measure(rt, expanded, spaced, texts)
        sdl, ttf = ctx.bind_game(rt.p.GAME)
        draw = ctx.renderer(sdl, ttf)
        label_font = (rt.p.FONT_DIR / 'LiberationSans-Bold.ttf').read_bytes()
        with ctx.font_handle(sdl, ttf, label_font, 13) as handle:
            for px, items in images.items():
                files[f'd1-spacing-{px}.png'] = sheet(items, lambda text: draw(handle, text), px)
    report['sizes'] = data
    report['png_sha256'] = {key: ctx.sha(value) for key, value in files.items()}
    files['d1-spacing.json'] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', type=Path, required=True, help='Three verified upstream ZIPs')
    parser.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    for name, contents in experiment(upright.load_sources(args.archives)).items():
        path = HERE / name
        require(path.resolve() == path and not path.is_symlink(), f'Unsafe output: {name}')
        if args.record:
            path.write_bytes(contents)
        else:
            require(path.read_bytes() == contents, f'Archive differs: {name}')
        print(name, ctx.sha(contents))


if __name__ == '__main__':
    main()
