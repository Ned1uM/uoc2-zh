"""Joint 22/33 px width selection across the deduplicated D1-E title population."""
import argparse
from collections import Counter
from contextlib import ExitStack
import csv
import ctypes as ct
from functools import cache
from io import StringIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
# Keep the archived width policy usable without Windows-only dependencies.

REFS = ('control', 'narrow', 'extra')
MODES = ('upstream', *REFS, 'contextual')
SIZES = (22, 33)
BUDGETS = {'base': (232, 349), 'tight': (222, 339)}
POPULATION_SIZE = 5392


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def pick_widest(widths, budgets):
    """Return the widest reference fitting at both sizes, or None."""
    cap22, cap33 = budgets
    for mode in REFS:
        w22, w33 = widths[mode]
        if w22 <= cap22 and w33 <= cap33:
            return mode
    return None


def population(game=None, localization=None):
    """Return the ordered, deduplicated tuple of Title records and source stats."""
    import d1_real_samples as fixtures
    titles, stats = fixtures.load_title_corpus(game, localization)
    require(len(titles) == POPULATION_SIZE, f'Population differs: {len(titles)} titles')
    require(len({t.n for t in titles}) == len(titles), 'Duplicate primary n')
    return titles, stats


def build_population_faces(sources, chars):
    import d1_context as ctx
    import d1_upright as upright
    missing = {key: ''.join(sorted(chars - upright.source_coverage(blob)))
               for key, blob in sources.items()}
    require(not any(missing.values()), f'Population missing source glyphs: {missing}')
    with patch.dict(ctx.TIERS, extra=(17, 0.72)):
        smiley = ctx.build_faces(sources['smiley'], chars)
    return {
        'upright': {'upstream': sources['condensed'], **upright.build_faces(sources, chars)},
        'smiley': {'upstream': sources['smiley'], **smiley},
    }


def measure_widths(sdl, ttf, faces, titles):
    import d1_context as ctx
    integer, pointer = ct.c_int, ct.c_void_p
    glyph = ctx.bind(ttf, 'TTF_GlyphMetrics32', integer, pointer, ct.c_uint32,
                     *([ct.POINTER(integer)] * 5))
    report = {t.n: dict(widths={key: [] for key in MODES}, bearings={key: [] for key in ('upstream', 'control')})
              for t in titles}
    for px in SIZES:
        with ExitStack() as stack:
            handles = {key: stack.enter_context(ctx.font_handle(sdl, ttf, faces[key], px))
                       for key in MODES}

            @cache
            def left_bearing(face, codepoint):
                left = integer()
                require(glyph(handles[face], codepoint, ct.byref(left), None, None, None, None) == 0,
                        f'Initial cmap metric failed: U+{codepoint:04X} at {px} px')
                return left.value

            width, height = integer(), integer()
            for title in titles:
                row = report[title.n]
                encoded = title.text.encode('utf8')
                for key, handle in handles.items():
                    status = ttf.TTF_SizeUTF8(handle, encoded, ct.byref(width), ct.byref(height))
                    require(status == 0 and width.value > 0,
                            f'SDL_ttf width failed: {key} UoC2 title {title.n}, {px} px')
                    row['widths'][key].append(width.value)
                for face in row['bearings']:
                    row['bearings'][face].append(left_bearing(face, ord(title.text[0])))
            left_bearing.cache_clear()
    return report


def compare_context(widths, budgets, selection):
    actual22, actual33 = widths['contextual']
    cap22, cap33 = budgets
    if actual22 > cap22 or actual33 > cap33:
        return 'all_tiers_overflow' if selection is None else 'needed_more_compression'
    if selection is None:
        return 'context_only_fits'
    target22, target33 = widths[selection]
    if actual22 <= target22 and actual33 <= target33 and (actual22, actual33) != (target22, target33):
        return 'overcompressed'
    return 'fits'


def grouped_bearings(titles, measured):
    output = {}
    for mode in ('upstream', 'control'):
        for index, px in enumerate(SIZES):
            by_codepoint = Counter(f'U+{ord(title.text[0]):04X}'
                                   for title in titles if measured[title.n]['bearings'][mode][index] < 0)
            output[f'{mode}_{px}'] = dict(titles=sum(by_codepoint.values()),
                                         by_codepoint=dict(sorted(by_codepoint.items())))
    return output


def csv_bytes(rows, fields):
    buffer = StringIO(newline='')
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode('utf8')


def summarize(titles, results):
    per_title, overflow, families = [], [], {}
    width_fields = [f'{key}_{px}' for key in MODES for px in SIZES]
    bearing_fields = [f'{key}_initial_cmap_lsb_{px}' for key in ('upstream', 'control') for px in SIZES]
    fields = ['family', 'n', 'length', 'has_space', 'max_run', *width_fields, *bearing_fields,
              'selection_base', 'selection_tight', 'calt_base', 'calt_tight']
    for family, measured in results.items():
        selection_counts = {scenario: Counter() for scenario in BUDGETS}
        context_counts = {scenario: Counter() for scenario in BUDGETS}
        whitespace = Counter()
        whitespace_context = {scenario: Counter() for scenario in BUDGETS}
        actual_joint_fits = {scenario: Counter() for scenario in BUDGETS}
        measurements = dict()
        first_failures = {}
        for title in titles:
            packet = measured[title.n]
            widths, bearings = packet['widths'], packet['bearings']
            selections = {scenario: pick_widest(widths, budget) for scenario, budget in BUDGETS.items()}
            outcomes = {scenario: compare_context(widths, budget, selections[scenario])
                        for scenario, budget in BUDGETS.items()}
            max_run = max(map(len, title.text.split()))
            has_space = any(ch.isspace() for ch in title.text)
            if has_space:
                whitespace['titles'] += 1
                whitespace['length_reaches_14_but_every_run_shorter'] += len(title.text) >= 14 > max_run
                whitespace['length_reaches_17_but_every_run_shorter'] += len(title.text) >= 17 > max_run
                whitespace['same_width_as_control'] += widths['contextual'] == widths['control']
                whitespace['different_width_from_control'] += widths['contextual'] != widths['control']
                whitespace['difference_on_14_length_boundary'] += (
                    len(title.text) >= 14 > max_run and widths['contextual'] != widths['control']
                )
            for scenario, budgets in BUDGETS.items():
                selection_counts[scenario][selections[scenario] or 'none'] += 1
                context_counts[scenario][outcomes[scenario]] += 1
                if has_space:
                    whitespace_context[scenario][outcomes[scenario]] += 1
                for key, (w22, w33) in widths.items():
                    if w22 <= budgets[0] and w33 <= budgets[1]:
                        actual_joint_fits[scenario][key] += 1

            record = dict(family=family, n=title.n, length=len(title.text), has_space=int(has_space),
                          max_run=max_run)
            for key, pair in widths.items():
                record.update({f'{key}_{px}': width for px, width in zip(SIZES, pair, strict=True)})
            for key, pair in bearings.items():
                record.update({f'{key}_initial_cmap_lsb_{px}': value
                               for px, value in zip(SIZES, pair, strict=True)})
            record.update({f'selection_{scenario}': mode or 'none' for scenario, mode in selections.items()})
            record.update({f'calt_{scenario}': outcome for scenario, outcome in outcomes.items()})
            if any(mode != 'control' for mode in selections.values()):
                per_title.append(record)
            first = next((scenario for scenario, mode in selections.items() if mode is None), None)
            if first is not None:
                overflow.append({**record, 'first_no_reference_at': first})
                rank = (len(title.text), title.n)
                if first not in first_failures or rank < first_failures[first]:
                    first_failures[first] = rank
            measurements[title.n] = tuple(widths['upstream']) != tuple(widths['control'])

        families[family] = dict(
            fits_by_face=actual_joint_fits,
            widest_reference=selection_counts,
            contextual_vs_reference=context_counts,
            whitespace=whitespace,
            whitespace_contextual_vs_reference=whitespace_context,
            negative_initial_cmap_lsb=grouped_bearings(titles, measured),
            upstream_control_width_pair_differs=sum(measurements.values()),
            shortest_no_reference_by_first_scenario={
                key: {'length': rank[0], 'n': rank[1]} for key, rank in first_failures.items()
            },
        )
    return families, csv_bytes(per_title, fields), csv_bytes(overflow, [*fields, 'first_no_reference_at'])


def run(game, sources, localization=None):
    import d1_context as ctx
    import fontTools

    titles, corpus = population(game, localization)
    chars = set('A ' + ''.join(t.text for t in titles))
    by_family = build_population_faces(sources, chars)
    sdl, ttf = ctx.bind_game(game)
    version = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(part) for part in version))
    require(ttf.TTF_Init() == 0, 'SDL_ttf init failed')
    try:
        measured = {family: measure_widths(sdl, ttf, faces, titles) for family, faces in by_family.items()}
    finally:
        ttf.TTF_Quit()
    families, choices, overflow = summarize(titles, measured)
    report = dict(
        build=25892462, localization='v1.5.1', live=False, population=corpus,
        fonttools=fontTools.__version__, harfbuzz=[part.value for part in version], dll_sha256=ctx.DLL_HASHES,
        source_sha256={key: ctx.sha(blob) for key, blob in sources.items()}, cmap=''.join(sorted(chars)),
        sizes=SIZES, budgets=BUDGETS, policy=REFS,
        rules=dict(narrow=14, extra=17, upright_space_breaks_context=True, smiley_space_breaks_context=False),
        families=families,
        csv_sha256={'choices': ctx.sha(choices), 'overflow': ctx.sha(overflow)},
    )
    return {
        'd1-population.json': (json.dumps(report, ensure_ascii=False, indent=2) + '\n').encode(),
        'd1-population-widths.csv': choices,
        'd1-population-overflow.csv': overflow,
    }


def main():
    import d1_context as ctx
    import d1_upright as upright
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', type=Path, required=True, help='Three verified upstream ZIPs')
    parser.add_argument('--game', type=Path, default=ctx.p.GAME, help='Local Windows game root')
    parser.add_argument('--localization', type=Path, help='Pinned v1.5.1 strings.yml override')
    parser.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    sources = upright.load_sources(args.archives)
    for name, data in run(args.game, sources, args.localization).items():
        output = HERE / name
        require(output.resolve() == output and not output.is_symlink(), f'Unsafe output: {name}')
        if args.record:
            output.write_bytes(data)
        else:
            require(output.read_bytes() == data, f'Archive differs: {name}')
        print(name, ctx.sha(data))


if __name__ == '__main__':
    main()
