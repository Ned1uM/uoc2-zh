"""Probe native Scratch-added leading spaces against offline exact-title rules."""
import argparse
from collections import Counter
import ctypes as ct
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_context as ctx
import d1_exact as exact
import d1_paint as paint
import d1_population as pop
import d1_upright as upright

LONG_NEGATIVE = 'A第136“法西斯青年”装甲师'
LONG_POSITIVE = '第第136“法西斯青年”装甲师'
NEAR_EDGE = 'A136“法西斯青年”装甲师'
SYNTHETIC = {
    'short_negative': 'A装甲师',
    'long_negative': LONG_NEGATIVE,
    'long_nonnegative': LONG_POSITIVE,
    'near_edge_negative': NEAR_EDGE,
    'literal_space': ' ' + LONG_NEGATIVE,
    'literal_two_spaces': '  ' + LONG_NEGATIVE,
}
TEST_MAP = {LONG_NEGATIVE: 'narrow', LONG_POSITIVE: 'narrow', NEAR_EDGE: 'narrow'}


def initial_negative(rt, blob, titles):
    """Read the same cmap metric used by the original Scratch paint method."""
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    metric = ctx.bind(ttf, 'TTF_GlyphMetrics', ct.c_int, ct.c_void_p, ct.c_uint16,
                      *([ct.POINTER(ct.c_int)] * 5))
    result = {}
    first_chars = {t.text[0] for t in titles}
    for px in pop.SIZES:
        negative = set()
        with ctx.font_handle(sdl, ttf, blob, px) as font:
            for char in first_chars:
                left = ct.c_int()
                status = metric(font, ord(char), ct.byref(left), None, None, None, None)
                paint.require(status == 0, f'Could not read initial glyph metric: {char!r}')
                if left.value < 0:
                    negative.add(char)
        result[px] = {t.n for t in titles if t.text[0] in negative}
    return result


def located_ink(canvas, bounds):
    """Hash the painted shape without its offset or the guard canvas margins."""
    target, left, top = canvas
    x0, y0, x1, y1 = bounds
    data = target.get_data()
    stride = target.get_stride()
    offset = (x0 - left) * 4
    span = (x1 - x0) * 4
    return ctx.sha(b''.join(bytes(data[y * stride + offset:y * stride + offset + span])
                            for y in range(y0 - top, y1 - top)))


def draw_cases(rt, work, inputs, name, blob, cases):
    paths, unit = paint.isolated(rt, work, name, blob)
    style = paint.without_shadow(unit['unit_font'])
    runs = {}
    with paint.painter(rt, paths) as draw:
        for scale, px in ((100, 22), (150, 33)):
            geometry = inputs.archive[f'unit_{scale}']
            anchor = (geometry['optimistic_anchor_px'], unit['unit_h'] * scale // 100)
            budget = geometry['synthetic_safe_width']
            records = runs[px] = {}
            for key, text in cases.items():
                row, canvas = draw(style, text, scale, anchor)
                paint.require(row['px'] == px and not row['missing'], f'Wrong face or missing glyph for {key}')
                bounds = row['ink']['bounds']
                records[key] = dict(
                    size_before_draw=row['rect']['w'],
                    rect=[row['rect'][k] for k in ('x', 'y', 'w', 'h')],
                    paint_rect=row['painted_rect'], raw_size=row['raw_size'],
                    bearing=row['bearing'], prefixed_space=row['prefixed_space'], ink_bounds=bounds,
                    ink_shape_sha256=located_ink(canvas, bounds),
                    ink_past_left=max(0, anchor[0] - budget - bounds[0]),
                    ink_past_right=max(0, bounds[2] - anchor[0]),
                )
    return runs


def real_controls(rt, work, inputs, family, refs):
    negative = initial_negative(rt, refs['control'], inputs.titles)
    titles = {t.n: t.text for t in inputs.titles if any(t.n in ids for ids in negative.values())}
    counter = Counter()
    control = draw_cases(rt, work, inputs, 'D1Bearing' + family + 'Control', refs['control'], titles)
    for px in pop.SIZES:
        for n, row in control[px].items():
            if n in negative[px]:
                paint.require(row['bearing'] < 0 and row['prefixed_space'],
                              f'Scratch failed to pad classified negative bearing for {n}')
                counter[f'{px}_prefixed'] += 1
                counter[f'{px}_left_overhang'] += row['ink_past_left'] > 0
                counter[f'{px}_right_overhang'] += row['ink_past_right'] > 0
    scenarios = {}
    for budget in pop.BUDGETS:
        rules, unavailable = exact.choose_from_csv(inputs.titles, family, budget)
        collisions = [n for n, text in titles.items() if text in rules]
        strict_font = exact.build_exact(refs['control'], rules)
        strict = draw_cases(rt, work, inputs, f'D1Bearing{family}{budget}', strict_font, titles)
        different = {px: [n for n in titles if control[px][n] != strict[px][n]] for px in pop.SIZES}
        scenarios[budget] = dict(selected_with_negative_bearing=collisions,
                                 selected_unavailable_with_negative_bearing=sorted(set(titles) & unavailable),
                                 whole_paint_differences=different)
        paint.require(not collisions and not any(different.values()),
                      f'Current fixed selection changed a real negative-bearing title: {family} {budget}')
    return dict(
        titles={n: f'U+{ord(text[0]):04X}' for n, text in titles.items()},
        negative_at_size={px: sorted(ids) for px, ids in negative.items()},
        measured=control,
        counts=counter, exact=scenarios,
    )


def synthetic_controls(rt, work, inputs, family, refs):
    strict = exact.build_exact(refs['control'], TEST_MAP)
    alias = exact.build_exact(refs['control'], {
        **TEST_MAP, ' ' + LONG_NEGATIVE: 'narrow', ' ' + NEAR_EDGE: 'narrow',
    })
    faces = dict(control=refs['control'], narrow=refs['narrow'], strict=strict, alias=alias)
    cases = {mode: draw_cases(rt, work, inputs, f'D1Bearing{family}Test{mode}', blob, SYNTHETIC)
             for mode, blob in faces.items()}
    checks = {}
    for px in pop.SIZES:
        original, reference, exact_runs, alias_runs = (cases[mode][px] for mode in faces)
        negative = exact_runs['long_negative']
        positive = exact_runs['long_nonnegative']
        neg = 'long_negative'
        check = {
            'short_negative_keeps_original': exact_runs['short_negative'] == original['short_negative'],
            'negative_is_padded': negative['bearing'] < 0 and negative['prefixed_space'],
            'strict_negative_measurement_selects_narrow': negative['rect'] == reference[neg]['rect'],
            'strict_negative_draw_uses_original': (
                negative['raw_size'] == original[neg]['raw_size']
                and negative['ink_shape_sha256'] == original[neg]['ink_shape_sha256']
            ),
            'nonnegative_matches_narrow': positive['bearing'] >= 0 and positive == reference['long_nonnegative'],
            'alias_recovers_negative': alias_runs[neg] == reference[neg],
            'literal_space_not_padded': not exact_runs['literal_space']['prefixed_space'],
            'literal_space_strict_keeps_original': exact_runs['literal_space'] == original['literal_space'],
            'alias_also_switches_literal_space': alias_runs['literal_space'] == reference['literal_space'],
            'alias_keeps_two_literal_spaces': alias_runs['literal_two_spaces'] == original['literal_two_spaces'],
            'near_edge_recovers_narrow': alias_runs['near_edge_negative'] == reference['near_edge_negative'],
        }
        if family == 'upright':
            check['near_edge_overflow_recovered'] = (
                exact_runs['near_edge_negative']['ink_past_left'] > 0
                and alias_runs['near_edge_negative']['ink_past_left'] == 0
            )
        paint.require(all(check.values()), f'Unexpected synthetic bearing result: {family} {px} {check}')
        checks[px] = check
    return dict(texts=SYNTHETIC, validations=checks, measures=cases)


def run(sources):
    inputs = paint.install_context(sources)
    trials = {}
    with paint.runtime() as rt, paint.scratch_space() as work:
        for family, refs in inputs.faces.items():
            trials[family] = dict(real=real_controls(rt, work, inputs, family, refs),
                                  synthetic=synthetic_controls(rt, work, inputs, family, refs))
    return dict(
        build=25892462, live=False, population=len(inputs.titles),
        literal_initial_space_count=sum(t.text.startswith(' ') for t in inputs.titles),
        source_widths_sha256=ctx.sha(exact.CHOICES.read_bytes()),
        source_fonts_sha256={name: ctx.sha(blob) for name, blob in sources.items()},
        cairo_extension_sha256=paint.CAIRO_SHA, dll_sha256=ctx.DLL_HASHES, families=trials,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', type=Path, required=True, help='Three verified upstream ZIPs')
    parser.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    data = (json.dumps(run(upright.load_sources(args.archives)), ensure_ascii=False, indent=2) + '\n').encode()
    path = HERE / 'd1-bearing.json'
    paint.require(path.resolve() == path and not path.is_symlink(), 'Unsafe output path')
    if args.record:
        path.write_bytes(data)
    else:
        paint.require(path.read_bytes() == data, 'Bearing evidence differs')
    print(path.name, ctx.sha(data))


if __name__ == '__main__':
    main()
