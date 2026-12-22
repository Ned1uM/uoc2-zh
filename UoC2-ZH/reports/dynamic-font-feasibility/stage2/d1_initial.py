"""Keep the first A unaltered in two exact D1 title rules and their padding aliases."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "d1-initial.json"
TARGETS = (15938, 15939)


def preserve_initials(features, cmap, glyphs, initials):
    """Move each exact start past A, keeping both whole-title guards."""
    changes = {}
    for title, tier in initials.items():
        a, start, *rest = (cmap[ord(ch)] for ch in title)
        if not {f"{a}.{tier}", f"{start}.{tier}"} <= glyphs:
            raise ValueError("Missing alternate for an initial rule")
        for left in ([], [cmap[32]]):
            old = " ".join([*left, a + "'", start, *rest])
            new = " ".join([*left, a, start + "'", *rest])
            changes[f"  ignore sub @All {old}, {old} @All;"] = f"  ignore sub @All {new}, {new} @All;"
            changes[f"  sub {old} by {a}.{tier};"] = f"  sub {new} by {start}.{tier};"
    lines = [changes.pop(line, line) for line in features.splitlines()]
    if changes:
        raise ValueError("Generated feature is missing an exact initial rule")
    return "\n".join(lines)


def build_base(spaced, ordinary, prefix_rules, initials):
    """Combine established aliases with explicit titles preserving their first A."""
    import d1_prefix as prefix
    import d1_spacing as spacing
    from fontTools.feaLib import builder

    if not initials:
        return prefix.build_with_prefixes(spaced, ordinary, prefix_rules)
    if set(prefix_rules) & initials.keys() or any(len(title) < 2 or not title.startswith("A") for title in initials):
        raise ValueError("Initial-preserving rules require separate A-headed titles")
    aliases = {**prefix_rules, **initials}
    expanded = prefix.expanded_rules(ordinary, aliases)
    compile_features = builder.addOpenTypeFeaturesFromString

    def compile_initials(font, features, **kwargs):
        cmap, glyphs = font.getBestCmap(), set(font.getGlyphOrder())
        features = prefix.keep_prefix_advance(features, cmap, glyphs, aliases)
        features = preserve_initials(features, cmap, glyphs, initials)
        return compile_features(font, features, **kwargs)

    with patch.object(builder, "addOpenTypeFeaturesFromString", compile_initials):
        return spacing.build_from_spaced(spaced, expanded)


def load_selection():
    """Return only the primary IDs with verified initial-preserving tiers."""
    return {int(n): tier for n, tier in json.loads(EVIDENCE.read_bytes())["selected"].items()}


def choose(rt, work, inputs, base):
    import d1_prefix as prefix
    import d1_profiles as profiles
    import d1_spacing as spacing

    selected, accepted = {}, {}
    trials = {n: [] for n in TARGETS}
    for i, tier in enumerate(prefix.TIERS):
        ids = [n for n in TARGETS
               if n not in selected and tier in prefix.tiers_for(inputs, n, spacing.PUNCTUATION)]
        if not ids:
            continue
        mapping = {inputs.titles[n]: tier for n in ids}
        blob = build_base(base, mapping, {}, mapping)
        records = prefix.replay_titles(rt, work, inputs, f"D1InitialTier{i}", blob, ids)
        for n, data in records.items():
            measured = [rec["rect"]["w"] for rec, _ in data]
            drawn = [rec["painted_rect"][2] for rec, _ in data]
            agrees = all(prefix.measurement_matches(rec) and rec["prefixed_space"] for rec, _ in data)
            gaps = profiles.margins_for(inputs, data, profiles.types_for(inputs, n))
            trials[n].append(dict(tier=tier, measured=measured, drawn=drawn, rect_match=agrees, gaps=gaps))
            if agrees and profiles.fits(gaps):
                selected[n], accepted[n] = tier, data
    return selected, accepted, trials


def check_boundaries(baseline, variant, controls, selected):
    import d1_prefix as prefix
    import d1_profiles as profiles

    counts, result = Counter(), {}
    for n in controls:
        profiles.require(baseline[n] == variant[n], f"Unrelated strings changed at {n}")
        counts["unrelated_strings"] += len(variant[n])
    for n in TARGETS:
        if n not in selected:
            profiles.require(baseline[n] == variant[n], f"Unselected title changed at {n}")
            continue
        for key in ("two", "leading", "trailing"):
            profiles.require(baseline[n][key] == variant[n][key], f"Exact boundary changed: {n}/{key}")
            counts["boundary_strings"] += 1
        sizes = []
        for i, (plain, literal, old) in enumerate(zip(variant[n]["plain"], variant[n]["one"],
                                                     baseline[n]["plain"], strict=True)):
            profiles.require(prefix.measurement_matches(plain) and plain["prefixed_space"]
                             and not literal["prefixed_space"] and plain["raw_size"] == literal["raw_size"],
                             f"Native prefix or geometry changed at {n}/{i}")
            profiles.require(plain["ink"]["bounds"] == literal["ink"]["bounds"]
                             and plain["located_ink"] == literal["located_ink"],
                             f"Raw padding and literal-space rasters differ at {n}/{i}")
            profiles.require(plain["ink"] != old["ink"], f"Selected title did not change at {n}/{i}")
            counts["exact_plain_and_literal_scales"] += 1
            sizes.append(dict(measured=[plain["rect"][key] for key in ("w", "h")],
                              drawn=plain["painted_rect"][2:], raw=plain["raw_size"],
                              ink_bounds=plain["ink"]["bounds"], raster=plain["ink"]["sha256"]))
        result[n] = sizes
    return dict(counts), result


def check_components(rt, inputs, base, variant, selected):
    """Verify intact native ink for A and its next glyph in SDL's full title mask."""
    import d1_context as context
    import d1_spacing as spacing
    from d1_paint import require

    sdl, ttf = context.bind_game(rt.p.GAME)
    raster = rt.native.renderer(sdl, ttf)
    evidence = {}
    for n, tier in selected.items():
        title = inputs.titles[n]
        first_han = title[1]
        witness = spacing.build_from_spaced(base, {first_han: tier})
        rows = []
        for px in (22, 33):
            with (context.font_handle(sdl, ttf, base, px) as control,
                  context.font_handle(sdl, ttf, variant, px) as selected_face,
                  context.font_handle(sdl, ttf, witness, px) as suffix_face):
                head = context.measured(ttf, raster, control, " A")
                next_char = context.measured(ttf, raster, suffix_face, first_han)
                full = context.measured(ttf, raster, selected_face, " " + title)
            head_width, full_width = len(head[0]), len(full[0])
            require(head == [row[:head_width] for row in full], f"Original A changed at {n}/{px}")
            following_width = len(next_char[0])
            following = [row[head_width:head_width + following_width] for row in full]
            overlap = [actual - single
                       for row, isolated in zip(following, next_char, strict=True)
                       for actual, single in zip(row, isolated, strict=True)]
            require(min(overlap) >= 0, f"First Han glyph lost ink beside A at {n}/{px}")
            gaps = [head_width - len(left.rstrip(b"\0")) + following_width - len(right.lstrip(b"\0"))
                    for left, right in zip(head, following, strict=True) if any(left) and any(right)]
            require(gaps and min(gaps) >= 0, f"No measurable A/next-glyph seam at {n}/{px}")
            rows.append(dict(px=px, a_intact=True, first_han_intact=True,
                             next_glyph_added_pixels=sum(value > 0 for value in overlap),
                             a_surface_width=head_width, first_han_surface_width=following_width, min_gap=min(gaps),
                             raw_size=[full_width, len(full)]))
        evidence[n] = rows
    return evidence


def outputs(sources):
    """Repaint two A-headed titles, including the existing 22 prefix targets as controls."""
    import d1_combined as combined
    import d1_prefix as prefix
    import d1_profiles as profiles
    import d1_refine as refine
    import d1_replay as replay

    old, aliases, tighter, repairs, plans = combined.choices()
    paint = profiles.paint
    with paint.runtime() as rt, paint.scratch_space() as work:
        direct, conditional, resources = profiles.read_roster()
        kinds = set.union(*(direct[n] | conditional.get(n, set()) for n in TARGETS))
        scoped = {kind: resources[kind] for kind in sorted(kinds)}
        with patch.object(profiles, "read_roster", return_value=(direct, conditional, scoped)):
            inputs = profiles.load_all(rt, work, sources, build_fonts=False)
        base = replay.expanded_base(sources, inputs.titles)
        selected, accepted, trials = choose(rt, work, inputs, base)
        prefixed = {inputs.titles[n]: tier for n, tier in aliases.items()}
        initials = {inputs.titles[n]: tier for n, tier in selected.items()}
        prior = old | aliases | tighter | repairs
        ordinary = {inputs.titles[n]: tier for n, tier in (prior | selected).items()}
        before = combined.build(base, inputs.titles, prior, aliases, plans)
        after = refine.build_refined(base, ordinary, plans,
                                     build_base=lambda spaced, rules: build_base(spaced, rules, prefixed, initials))
        candidates = sorted(n for n, title in inputs.titles.items() if title.startswith("A")
                            and n not in TARGETS and n not in aliases)
        controls = sorted(set(aliases) | set(candidates))
        first = prefix.draw_variants(rt, work, inputs, "D1InitialBefore", before, TARGETS, controls, selected)
        second = prefix.draw_variants(rt, work, inputs, "D1InitialAfter", after, TARGETS, controls, selected)
        boundary, actual = check_boundaries(first, second, controls, selected)
        components = check_components(rt, inputs, base, after, selected)
        for n in selected:
            profiles.require([row["raw_size"] for row in components[n]] == [row["raw"] for row in actual[n]],
                             f"SDL witness and Scratch disagree on raw size at {n}")
        baseline = prefix.replay_titles(rt, work, inputs, "D1InitialPrior", before, TARGETS)
        final = prefix.replay_titles(rt, work, inputs, "D1InitialMixed", after, TARGETS)
        pairs = {}
        for n, data in final.items():
            profiles.require(profiles.signature(data) == profiles.signature(accepted.get(n, baseline[n])),
                             f"Mixed build disagrees with independent trial: {n}")
            before_pairs = prefix.pair_limits(inputs, n, baseline[n])
            after_pairs = prefix.pair_limits(inputs, n, data)
            profiles.require(not profiles.fits(profiles.worst([row[2:] for row in before_pairs]))
                             and profiles.fits(profiles.worst([row[2:] for row in after_pairs])) == (n in selected),
                             f"Unexpected initial clearance: {n}")
            pairs[n] = {"before": before_pairs, "after": after_pairs}
        _, restored = paint.isolated(rt, work)
        profiles.require(restored == inputs.unit, "Initial probe did not withdraw its trial")
        profiles.check_assets(rt, inputs)
    return dict(build=25892462, live=False, points=670, y=prefix.ANCHOR,
                scales=prefix.SCALES, px=[22, 33], gaps=prefix.MARGIN,
                base_sha256=replay.sha(base), original_sha256=replay.sha(before), mixed_sha256=replay.sha(after),
                targets=TARGETS, preserved_prefix_titles=sorted(aliases), other_a_controls=candidates,
                selected=selected, trials=trials, actual=actual, pairs=pairs, boundary=boundary,
                components=components)


def main():
    parser = argparse.ArgumentParser(description=outputs.__doc__)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(HERE))
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    from d1_paint import require
    from d1_upright import load_sources

    data = (json.dumps(outputs(load_sources(args.archives)), indent=2) + "\n").encode()
    require(EVIDENCE.resolve() == EVIDENCE and not EVIDENCE.is_symlink(), "Unsafe output")
    if args.record:
        EVIDENCE.write_bytes(data)
    else:
        require(data == EVIDENCE.read_bytes(), "Archived result differs")
    print(EVIDENCE.name, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
