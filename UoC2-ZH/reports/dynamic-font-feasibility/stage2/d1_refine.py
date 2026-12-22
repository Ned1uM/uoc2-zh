"""Selective inter-glyph spacing for the 102 non-padded D1 title failures."""
import csv
from functools import lru_cache
from io import BytesIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_paint as paint
import d1_profiles as profiles

ORDER = ('extra18refined', 'extra18tightrefined')
BASE = dict(zip(ORDER, ('extra18', 'extra18tight'), strict=True))
PRIORITY = (10375, 13257)
RESERVE = 30
CAP = 48
SAMPLES = (22, 33)
require = paint.require


def failure_rows():
    with (HERE / 'd1-profiles-failed.csv').open(encoding='utf8', newline='') as f:
        rows = list(csv.DictReader(f))
    result = {int(r['n']): r['tier'] for r in rows if r['tier'] != 'control'}
    require(len(result) == 102 and set(result.values()) <= set(BASE.values()), 'Unexpected failure cohort')
    return result


def verify_archive_baseline(rows):
    path = HERE / 'd1-profiles-selected.csv'
    with path.open(encoding='utf8', newline='') as file:
        prior = {int(row['n']): row for row in csv.DictReader(file)}
    for n, row in rows.items():
        before = prior[n]
        axes = ('portrait', 'top', 'subtitle')
        clearance = tuple(tuple(int(before[f'{axis}_{scale}']) for axis in axes)
                          for scale in (100, 150))
        require(row['old']['clearance'] == clearance
                and row['old']['widths'] == [int(before['width_22']), int(before['width_33'])],
                f'Baseline differs from archived width or clearance: {n}')
    from hashlib import sha256
    return sha256(path.read_bytes()).hexdigest()


def load_refinements():
    """Return approved primary n -> tier and approved text -> (base tier, deltas)."""
    archived = json.loads((HERE / 'd1-refine.json').read_text('utf8'))
    choices = {int(n): tier for n, tier in archived['approved'].items()}
    plans = {r['text']: (r['prior'], r['delta']) for n, r in archived['titles'].items()
             if int(n) in choices}
    return choices, plans


def ideograph(char):
    return '\u3400' <= char <= '\u9fff'


def glyph_sequence(font, text, tier):
    cmap = font.getBestCmap()
    inventory = set(font.getGlyphOrder())
    result = []
    for char in text:
        name = cmap[ord(char)]
        alternate = f'{name}.{tier}'
        result.append(alternate if alternate in inventory else name)
    return result


def mask_edges(cairo, glyphs, name, pixels, em, phase=0, threshold=1, antialias=True):
    """A8 scanline ink extrema, in coordinates relative to the glyph origin."""
    from fontTools.pens.cairoPen import CairoPen

    dim = pixels * 4 + 8
    start = pixels * 2
    target = cairo.ImageSurface(cairo.FORMAT_A8, dim, dim)
    cr = cairo.Context(target)
    if not antialias:
        cr.set_antialias(cairo.ANTIALIAS_NONE)
    cr.translate(start + phase, start)
    cr.scale(pixels / em, -pixels / em)
    cr.set_source_rgba(1, 1, 1, 1)
    glyphs[name].draw(CairoPen(glyphs, cr))
    cr.fill()
    target.flush()
    stride = target.get_stride()
    buf = memoryview(target.get_data()).cast('B')
    edges = {}
    translation = bytes(int(i >= threshold) for i in range(256)) if threshold > 1 else None
    for y in range(dim):
        line = bytes(buf[y * stride:y * stride + dim])
        if translation is not None:
            line = line.translate(translation)
        if line.count(0) == dim:
            continue
        edges[y] = (dim - len(line.lstrip(b'\0')) - start,
                    len(line.rstrip(b'\0')) - 1 - start)
    return edges


def horizontal_gap(left, right, advance):
    """Minimum same-row clearance. Empty shared scanlines impose no restriction."""
    return min((advance + right[y][0] - left[y][1] - 1 for y in sorted(left.keys() & right.keys())),
               default=None)


def refine_plan(cairo, spaced, targets):
    """Return per-title [base tier, per-glyph advance deltas] for chosen original tiers."""
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(spaced), lazy=True) as face:
        glyphs = face.getGlyphSet()
        hmtx = face['hmtx'].metrics
        em = face['head'].unitsPerEm
        pixels = 22 * 8

        @lru_cache(maxsize=None)
        def outline(name):
            return mask_edges(cairo, glyphs, name, pixels, em, antialias=False)

        plans = {}
        for text, base in targets.items():
            require(base in BASE.values(), 'Refined spacing requires an 18 optical tier')
            names = glyph_sequence(face, text, base)
            deltas = [0] * len(text)
            for i, (left, right) in enumerate(zip(names, names[1:])):
                pair = text[i:i + 2]
                if not (pair == 'T”' or all(map(ideograph, pair))):
                    continue
                advance = hmtx[left][0]
                raw = horizontal_gap(outline(left), outline(right), advance * pixels / em)
                if raw is None:
                    continue
                gap = raw * em / pixels
                if pair == 'T”':
                    deltas[i] = max(0, 5 * int((62 - gap + 4.999) // 5))
                else:
                    deltas[i] = -min(CAP, max(0, 5 * int((gap - RESERVE) // 5)))
            plans[text] = (base, deltas)
        return plans


def offset_lookup_records(node, shift):
    from fontTools.ttLib.tables.otBase import BaseTable
    from fontTools.ttLib.tables.otTables import SubstLookupRecord

    if isinstance(node, SubstLookupRecord):
        node.LookupListIndex += shift
    elif isinstance(node, BaseTable):
        for child in vars(node).values():
            offset_lookup_records(child, shift)
    elif isinstance(node, list):
        for child in node:
            offset_lookup_records(child, shift)


def build_refined(spaced, mapping, plans, *, build_base=None):
    """Mix old full-title tiers and per-title refined advances in one font."""
    import d1_spacing as spacing
    import d1_upright as upright
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    if build_base is None:
        build_base = spacing.build_from_spaced
    original = {}
    pending = {}
    for text, tier in mapping.items():
        if tier in BASE:
            base, delta = plans[text]
            require(base == BASE[tier] and len(delta) == len(text) and delta[-1] == 0,
                    f'Invalid plan for {text!r}')
            original[text] = base
            if any(delta):
                pending[text] = (base, delta)
        else:
            original[text] = tier
    if not pending:
        return build_base(spaced, original)
    face = TTFont(BytesIO(spaced), recalcTimestamp=False)
    glyf, metrics = face['glyf'], face['hmtx'].metrics
    order = face.getGlyphOrder().copy()
    glyphs = face.getGlyphSet()
    changes = {}
    contexts = {}
    by_length = {}
    for text, (base, deltas) in sorted(pending.items()):
        sequence = glyph_sequence(face, text, base)
        by_length.setdefault(len(sequence), []).append((sequence, deltas))
        for name, delta in zip(sequence, deltas, strict=True):
            if delta == 0 or (name, delta) in changes:
                continue
            alias = f'{name}.ref{"m" if delta < 0 else "p"}{abs(delta)}'
            require(alias not in metrics, 'Duplicate refined alias')
            pen = TTGlyphPen(glyphs)
            pen.addComponent(name, (1, 0, 0, 1, 0, 0))
            new = pen.glyph()
            glyf[alias] = new
            new.recalcBounds(glyf)
            advance, lsb = metrics[name]
            require(advance + delta > 0, 'Invalid refined advance')
            metrics[alias] = advance + delta, lsb
            if 'vmtx' in face:
                face['vmtx'].metrics[alias] = face['vmtx'].metrics[name]
            changes[name, delta] = alias
            contexts.setdefault(delta, {})[name] = alias
            order.append(alias)
    face.setGlyphOrder(order)
    clean = upright.save_font(face)
    result = TTFont(BytesIO(build_base(clean, original)), recalcTimestamp=False)
    extra = TTFont(BytesIO(clean), recalcTimestamp=False)
    fea = ['languagesystem DFLT dflt;', 'languagesystem hani dflt;', 'languagesystem latn dflt;',
           f"@All = [{' '.join(order)}];"]
    lookup_names = {}
    for number, (delta, changes) in enumerate(sorted(contexts.items())):
        key = lookup_names[delta] = f'RefineChange{number}'
        fea += [f'lookup {key} {{',
                *(f'  sub {name} by {alias};' for name, alias in sorted(changes.items())),
                f'}} {key};']
    fea.append('feature calt {')
    for length, patterns in sorted(by_length.items(), reverse=True):
        key = f'RefineFull{length}'
        fea.append(f'lookup {key} {{')
        for names, _ in patterns:
            full = ' '.join(name + "'" for name in names)
            fea.append(f'  ignore sub @All {full}, {full} @All;')
        for names, deltas in patterns:
            replacement = ' '.join(name + "'" + (f' lookup {lookup_names[d]}' if d else '')
                                   for name, d in zip(names, deltas, strict=True))
            fea.append(f'  sub {replacement};')
        fea.append(f'}} {key};')
    fea.append('} calt;')
    addOpenTypeFeaturesFromString(extra, '\n'.join(fea), tables=['GSUB'])
    old = result['GSUB'].table
    new = extra['GSUB'].table
    shift = len(old.LookupList.Lookup)
    for lookup in new.LookupList.Lookup:
        offset_lookup_records(lookup, shift)
    old.LookupList.Lookup.extend(new.LookupList.Lookup)
    old.LookupList.LookupCount = len(old.LookupList.Lookup)
    updates = {index + shift
               for record in new.FeatureList.FeatureRecord if record.FeatureTag == 'calt'
               for index in record.Feature.LookupListIndex}
    for record in old.FeatureList.FeatureRecord:
        if record.FeatureTag == 'calt':
            record.Feature.LookupListIndex.extend(sorted(updates))
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)
    return upright.save_font(result)


def inspect_neighbors(cairo, face, text, plan, px):
    """Check both resulting and original 1:1 neighbor edges with integer scanline coverage."""
    from math import floor

    base, deltas = plan
    hmtx = face['hmtx'].metrics
    glyphs = face.getGlyphSet()
    em = face['head'].unitsPerEm
    names = glyph_sequence(face, text, base)
    cases = []
    for state, changes in [('base', [0] * len(text)), ('refined', deltas)]:
        placed = []
        advance = 0
        for glyph, delta in zip(names, changes, strict=True):
            x = advance * px / em
            pixels = floor(x)
            placed.append((pixels, mask_edges(cairo, glyphs, glyph, px, em, x - pixels, threshold=32)))
            advance += hmtx[glyph][0] + delta
        gaps = {}
        for i, ((left, left_edges), (right, right_edges)) in enumerate(zip(placed, placed[1:])):
            if not (deltas[i] or text[i:i+2] == 'T”'):
                continue
            gaps[i] = horizontal_gap(left_edges, right_edges, right - left)
        cases.append(gaps)
    return [dict(i=i, pair=text[i:i+2], delta=deltas[i], before=gap, after=cases[1][i])
            for i, gap in cases[0].items()]


def collect(rt, work, inputs, spaced, targets, plans):
    """Native draw every target in both sizes and with every known obstacle."""
    import d1_spacing as spacing
    from fontTools.ttLib import TTFont

    base_font = TTFont(BytesIO(spaced), lazy=True)
    old_modes = {inputs.titles[n]: base for n, base in targets.items()}
    revised = {text: next(k for k, v in BASE.items() if v == mode) for text, mode in old_modes.items()}
    before_font = spacing.build_from_spaced(spaced, old_modes)
    after_font = build_refined(spaced, revised, plans)
    rows = {}
    for group, blob in [('old', before_font), ('new', after_font)]:
        paths, unit = paint.isolated(rt, work, 'D1Refine' + group, blob)
        with paint.painter(rt, paths) as draw:
            for n in sorted(targets):
                text = inputs.titles[n]
                data = profiles.measure(draw, inputs, n, unit['unit_font'])
                require(not any(d[0]['prefixed_space'] for d in data), 'Unexpected Scratch padding')
                limits = profiles.margins_for(inputs, data, profiles.types_for(inputs, n))
                row = rows.setdefault(n, dict(text=text, prior=targets[n], tier=revised[text],
                                              type_count=len(profiles.types_for(inputs, n))))
                row[group] = dict(clearance=limits, widths=[d[0]['painted_rect'][2] for d in data],
                                  signature=profiles.signature(data))
    for n, row in rows.items():
        text = row['text']
        plan = plans[text]
        check = {px: inspect_neighbors(rt.cairo, base_font, text, plan, px) for px in SAMPLES}
        bad = [check_pair for items in check.values() for check_pair in items
               if check_pair['after'] is not None and check_pair['after'] < 0
               and (check_pair['pair'] == 'T”' or check_pair['before'] is None
                    or check_pair['after'] < check_pair['before'])]
        changed = row['new']['signature'] != row['old']['signature']
        row.update(delta=plan[1], neighbors=check, neighbor_regressions=len(bad),
                   changed=changed, passes=profiles.fits(row['new']['clearance']) and not bad and changed)
    return rows, after_font


def verify_mixture(rt, work, inputs, spaced, rows, plans):
    """Keep prior tiers for failures and verify an ordinary leading-space alias."""
    import d1_context as ctx
    import d1_spacing as spacing
    passing = {n for n, row in rows.items() if row['passes']}
    old_mapping = {row['text']: row['prior'] for row in rows.values()}
    literal = ' ' + inputs.titles[inputs.aliases[14796]]
    old_mapping[literal] = 'extra20'
    mixture = {**old_mapping, **{rows[n]['text']: rows[n]['tier'] for n in passing}}
    mixed = build_refined(spaced, mixture, plans)
    paths, unit = paint.isolated(rt, work, 'D1RefineMixed', mixed)
    with paint.painter(rt, paths) as draw:
        for n, row in rows.items():
            data = profiles.measure(draw, inputs, n, unit['unit_font'])
            expect = row['new' if n in passing else 'old']
            require(profiles.signature(data) == expect['signature'],
                    f'Mixed ordinary and refined tiers changed raster for {n}')
            require(profiles.margins_for(inputs, data, profiles.types_for(inputs, n)) == expect['clearance'],
                    f'Mixed ordinary and refined tiers changed clearance for {n}')
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    render = ctx.renderer(sdl, ttf)
    control = spacing.build_from_spaced(spaced, old_mapping)
    target = rows[10375]['text']
    guards = (literal, 'A' + target, target + 'A', target + target, target[:8], target[8:])
    for px in SAMPLES:
        with ctx.font_handle(sdl, ttf, control, px) as prior, ctx.font_handle(sdl, ttf, mixed, px) as exact:
            for value in guards:
                require(render(prior, value) == render(exact, value), f'Unrelated text changed: {value}')
    return dict(titles=len(rows), guard_rasters=len(guards) * len(SAMPLES), approved=len(passing))


def render_sheet(rt, spaced, rows, variant, selected, px):
    """Compact small original-pixel specimens, without game art."""
    import d1_context as ctx
    import d1_spacing as spacing
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    old = spacing.build_from_spaced(spaced, {rows[n]['text']: rows[n]['prior'] for n in selected})
    label_blob = (rt.p.FONT_DIR / 'LiberationSans-Bold.ttf').read_bytes()
    frames = {}
    with ctx.font_handle(sdl, ttf, old, px) as old_handle, ctx.font_handle(sdl, ttf, variant, px) as new_handle:
        for n in selected:
            text = rows[n]['text']
            frames[n] = (draw(old_handle, text), draw(new_handle, text))
    col, row_height = 490, (69 if px == 33 else 53)
    width, height = 2 * col + 26, 64 + len(frames) * row_height
    bg, shade, fg = (25, 35, 45), (31, 45, 57), (239, 240, 230)
    canvas = [bytearray(bytes(bg) * width) for _ in range(height)]

    def draw_at(raster, x, y):
        require(x + len(raster[0]) <= width and y + len(raster) <= height, 'Refine PNG overflow')
        for j, values in enumerate(raster):
            dst = canvas[y + j]
            for i, alpha in enumerate(values):
                if alpha:
                    at = (x + i) * 3
                    for k, fill in enumerate(fg):
                        dst[at + k] = (dst[at + k] * (255 - alpha) + fill * alpha) // 255

    with ctx.font_handle(sdl, ttf, label_blob, 14) as handle:
        label = lambda text: draw(handle, text)
        draw_at(label(f'Smiley    SDL {px} px    1:1'), 13, 8)
        draw_at(label('Prior spacing'), 13, 34)
        draw_at(label('Refined spacing'), col + 13, 34)
        for index, (n, pair) in enumerate(frames.items()):
            y = 54 + index * row_height
            if not index % 2:
                for line in canvas[y:y + row_height]:
                    line[:] = bytes(shade) * width
            for column, image in enumerate(pair):
                x = 13 + column * col
                draw_at(label(f'{n}   {len(image[0])} px'), x, y + 1)
                draw_at(image, x, y + row_height - len(image) - 2)
    return ctx.png(canvas)


def outputs(sources):
    import d1_context as ctx
    import d1_spacing as spacing
    targets = failure_rows()
    with paint.runtime() as rt, paint.scratch_space() as work:
        inputs = profiles.load_all(rt, work, sources)
        expanded = spacing.optical.add_optical_glyphs(inputs.faces['smiley']['control'])
        spaced = spacing.add_spacing_glyphs(expanded)
        plans = refine_plan(rt.cairo, spaced, {inputs.titles[n]: tier for n, tier in targets.items()})
        rows, combined = collect(rt, work, inputs, spaced, targets, plans)
        previous = verify_archive_baseline(rows)
        approved = {n: row['tier'] for n, row in rows.items() if row['passes']}
        examples = list(dict.fromkeys([*PRIORITY, *list(approved)[:6]]))
        artifacts = {f'd1-refine-{px}.png': render_sheet(rt, spaced, rows, combined, examples, px)
                     for px in SAMPLES}
        mixed = verify_mixture(rt, work, inputs, spaced, rows, plans)
        profiles.check_assets(rt, inputs)
    report = dict(build=25892462, live=False, title_y=profiles.ANCHOR, sizes=SAMPLES,
                  margins=profiles.pos.MARGIN, reserve=RESERVE, cap=CAP, targets=len(targets),
                  profiles_selection_sha256=previous,
                  profiles_failures_sha256=ctx.sha((HERE / 'd1-profiles-failed.csv').read_bytes()),
                  approved=approved, pictures=examples, titles=rows, mixed_verification=mixed,
                  png_sha256={name: ctx.sha(blob) for name, blob in artifacts.items()})
    artifacts['d1-refine.json'] = (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode()
    return artifacts


if __name__ == '__main__':
    paint.run_cli(outputs)
