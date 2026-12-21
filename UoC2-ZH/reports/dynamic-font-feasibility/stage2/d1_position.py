"""Unit-title-only anchor and optical tiers. No installed resources are written."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_clearance as gap
import d1_paint as paint
from d1_paint import require

LEVELS = (*gap.TIERS, "extra20", "extra18", "extra16")
ANCHORS = range(28, 17, -1)
MARGIN = (2, 3)


def anchor_for(y, scale):
    return y * scale // 100


def y_shift(old_anchor, new_anchor, height_a, ascent):
    def position(y):
        return round(y+height_a/2-ascent)
    return position(new_anchor)-position(old_anchor)


def acceptable(pair):
    if len(pair) != 2 or any(len(metrics) != 3 for metrics in pair):
        raise ValueError("Expected three distances at both scales")
    return all(min(distances) >= margin for distances, margin in zip(pair, MARGIN, strict=True))


def clearance(art, title, sub, delta_y, top):
    placed = {y+delta_y: line for y, line in title.items()}
    right, below = gap.right_gap(art, placed), gap.bottom_gap(placed, sub)
    require(right is not None and below is not None, "Expected overlapping scan bands")
    return right, min(placed)-top, below


def measurements(rt, work, inputs, expanded, family, records, art, geometry):
    """Evaluate one uniform rule set per tier. Repaint after rounding at each candidate y."""
    import d1_optical as opt
    measurements = {}
    for index, tier in enumerate(LEVELS):
        mapping = {text: tier for text in inputs.samples.values()}
        blob = opt.build_from_expanded(expanded, mapping)
        paths, unit = paint.isolated(rt, work, f"D1Place{family}{index}", blob)
        with paint.painter(rt, paths) as render:
            for scale in gap.SCALES:
                layout = geometry[scale, 0]
                x, y = layout["title_anchor_after_shadow"]
                for n, record in records.items():
                    text = inputs.samples[n]
                    image = gap.painted(render, unit, layout, text, record)
                    title = render(unit["unit_font"], text, scale, (x, y))[0]
                    ascent = title["baseline"] - title["painted_rect"][1]
                    require(not image["prefixed"], "Additional leading space needs separate audit")
                    for offset in ANCHORS:
                        current = anchor_for(offset, scale)
                        dy = y_shift(y, current, title["height_a"], ascent)
                        metrics, placed = render(unit["unit_font"], text, scale, (x, current))
                        require(gap.mask(placed, 1) == {j+dy: row for j, row in image["heading"].items()},
                                "Predicted and native placement differ")
                        require(metrics["px"] == layout["title_font_size_px"], "Effective size changed")
                        obstacle = art[record["kind"], scale]
                        triple = clearance(obstacle, image["heading"], image["sub"], dy, layout["border"])
                        measurements[tier, n, offset, scale] = triple
    return measurements


def select(table, offset, n, margin=MARGIN):
    for tier in LEVELS:
        pair = [table[tier, n, offset, scale] for scale in gap.SCALES]
        if (acceptable(pair) if margin == MARGIN else
                all(min(values) >= bound for values, bound in zip(pair, margin, strict=True))):
            return tier
    return None


def score(tiers):
    # Disallow the smallest diagnostic tier. Among equally covered candidates
    # keep the larger designs, then prefer less change from the original y.
    sizes = Counter(tiers.values())
    return (len(tiers) - sizes[None] - sizes["extra16"],
            *(sizes[tier] for tier in LEVELS[:-1]))


def trial(rt, work, inputs, family, control, records, art, geometry):
    import d1_optical as opt
    expanded = opt.add_optical_glyphs(control)
    table = measurements(rt, work, inputs, expanded, family, records, art, geometry)
    assignments = {y: {n: select(table, y, n) for n in records} for y in ANCHORS}
    ranked = max(ANCHORS, key=lambda y: (score(assignments[y]), y))
    selected = assignments[ranked]
    mapping = {inputs.samples[n]: tier if tier not in (None, "extra16") else "extra18"
               for n, tier in selected.items()}
    combined = opt.build_from_expanded(expanded, mapping)
    alias = "D1Combined" + family
    paths, ref = paint.isolated(rt, work, alias, combined)
    files, _ = rt.iso.load_style(paths, "unit.yml")
    patch = files[-1]
    require(patch.resolve() == work / "mods" / alias / rt.iso.PATCH, "Unexpected patch destination")
    patch.write_text(f"unit_font:\n  font_family: {alias}\nunit_h: {ranked}\n", encoding="utf8")
    _, unit = rt.iso.load_style(paths, "unit.yml")
    require(unit == {**ref, "unit_h": ranked}, "Unexpected changes to controls")
    native_scale = rt.p.native("tools/draw.pyc", "scale_int", {})
    details = []
    for scale in gap.SCALES:
        layout = geometry[scale, 0]
        pos = [layout["title_anchor_after_shadow"][0], native_scale(unit["unit_h"], scale/100)]
        with paint.painter(rt, paths) as render:
            for n, record in records.items():
                text = inputs.samples[n]
                result = gap.painted(render, unit, {**layout, "title_anchor_after_shadow": pos}, text, record)
                obstacle = art[record["kind"], scale]
                distances = clearance(obstacle, result["heading"], result["sub"], 0, layout["border"])
                require(distances == table[mapping[text], n, ranked, scale], "Layout selection differs")
                details.append(dict(n=n, scale=scale, trial=mapping[text], width=result["drawn_width"],
                                    distances=distances, portrait_hits=gap.overlap(obstacle, result["heading"]),
                                    subtitle_hits=gap.overlap(result["sub"], result["heading"])))
    by_position = []
    for y in ANCHORS:
        by_position.append(dict(y=y, selected=assignments[y], pass_excluding_16=score(assignments[y])[0],
                                pass_without_buffer=sum(select(table, y, n, (0, 0)) not in (None, "extra16")
                                                        for n in records)))
    return dict(anchor=ranked, design=by_position, selected=selected, measured=details,
                trial_font_sha256=rt.native.sha(combined),
                per_title_gaps={n: {tier: [table[tier, n, ranked, scale] for scale in gap.SCALES]
                                    for tier in LEVELS} for n in records})


def outputs(sources):
    """Single-unit-style experiment with actual body, shadow and portrait masks."""
    inputs = paint.install_context(sources)
    geometry = gap.dimensions()
    with paint.runtime() as rt, paint.scratch_space() as work:
        catalog = {}
        records, asset_scale = gap.read_assets(rt, inputs, catalog)
        paths, baseline = paint.isolated(rt, work)
        art = {(kind, scale): gap.portrait_masks(rt, kind, geometry[scale, 0], asset_scale, paths)[1]
               for kind in sorted({s["kind"] for s in records.values()}) for scale in gap.SCALES}
        summaries = {family: trial(rt, work, inputs, family, faces["control"], records, art, geometry)
                     for family, faces in inputs.faces.items()}
        _, restored = paint.isolated(rt, work)
        require(baseline == restored, "Original style not restored after removing the trials")
        require(all(rt.p.sha(rt.p.GAME / f) == sig for f, sig in catalog.items()), "Asset has changed")
        report = dict(build=25892462, live=False, controls_restored=True, fixed_window=True,
                      default_unit_h=baseline["unit_h"], tiers=LEVELS, margin=MARGIN,
                      inputs_sha256=rt.p.sha(HERE / "d1-clearance.json"), families=summaries)
    return {"d1-position.json": (json.dumps(report, ensure_ascii=False, indent=2)+"\n").encode()}


if __name__ == "__main__":
    paint.run_cli(outputs)
