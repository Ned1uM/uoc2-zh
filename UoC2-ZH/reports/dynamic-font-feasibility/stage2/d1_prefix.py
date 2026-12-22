"""Replay the 24 D1 headings blocked by Scratch's automatic U+0020 prefix."""

import argparse
from collections import Counter
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "d1-prefix.json"
TIERS = ("narrow", "extra", "extratight", "extra20", "extra20tight", "extra18", "extra18tight")
SCALES = (100, 150)
MARGIN = (2, 3)
ANCHOR = 18


def expanded_rules(ordinary_rules, prefix_rules):
    """Add one exact, single-U+0020 spelling per explicitly approved title."""
    rules = dict(ordinary_rules)
    for title, tier in prefix_rules.items():
        if not title or title[0].isspace() or tier not in TIERS or rules.get(title) != tier:
            raise ValueError("Prefix rule requires a matching unprefixed alternate rule")
        alias = " " + title
        if alias in ordinary_rules:
            raise ValueError("Prefix alias collides with an independent ordinary rule")
        rules[alias] = tier
    return rules


def keep_prefix_advance(features, cmap, glyphs, prefix_rules):
    """Move the first substitution past the leading space in each alias rule."""
    if (32 not in cmap or cmap[32] == ".notdef"
            or any(cp != 32 and name == cmap[32] for cp, name in cmap.items())):
        raise ValueError("Prefix alias requires a distinct U+0020 mapping")
    space = cmap[32]
    changes = {}
    for title, tier in prefix_rules.items():
        first, *rest = (cmap[ord(ch)] for ch in title)
        if f"{space}.{tier}" not in glyphs or f"{first}.{tier}" not in glyphs:
            raise ValueError("Prefix alias requires alternates for the space and first title glyph")
        old = " ".join([space + "'", first, *rest])
        new = " ".join([space, first + "'", *rest])
        changes[f"  ignore sub @All {old}, {old} @All;"] = f"  ignore sub @All {new}, {new} @All;"
        changes[f"  sub {old} by {space}.{tier};"] = f"  sub {new} by {first}.{tier};"
    lines = []
    for line in features.splitlines():
        lines.append(changes.pop(line, line))
    if changes:
        raise ValueError("Expected exact prefix rules missing from the generated feature")
    return "\n".join(lines)


def build_with_prefixes(spaced, ordinary_rules, prefix_rules, *, preserve_space=True):
    """Build exact aliases while retaining Scratch's expected space advance."""
    import d1_spacing as spacing
    from fontTools.feaLib import builder

    rules = expanded_rules(ordinary_rules, prefix_rules)
    if not prefix_rules or not preserve_space:
        return spacing.build_from_spaced(spaced, rules)

    compile_features = builder.addOpenTypeFeaturesFromString

    def compile_aliases(font, features, **kwargs):
        features = keep_prefix_advance(features, font.getBestCmap(), set(font.getGlyphOrder()), prefix_rules)
        return compile_features(font, features, **kwargs)

    with patch.object(builder, "addOpenTypeFeaturesFromString", compile_aliases):
        return spacing.build_from_spaced(spaced, rules)


def load_selection():
    """Return archived primary title IDs and the offline-verified tiers."""
    evidence = json.loads(EVIDENCE.read_bytes())
    return {int(n): tier for n, tier in evidence["selected"].items()}


def archive_inputs():
    """Get the target intersection and exact comparisons from existing archives."""
    profiles = json.loads((HERE / "d1-profiles.json").read_bytes())
    bearing = json.loads((HERE / "d1-bearing.json").read_bytes())
    by_px = bearing["families"]["smiley"]["real"]["negative_at_size"]
    negatives = {int(px): set(ids) for px, ids in by_px.items()}
    negative_ids = set.union(*negatives.values())
    with (HERE / "d1-profiles-failed.csv").open(encoding="utf8", newline="") as stream:
        failures = {int(row["n"]) for row in csv.DictReader(stream)}
    widths = {}
    with (HERE / "d1-profiles-selected.csv").open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["n"])
            if n in failures & negative_ids:
                if row["tier"] != "control":
                    raise ValueError("Unexpected pre-existing alternate for a target")
                widths[n] = tuple(int(row[f"width_{px}"]) for px in (22, 33))
    if len(widths) != profiles["counts"]["titles_prefix_fail"] or set(widths) != failures & negative_ids:
        raise ValueError("Archive disagreement on the failed negative-bearing titles")
    return widths, negatives


def base_font(source, titles):
    """Rebuild the existing 662-code-point Smiley spacing master."""
    import d1_context as context
    import d1_spacing as spacing
    from d1_paint import require
    from d1_upright import source_coverage

    chars = set("".join(titles))
    require(len(chars) == 662 and " " in chars and "A" in chars
            and all(not title[0].isspace() for title in titles),
            "Population coverage or leading-whitespace assumption changed")
    require(chars <= source_coverage(source), "Smiley source missing title glyphs")
    with patch.dict(context.TIERS, extra=(17, 0.72)):
        control = context.build_faces(source, chars)["control"]
    return spacing.add_spacing_glyphs(spacing.optical.add_optical_glyphs(control))


def measurement_matches(rec):
    return [rec["rect"][key] for key in ("x", "y", "w", "h")] == rec["painted_rect"]


def replay_titles(rt, work, inputs, family, blob, ids):
    import d1_paint as paint
    import d1_profiles as profiles

    paths, unit = paint.isolated(rt, work, family, blob)
    with paint.painter(rt, paths) as draw:
        return {n: profiles.measure(draw, inputs, n, unit["unit_font"], ANCHOR) for n in ids}


def tiers_for(inputs, n, punctuation):
    for tier in TIERS:
        if not tier.endswith("tight") or not set(inputs.titles[n]).isdisjoint(punctuation):
            yield tier


def choose(rt, work, inputs, base, targets, preserve_space):
    import d1_spacing as spacing
    import d1_profiles as profiles

    selected, accepted = {}, {}
    trials = {n: [] for n in targets}
    for tier_index, tier in enumerate(TIERS):
        ids = [n for n in targets if n not in selected and tier in tiers_for(inputs, n, spacing.PUNCTUATION)]
        if not ids:
            continue
        mapping = {inputs.titles[n]: tier for n in ids}
        font = build_with_prefixes(base, mapping, mapping, preserve_space=preserve_space)
        name = f"D1PrefixTier{int(preserve_space)}{tier_index}"
        data_by_id = replay_titles(rt, work, inputs, name, font, ids)
        for n, data in data_by_id.items():
            metrics = profiles.margins_for(inputs, data, profiles.types_for(inputs, n))
            measured = [rec["rect"]["w"] for rec, _ in data]
            drawn = [rec["painted_rect"][2] for rec, _ in data]
            agrees = all(measurement_matches(rec) for rec, _ in data)
            trials[n].append(dict(tier=tier, measured=measured, drawn=drawn, rect_match=agrees, gaps=metrics))
            if agrees and profiles.fits(metrics):
                selected[n], accepted[n] = tier, data
        print("base space" if preserve_space else "alternate space", tier,
              len(ids), "tried;", len(selected), "selected", flush=True)
    return selected, accepted, trials


def pair_limits(inputs, n, data):
    import d1_profiles as profiles

    return [
        [kind, "direct" if kind in inputs.direct[n] else "segment",
         *profiles.margins_for(inputs, data, (kind,))]
        for kind in profiles.types_for(inputs, n)
    ]


def draw_variants(rt, work, inputs, family, blob, targets, controls, selected, *, strict_control=False):
    import d1_paint as paint
    import d1_position as position
    from d1_bearing import located_ink

    paths, unit = paint.isolated(rt, work, family, blob)
    with paint.painter(rt, paths) as draw:
        rows = {}
        for n in [*targets, *controls]:
            title = inputs.titles[n]
            variants = {"plain": title}
            if n in selected or n in controls:
                variants.update(one=" " + title, two="  " + title)
            if n in selected:
                variants.update(trailing=title+" ", leading="A"+title)
            rows[n] = {key: [] for key in variants}
            for scale in SCALES:
                layout = inputs.layouts[scale]
                anchor = (layout["title_anchor_after_shadow"][0], position.anchor_for(ANCHOR, scale))
                for key, value in variants.items():
                    try:
                        rec, canvas = draw(unit["unit_font"], value, scale, anchor)
                    except RuntimeError as error:
                        # The no-alias failure can be much wider than the measurement guard.
                        if not (strict_control and n in selected and key == "plain"
                                and str(error) == "Guarded canvas clipped ink"):
                            raise
                        rows[n][key].append(None)
                        continue
                    paint.require(not rec["missing"] and rec["px"] == layout["title_font_size_px"],
                                  f"Boundary control missing glyph or wrong size: {n}/{key}/{scale}")
                    rec.pop("font")
                    rec["located_ink"] = located_ink(canvas, rec["ink"]["bounds"])
                    rows[n][key].append(rec)
    return rows


def inspect_boundary(mixed, strict, baseline, selected, targets, controls):
    from d1_paint import require

    counts, ambiguity = Counter(), {}
    for n in controls:
        require(mixed[n] == strict[n] == baseline[n], f"Non-target changed: {n}")
        counts["unrelated_strings"] += len(mixed[n])
    for n in targets:
        if n not in selected:
            require(mixed[n] == strict[n] == baseline[n], f"Unselected target changed: {n}")
            counts["unselected_strings"] += 1
            continue
        for key in ("two", "leading", "trailing"):
            require(mixed[n][key] == strict[n][key] == baseline[n][key],
                    f"Extra-neighbor control changed: {n}/{key}")
            counts["target_extra_neighbor_strings"] += 1
        rows = []
        for scale_idx, records in enumerate(zip(mixed[n]["plain"], mixed[n]["one"], strict[n]["plain"],
                                                strict[n]["one"], baseline[n]["plain"], strict=True)):
            plain, literal, strict_plain, strict_literal, base = records
            require((strict_plain is None or plain["rect"] == strict_plain["rect"]) and measurement_matches(plain),
                    f"Measurements mismatch: {n}/{SCALES[scale_idx]}")
            require(plain["prefixed_space"] == base["prefixed_space"] and not literal["prefixed_space"],
                    f"Unexpected shaping string: {n}/{SCALES[scale_idx]}")
            require(strict_literal == baseline[n]["one"][scale_idx], f"Strict rule accepted a prefix: {n}")
            counts["plain_scales_checked"] += 1
            counts["same_sdl_input"] += plain["prefixed_space"]
            if plain["prefixed_space"]:
                require(plain["raw_size"] == literal["raw_size"], f"Same SDL input did not match: {n}")
                if strict_plain is not None:
                    require(strict_plain["raw_size"] == base["raw_size"], f"Strict draw did not revert: {n}")
            counts["strict_outside_guard"] += strict_plain is None
            shifted = [literal["ink"]["bounds"][axis] - plain["ink"]["bounds"][axis] for axis in range(4)]
            literal_changes = literal["ink"] != strict_literal["ink"]
            counts["literal_one_space_changes"] += literal_changes
            rows.append(dict(auto_prefix=plain["prefixed_space"], measured=plain["rect"]["w"],
                             control_painted=base["painted_rect"][2],
                             strict_painted=strict_plain["painted_rect"][2] if strict_plain else None,
                             painted=plain["painted_rect"][2],
                             literal_changes=literal_changes, literal_bounds_delta=shifted,
                             plain_literal_same_shape=plain["located_ink"] == literal["located_ink"]))
        ambiguity[n] = rows
    return dict(counts), ambiguity


def outputs(sources):
    """Repaint only the known 24 failed headings and sharp boundary controls."""
    import d1_paint as paint
    import d1_profiles as profiles

    widths, negatives = archive_inputs()
    targets = sorted(widths)
    negative_ids = set.union(*negatives.values())
    with paint.runtime() as rt, paint.scratch_space() as work:
        direct, conditional, resources = profiles.read_roster()
        relevant = set.union(*(direct[n] | conditional.get(n, set()) for n in targets))
        scoped = {kind: resources[kind] for kind in relevant}
        # The existing loader builds only these type obstacles but still asserts the complete title corpus.
        with patch.object(profiles, "read_roster", return_value=(direct, conditional, scoped)):
            inputs = profiles.load_all(rt, work, sources, build_fonts=False)
        base = base_font(sources["smiley"], inputs.titles.values())
        controls = sorted(negative_ids - set(targets)) + sorted(set(inputs.titles) - negative_ids)[:2]
        original = replay_titles(rt, work, inputs, "D1PrefixBase", base, targets)
        for n, data in original.items():
            paint.require(
                tuple(rec["painted_rect"][2] for rec, _ in data) == widths[n]
                and tuple(rec["prefixed_space"] for rec, _ in data) == tuple(n in negatives[px] for px in (22, 33))
                and not profiles.fits(profiles.margins_for(inputs, data, profiles.types_for(inputs, n))),
                f"Original archive mismatch: {n}")

        simple, _, simple_trials = choose(rt, work, inputs, base, targets, False)
        selected, accepted, trials = choose(rt, work, inputs, base, targets, True)
        rules = {inputs.titles[n]: tier for n, tier in selected.items()}
        mixed = build_with_prefixes(base, rules, rules)
        strict = build_with_prefixes(base, rules, {})
        final = replay_titles(rt, work, inputs, "D1PrefixConfirm", mixed, targets)
        pairs, counts = {}, Counter()
        for n, data in final.items():
            expected = accepted[n] if n in selected else original[n]
            paint.require(profiles.signature(expected) == profiles.signature(data), f"Mixed redraw mismatch: {n}")
            before, after = pair_limits(inputs, n, original[n]), pair_limits(inputs, n, data)
            limits = profiles.worst([row[2:] for row in after])
            paint.require(profiles.fits(limits) == (n in selected)
                          and limits == profiles.margins_for(inputs, data, profiles.types_for(inputs, n)),
                          f"Pair acceptance mismatch: {n}")
            marked = [row[2:] for row in after]
            unmarked = [profiles.margins_for(inputs, data, (row[0],), False) for row in after]
            for prior, result, without_marker in zip(before, after, unmarked, strict=True):
                group = result[1]
                counts[group+"_pairs"] += 1
                counts[group+"_pass_before"] += profiles.fits(prior[2:])
                counts[group+"_pass_after"] += profiles.fits(result[2:])
                counts[group+"_pass_without_marker"] += profiles.fits(without_marker)
            pairs[n] = dict(baseline=before, selected=after, without_marker=unmarked,
                            worst=profiles.worst(marked))

        # Each isolated family is opened only once per work tree.
        controls_original = draw_variants(rt, work, inputs, "D1PrefixCheckBase", base, targets, controls, selected)
        controls_strict = draw_variants(rt, work, inputs, "D1PrefixCheckStrict", strict, targets, controls, selected,
                                        strict_control=True)
        controls_mixed = draw_variants(rt, work, inputs, "D1PrefixCheckMixed", mixed, targets, controls, selected)
        boundary, ambiguity = inspect_boundary(controls_mixed, controls_strict, controls_original,
                                              selected, targets, controls)
        _, restored = paint.isolated(rt, work)
        paint.require(restored == inputs.unit, "The trial mounted a persistent override")
        profiles.check_assets(rt, inputs)
        assets_sha = rt.iso.digest(inputs.catalog)

    references = ("d1-bearing.json", "d1-profiles-failed.csv", "d1-profiles-selected.csv", "d1-roster.json")
    reference_hashes = {name: hashlib.sha256((HERE / name).read_bytes()).hexdigest() for name in references}
    report = dict(build=25892462, live=False, y=ANCHOR, px=[22, 33], scales=SCALES, gaps=MARGIN,
                  master_chars=662, master_sha256=hashlib.sha256(base).hexdigest(),
                  references_sha256=reference_hashes,
                  subset_assets_sha256=assets_sha, types=len(relevant), targets=targets,
                  compared_non_targets=controls, selected=dict(sorted(selected.items())),
                  tier_counts=dict(sorted(Counter(selected.values()).items())),
                  pair_counts=dict(sorted(counts.items())), boundary=boundary, literal=ambiguity,
                  pairs=pairs, trials=trials, alternate_space_selected=dict(sorted(simple.items())),
                  alternate_space_trials=simple_trials)
    return {EVIDENCE.name: (json.dumps(report, indent=2)+"\n").encode()}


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

    for name, data in outputs(load_sources(args.archives)).items():
        path = HERE / name
        require(path.resolve() == path and path.parent == HERE and not path.is_symlink(), "Unsafe output")
        if args.record:
            path.write_bytes(data)
        else:
            require(data == path.read_bytes(), f"Archived result differs: {name}")
        print(name, hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
