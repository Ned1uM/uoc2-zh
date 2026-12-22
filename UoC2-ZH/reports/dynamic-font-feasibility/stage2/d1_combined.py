"""Joint D1 offline regression. Never generate a package in an installed tree."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_profiles as p
import d1_replay as replay
from d1_paint import require


def choices():
    import d1_prefix as prefix
    import d1_refine as refine
    _, old, failed = replay.baseline()
    aliases = prefix.load_selection()
    tighter, plans = refine.load_refinements()
    # Only these two already marginal titles crossed the limit in the 670-point mix.
    repairs = {11640: "extra", 15343: "extra20"}
    require(set(aliases) <= failed - old.keys() and set(tighter) <= failed & old.keys(),
            "Unexpected prefix or refinement target")
    require(set(repairs) <= old.keys() - failed, "Unexpected recalibration")
    return old, aliases, tighter, repairs, plans


def build(base, titles, mapping, aliases, plans, *, initials=None):
    import d1_prefix as prefix
    import d1_refine as refine
    strings = {titles[n]: tier for n, tier in mapping.items()}
    padded = {titles[n]: tier for n, tier in aliases.items()}
    require(len(strings) == len(mapping), "Duplicate title keys")
    require(all(strings[text] in refine.BASE for text in plans), "Unknown refinement")

    def with_aliases(clean, ordinary):
        if initials:
            import d1_initial as initial
            keep = {titles[n]: tier for n, tier in initials.items()}
            return initial.build_base(clean, ordinary, padded, keep)
        return prefix.build_with_prefixes(clean, ordinary, padded)

    return refine.build_refined(base, strings, plans, build_base=with_aliases)


def allowed_shifts(obstacles, name, border, margin):
    """Optimistic translation test only. Allow an independent pixel shift at each size."""
    _, top, below = p.distances(obstacles, name, 0, border)
    require(below != 999, "No shared columns for the subtitle bound")
    return [dy for dy in range(margin-top, below-margin+1)
            if p.distances(obstacles, name, dy, border)[0] >= margin]


def analyze_remaining(rt, paths, render, unit, inputs, n, data, failed_types):
    """Separate insufficient reserve, visible intersections and possible Y changes."""
    columns, shifts = [], []
    asset = rt.p.yaml.safe_load((rt.p.BASE / "config/constants.yml").read_bytes())["asset"]["scale"]
    for (record, shape), scale, margin in zip(data, p.gap.SCALES, p.pos.MARGIN, strict=True):
        layout = inputs.layouts[scale]
        obstacle = inputs.get(p.types_for(inputs, n), scale, True)
        shifts.append(allowed_shifts(obstacle, shape, layout["border"], margin))
        anchor = layout["title_anchor_after_shadow"][0], p.pos.anchor_for(unit["unit_h"], scale)
        args = inputs.titles[n], scale, anchor
        title, canvas = render(unit["unit_font"], *args)
        require(title == record, f"Unstable placement at {n}")
        visible = p.gap.mask(canvas, 1)
        _, plain = render(p.paint.without_shadow(unit["unit_font"]), *args)
        strong = p.gap.mask(plain, 128)
        hits = []
        for kind in failed_types:
            art = p.gap.portrait_masks(rt, kind, layout, asset, paths)
            right = p.gap.right_gap(art[1], visible)
            expected = p.distances(inputs.portraits[kind, scale], shape, 0, layout["border"])[0]
            require((999 if right is None else right) == expected, "Mask and profile disagree")
            hits.append((p.gap.overlap(art[1], visible), p.gap.overlap(art[128], strong)))
        columns.append([max(axis) for axis in zip(*hits)])
    return dict(max_hits=columns, translations=shifts)


def reference(rt, work, inputs, base, edits, aliases, plans, *, initials=None):
    """Render the edited set on its own before embedding it in the complete rule set."""
    import d1_prefix as prefix
    blob = build(base, inputs.titles, edits, aliases, plans, initials=initials)
    prefixed = set(aliases) | set(initials or {})
    data = prefix.replay_titles(rt, work, inputs, "D1Changes", blob, sorted(edits))
    for n, pair in data.items():
        require(all(prefix.measurement_matches(rec) and rec["prefixed_space"] == (n in prefixed)
                    for rec, _ in pair), f"Measurement / drawing mismatch at {n}")
        require(p.fits(p.margins_for(inputs, pair, p.types_for(inputs, n))), f"Edit did not pass at {n}")
    return {n: p.signature(pair) for n, pair in data.items()}


def assess(rt, paths, unit, inputs, expected, previous):
    import d1_prefix as prefix
    reconstructed, current = hashlib.sha256(), hashlib.sha256()
    failures, changes, counts = {}, {}, Counter()
    with p.paint.painter(rt, paths) as render:
        require(replay.fallback_metrics(render, unit, inputs) == previous["fallback"],
                "Latin fallback changed")
        for n in sorted(inputs.titles):
            data = p.measure(render, inputs, n, unit["unit_font"], unit["unit_h"])
            sig = p.signature(data)
            current.update(replay.raster_line(n, sig))
            if n in expected:
                require(sig == expected[n] and all(prefix.measurement_matches(r) for r, _ in data),
                        f"Edited raster mismatch at {n}")
                before = previous["extended"][str(n)]
                require(replay.raster_line(n, before) != replay.raster_line(n, sig), f"Ineffective edit at {n}")
            else:
                before = sig
            reconstructed.update(replay.raster_line(n, before))
            problems, sets = {}, []
            for kind in p.types_for(inputs, n):
                group = "direct" if kind in inputs.direct[n] else "segment"
                gaps = p.margins_for(inputs, data, (kind,))
                sets.append(gaps)
                counts[group + "_pairs"] += 1
                counts[group + "_pass"] += p.fits(gaps)
                if not p.fits(gaps):
                    problems[kind] = gaps
            limits = p.worst(sets)
            require(limits == p.margins_for(inputs, data, p.types_for(inputs, n)), "Pair vs union mismatch")
            for (rec, _), scale, minimum in zip(data, p.gap.SCALES, p.pos.MARGIN, strict=True):
                require(rec["ink"]["bounds"][0] >= inputs.layouts[scale]["border"] + minimum,
                        f"Window left edge infringed at {n}")
            counts["titles_pass"] += not problems
            counts["titles_clear"] += min(map(min, limits)) >= 0
            if n in expected:
                require(not problems, f"Combined edit failed at {n}")
                changes[n] = dict(widths=[width for width, _ in sig], clearance=limits)
            if problems:
                detail = analyze_remaining(rt, paths, render, unit, inputs, n, data, problems)
                failures[n] = dict(types=problems, **detail)
    require(reconstructed.hexdigest() == previous["expanded_raster_sha256"],
            "An unselected title changed in the combined mix")
    old = {(int(r["n"]), r["type"]) for r in csv.DictReader(
        (HERE / "d1-profiles-failed.csv").read_text("utf8").splitlines())}
    missed = {(n, kind) for n, record in failures.items() for kind in record["types"]}
    require(missed <= old, f"New failed title / type pairs: {missed - old}")
    return dict(counts=dict(counts), recovered_pairs=len(old - missed), changes=changes,
                failures=failures, raster_sha256=current.hexdigest(),
                restored_raster_sha256=reconstructed.hexdigest())


def outputs(sources):
    """Rebuild the joint rules, verify unchanged raster and check every known type."""
    previous = json.loads((HERE / "d1-replay.json").read_bytes())
    old, aliases, tighter, repairs, plans = choices()
    require(set(map(int, previous["new_failures"])) == set(repairs), "Check supplemental glyph coverage")
    edits = aliases | tighter | repairs
    with p.paint.runtime() as rt, p.paint.scratch_space() as work:
        inputs = p.load_all(rt, work, sources, build_fonts=False)
        base = replay.expanded_base(sources, inputs.titles)
        require(replay.sha(base) == previous["expanded_base_sha256"], "Changed base")
        expected = reference(rt, work, inputs, base, edits, aliases, plans)
        print("Verified edited titles", len(edits), flush=True)
        blob = build(base, inputs.titles, old | edits, aliases, plans)
        paths, unit = replay.activate(rt, work, inputs, "D1Joined", blob)
        report = assess(rt, paths, unit, inputs, expected, previous)
        _, original = p.paint.isolated(rt, work)
        require(original == inputs.unit, "Trial withdrawal failed")
        p.check_assets(rt, inputs)
        require(rt.iso.digest(inputs.catalog) == replay.baseline()[0]["assets_sha256"], "Changed assets")
    print(report["counts"], flush=True)
    report.update(build=25892462, live=False, restored=True, anchor=p.ANCHOR,
                  scales=p.gap.SCALES, margins=p.pos.MARGIN, glyph_inventory=previous["codepoints"],
                  font_sha256=replay.sha(blob), prefix=aliases, refined=tighter, recalibrated=repairs,
                  inputs={name: replay.sha((HERE / name).read_bytes()) for name in
                          ("d1-prefix.json", "d1-refine.json", "d1-replay.json")})
    return {"d1-combined.json": (json.dumps(report, indent=2)+"\n").encode()}


if __name__ == "__main__":
    p.paint.run_cli(outputs)
