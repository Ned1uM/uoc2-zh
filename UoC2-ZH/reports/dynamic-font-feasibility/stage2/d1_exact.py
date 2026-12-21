"""Fixed-size, whole-glyph-run GSUB experiment for offline SDL_ttf."""
import argparse
from collections import Counter, defaultdict
from contextlib import ExitStack
import csv
import ctypes as ct
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_context as ctx
from d1_exact_cases import NESTED, PROBES, TARGET
import d1_population as pop
import d1_upright as upright

require = ctx.require
ALTERNATES = ('narrow', 'extra')
CHOICES = HERE / 'd1-population-widths.csv'


def build_exact(control, mapping):
    """Return GSUB-enriched font bytes; mapping values are control/narrow/extra."""
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    from fontTools.ttLib import TTFont

    font = TTFont(BytesIO(control), recalcTimestamp=False, recalcBBoxes=False)
    require('GSUB' not in font, 'Exact rules require the no-GSUB reference face')
    cmap = font.getBestCmap()
    order = font.getGlyphOrder()
    inventory = set(order)
    by_length = defaultdict(list)
    seen = {}
    for text, mode in sorted(mapping.items()):
        require(mode in pop.REFS, f'Unknown reference tier: {mode}')
        require(text and all(ord(ch) in cmap and cmap[ord(ch)] != '.notdef' for ch in text),
                f'Unmapped target text: {text!r}')
        sequence = tuple(cmap[ord(ch)] for ch in text)
        require(sequence not in seen or seen[sequence] == mode, f'Cmap target collision: {text!r}')
        if sequence in seen:
            continue
        seen[sequence] = mode
        if mode != 'control':
            by_length[len(sequence)].append((sequence, mode))
    if not by_length:
        return control

    declarations = [
        'languagesystem DFLT dflt;', 'languagesystem hani dflt;', 'languagesystem latn dflt;',
        f"@All = [{' '.join(order)}];",
    ]
    classes = {}
    for mode in ALTERNATES:
        base = sorted({name for name in cmap.values() if f'{name}.{mode}' in inventory})
        require(base, f'No reference alternate glyphs for {mode}')
        classes[mode] = set(base)
        declarations += [
            f"@Base_{mode} = [{' '.join(base)}];",
            f"@Shape_{mode} = [{' '.join(f'{name}.{mode}' for name in base)}];",
        ]
    rules = [*declarations, 'feature calt {']
    gaps = {mode: set() for mode in ALTERNATES}
    for length in sorted(by_length, reverse=True):
        rules.append(f'lookup Start{length} {{')
        matches = []
        for sequence, mode in by_length[length]:
            eligible = [index for index, name in enumerate(sequence) if name in classes[mode]]
            require(eligible, f'Target has no {mode} alternate: {sequence}')
            start = eligible[0]
            first = sequence[start]
            match = ' '.join([*sequence[:start], f"{first}'", *sequence[start + 1:]])
            for left, right in zip(eligible, eligible[1:]):
                if right > left + 1:
                    gaps[mode].add(sequence[left + 1:right])
            matches.append((match, f'{first}.{mode}'))
            # Either adjacent glyph, including .notdef, suppresses a start.
            rules.append(f'  ignore sub @All {match}, {match} @All;')
        rules += [f'  sub {match} by {alternate};' for match, alternate in matches]
        rules.append(f'}} Start{length};')
    rules.append('lookup Follow {')
    for mode in ALTERNATES:
        rules.append(f"  sub @Shape_{mode} @Base_{mode}' by @Shape_{mode};")
        # Some reference tiers share separator glyphs with the original
        # tier. Propagate across just the gaps present in a selected title.
        for gap in sorted(gaps[mode]):
            between = ' '.join(gap)
            rules.append(f"  sub @Shape_{mode} {between} @Base_{mode}' by @Shape_{mode};")
    rules.append('} Follow;')
    rules.append('} calt;')
    addOpenTypeFeaturesFromString(font, '\n'.join(rules), tables=['GSUB'])
    result = upright.save_font(font)
    with TTFont(BytesIO(control), lazy=True) as original, TTFont(BytesIO(result), lazy=True) as built:
        for table in ('cmap', 'GPOS', 'hmtx', 'glyf', 'CFF '):
            require((table in original) == (table in built)
                    and (table not in original or original.reader[table] == built.reader[table]),
                    f'Exact rules changed {table}')
        require(original.getGlyphOrder() == built.getGlyphOrder(), 'Exact rules changed glyph order')
    return result


def choose_from_csv(titles, family, scenario):
    """Partition selectors into titles with a reference and explicit width failures."""
    by_n = {title.n: title.text for title in titles}
    mapping = {}
    unavailable = set()
    with CHOICES.open(encoding='utf8', newline='') as choices:
        for row in csv.DictReader(choices):
            if row['family'] != family:
                continue
            mode = row[f'selection_{scenario}']
            n = int(row['n'])
            require(n in by_n, f'Unknown selection n: {n}')
            if mode == 'none':
                unavailable.add(n)
                mode = 'extra'
            if mode != 'control':
                mapping[by_n[n]] = mode
    return mapping, unavailable


def compare_raster(draw, ttf, exact, reference, text):
    actual = ctx.measured(ttf, draw, exact, text)
    expected = ctx.measured(ttf, draw, reference, text)
    return actual == expected, len(actual[0]), len(expected[0])


def probe_boundaries(sdl, ttf, faces):
    # A dedicated rule with a single target keeps split pieces and extensions
    # independent of any other measured title that might be genuinely eligible.
    exact = build_exact(faces['control'], {TARGET: 'extra'})
    nested = build_exact(faces['control'], NESTED)
    draw = ctx.renderer(sdl, ttf)
    packet = {}
    for px in pop.SIZES:
        detail = packet[px] = {}
        with ExitStack() as stack:
            blobs = {**{mode: faces[mode] for mode in pop.REFS}, 'exact': exact, 'nested': nested}
            handles = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                       for mode, blob in blobs.items()}
            for key, (text, mode) in PROBES.items():
                equal, actual_w, expected_w = compare_raster(
                    draw, ttf, handles['exact'], handles[mode], text,
                )
                detail[key] = dict(expected=mode, equal=equal, actual_w=actual_w, reference_w=expected_w)
            for number, (text, mode) in enumerate(NESTED.items(), 1):
                equal, actual_w, expected_w = compare_raster(
                    draw, ttf, handles['nested'], handles[mode], text,
                )
                detail[f'nested_positive_{number}'] = dict(
                    text=text, expected=mode, equal=equal, actual_w=actual_w, reference_w=expected_w,
                )
            # These C-string inputs are identical at the boundary. This is
            # a measured API limitation, not a claim of Unicode-string safety.
            nul = ctx.measured(ttf, draw, handles['exact'], TARGET + '\0A')
            reference = ctx.measured(ttf, draw, handles['extra'], TARGET)
            detail['embedded_nul_truncates'] = dict(matches_prefix_at_api=nul == reference, width=len(nul[0]))
    return packet


def rule_mutations(text):
    middle = len(text) // 2
    return {
        'ascii_prefix': 'A' + text,
        'ascii_suffix': text + 'A',
        'unknown_prefix': '\U0010FFFF' + text,
        'unknown_suffix': text + '\U0010FFFF',
        'repeat': text + text,
        'first_piece': text[:middle],
        'second_piece': text[middle:],
    }


def validate_population(sdl, ttf, faces, exact, titles, mapping, unavailable, scenario):
    detail = {}
    joint_fit = {title.n for title in titles}
    draw = ctx.renderer(sdl, ttf)
    for index, px in enumerate(pop.SIZES):
        limit = pop.BUDGETS[scenario][index]
        failures = []
        mutation_failures = []
        mutation_count = 0
        widths = Counter()
        with ExitStack() as stack:
            opened = {mode: stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                      for mode, blob in {**{k: faces[k] for k in pop.REFS}, 'exact': exact}.items()}
            for title in titles:
                mode = mapping.get(title.text, 'control')
                equal, actual_w, expected_w = compare_raster(draw, ttf, opened['exact'], opened[mode], title.text)
                widths['fits'] += actual_w <= limit
                widths['exact_pixel_matches'] += equal
                widths['unavailable_fits_at_this_size'] += title.n in unavailable and actual_w <= limit
                if actual_w > limit:
                    joint_fit.discard(title.n)
                if not equal or (title.n not in unavailable and actual_w > limit):
                    failures.append(dict(n=title.n, mode=mode, matches_pixels=equal,
                                         actual_w=actual_w, reference_w=expected_w))
                if mode != 'control':
                    for key, mutation in rule_mutations(title.text).items():
                        alternate = mapping.get(mutation, 'control')
                        equal, actual_w, expected_w = compare_raster(
                            draw, ttf, opened['exact'], opened[alternate], mutation,
                        )
                        mutation_count += 1
                        if not equal:
                            mutation_failures.append(dict(
                                n=title.n, mutation=key, mode=alternate, actual_w=actual_w,
                                reference_w=expected_w,
                            ))
        detail[px] = dict(counts=widths, failures=failures, mutation_count=mutation_count,
                          mutation_failures=mutation_failures)
    return dict(at_each_size=detail, joint_fit=len(joint_fit),
                unavailable_that_fit_both=sorted(joint_fit & unavailable))


def summarize(game, sources, localization=None):
    import fontTools
    from fontTools.ttLib import TTFont

    titles, corpus = pop.population(game, localization)
    chars = set('A ' + ''.join(title.text for title in titles))
    faces = pop.build_population_faces(sources, chars)
    sdl, ttf = ctx.bind_game(game)
    version = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(part) for part in version))
    require(ttf.TTF_Init() == 0, 'SDL_ttf init failed')
    evidence = {}
    unavailable_rows = []
    try:
        for family, refs in faces.items():
            item = evidence[family] = dict(boundary_probes=probe_boundaries(sdl, ttf, refs), scenarios={})
            for scenario, budgets in pop.BUDGETS.items():
                mapping, unavailable = choose_from_csv(titles, family, scenario)
                exact = build_exact(refs['control'], mapping)
                with TTFont(BytesIO(exact), lazy=True) as font:
                    compiled = dict(control_bytes=len(refs['control']), prototype_bytes=len(exact),
                                    gsub_bytes=len(font.reader['GSUB']))
                item['scenarios'][scenario] = dict(
                    budgets=budgets, rule_targets=dict(Counter(mapping.values())), unavailable=len(unavailable),
                    size=compiled, **validate_population(
                        sdl, ttf, refs, exact, titles, mapping, unavailable, scenario,
                    ),
                )
                unavailable_rows.extend((family, scenario, n) for n in sorted(unavailable))
    finally:
        ttf.TTF_Quit()
    unavailable_csv = StringIO(newline='')
    writer = csv.writer(unavailable_csv, lineterminator='\n')
    writer.writerow(['family', 'scenario', 'n'])
    writer.writerows(unavailable_rows)
    output = dict(
        build=25892462, live=False, source_widths_sha256=ctx.sha(CHOICES.read_bytes()),
        population=corpus, fonttools=fontTools.__version__, harfbuzz=[part.value for part in version],
        dll_sha256=ctx.DLL_HASHES, reference_unavailable_display='extra', families=evidence,
    )
    return {
        'd1-exact.json': (json.dumps(output, ensure_ascii=False, indent=2) + '\n').encode(),
        'd1-exact-unavailable.csv': unavailable_csv.getvalue().encode(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archives', type=Path, required=True, help='Three verified upstream ZIPs')
    parser.add_argument('--game', type=Path, default=ctx.p.GAME, help='Local Windows game root')
    parser.add_argument('--localization', type=Path, help='Pinned v1.5.1 strings.yml override')
    parser.add_argument('--wheel', type=Path, help='Verified FontTools 4.69.1 wheel')
    parser.add_argument('--record', action='store_true')
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    for name, data in summarize(args.game, upright.load_sources(args.archives), args.localization).items():
        path = HERE / name
        require(path.resolve() == path and not path.is_symlink(), f'Unsafe output: {name}')
        if args.record:
            path.write_bytes(data)
        else:
            require(data == path.read_bytes(), f'Archive differs: {name}')
        print(name, ctx.sha(data))


if __name__ == '__main__':
    main()
