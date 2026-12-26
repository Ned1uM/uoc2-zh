"""Replay complete stock rows and generated descriptions against the mounted Alpha 3 and 4 faces."""
from collections import Counter, defaultdict
import csv
from io import StringIO
from pathlib import Path
import sys

D2 = str(Path(__file__).resolve().parents[1])
if D2 not in sys.path:
    sys.path.insert(0, D2)

from a3 import a3_extremes, a3_gaps
from d2_metrics import FIELDS, SCALES, budget as original_budget, pixels
from d2_report import LABELS


NORDLAND = "Destroy " + a3_extremes.NORDLAND
MINIMUM = {100: 3, 150: 7, 200: 4}
SIDES = {"primary": ("turn", "Bold", 12), "score": ("time", "Regular", 15)}
LEVELS = {"easy": "简单", "normal": "普通", "classic": "经典"}


def budget(panel, scale):
    # A3 already applied this change on the objective sheet. A4 adds it to score.
    return original_budget(panel, scale) + 2 * (pixels(12, scale) - pixels(8, scale))


def verify_gaps(raster, rows):
    """Use the original Scratch bearing correction with a private copy of the placement code."""
    engine = a3_gaps._adapter()
    engine.budget = budget
    result = engine.verify(raster, rows)
    for pair, floor in a3_gaps.LIMITS_150.items():
        stats = result["150"][pair]
        stats["required"] = max(stats["required"], floor)
        if stats["minimum"] < stats["required"]:
            raise ValueError(f"Insufficient ink gap {pair} at 150%: {stats}")
    return result


def _run(raster, style, source, px, text, strike=False):
    """Return three advances in source, A3, A4 order. Compare every mask byte, including strike."""
    old = "old_" + style
    before = raster.bitmap(old, px, text, strike)
    after = raster.bitmap(style, px, text, strike)
    changed = before != after
    if changed and (style, text) != ("score", NORDLAND):
        raise ValueError(f"Unexpected pixel change on {style} at {px}px, strike={strike}: {text!r}")
    widths = tuple(raster.width(face, px, text, strike) for face in (source, old, style))
    if widths[1:] != (len(before[0]), len(after[0])):
        raise ValueError(f"Inconsistent rendered width on {style}: {text!r}")
    return widths, changed


def _nordland(raster, scale, rows, prior, old_gap, new_gap):
    """Unstruck body metrics and minimum complete-row gaps, including the struck title at full score."""
    px = pixels(FIELDS["score"].base, scale)
    sample = next(s for s in prior["extremes"]["samples"] if (s["panel"], s["name"]) == ("score", NORDLAND))
    states = Counter((r["scene"], r["phase"], r["state"], r["strike"]) for r in rows)
    if states != {(s["scene"], s["phase"], s["state"], s["strike"]): s["rows"] for s in sample["states"]}:
        raise ValueError("Changed Nordland score states")
    result = dict(name=NORDLAND, rows=len(rows), px=px)
    for key, style in (("source", "Bold"), ("a3", "old_score"), ("a4", "score")):
        _, metrics = a3_extremes._body(raster, style, px, NORDLAND)
        if scale == 150 and key != "a4" and any(sample[key][k] != v for k, v in metrics.items()):
            raise ValueError(f"Changed Nordland reference pixels: {key}")
        result[key] = metrics
        metrics.update(width_ratio=round(metrics["width"] / result["source"]["width"], 5),
                       opaque_equivalent_px=round(metrics["alpha_sum"] / 255, 2))
    a3, a4 = result["a3"], result["a4"]
    ref = prior["nordland"]["score"][str(scale)]
    value = max(raster.width("time", px, r["value"]) for r in rows)
    if (a3["width"] != ref["a3"]["width_px"] or value != ref["score_value_px"]
            or old_gap != ref["remaining_px"]):
        raise ValueError(f"Changed Nordland score reference at {scale}%")
    if new_gap < MINIMUM[scale]:
        raise ValueError(f"Insufficient Nordland margin at {scale}%: {new_gap}px")
    result.update(width_change_px=a4["width"] - a3["width"],
                  ink_height_change_px=a4["ink_height"] - a3["ink_height"],
                  opaque_change_px=round((a4["alpha_sum"] - a3["alpha_sum"]) / 255, 2),
                  widest_value_px=value, minimum_gap_a3=old_gap, minimum_gap_after=new_gap)
    return result


def _measure(raster, rows, panel, scale, prior, group, selected, writer):
    """Deduplicate draws only. Sum three independently painted runs for each observed state."""
    expected = prior["widths"][panel][group][str(scale)]
    if not rows or len(rows) != expected["rows"]:
        raise ValueError(f"Changed A3 row count on {panel}.{group} at {scale}%")
    field = FIELDS[panel]
    px = pixels(field.base, scale)
    original = original_budget(panel, scale)
    area = budget(panel, scale)
    old = original if panel == "score" else area
    bodies, sides = {}, {"": (0, 0, 0)}
    changed = set()
    suffixes, values = set(), set()
    totals = []
    examples = defaultdict(list)
    for r in rows:
        name, strike = key = r["name"], r["strike"]
        if key not in bodies:
            bodies[key], differs = _run(raster, panel, field.weight, px, name, strike)
            if differs:
                changed.add(key)
        suffix, value = r["suffix"], r["value"]
        if (r.get("strike_suffix") or r.get("strike_value") or bool(value) != (panel == "score")
                or (suffix and panel not in SIDES)):
            raise ValueError(f"Unexpected adjacent field on {panel}: {r!r}")
        for text, seen in ((suffix, suffixes), (value, values)):
            if text:
                seen.add(text)
                if text not in sides:
                    style, source, base = SIDES[panel]
                    sides[text], _ = _run(raster, style, source, pixels(base, scale), text)
        widths = tuple(map(sum, zip(bodies[key], sides[suffix], sides[value], strict=True)))
        totals.append(widths)
        if widths[2] > area:
            raise ValueError(f"Overflow on {panel} at {scale}%: {r!r}")
        if group == "scales" and (name in selected or (panel, name) in a3_extremes.LOCKED):
            examples[name].append((r, widths))

    source, before, after = zip(*totals, strict=True)
    replay = dict(rows=len(rows), original_budget=original, budget=old,
                  minimum_gap_before=original-max(source), overflow_before=sum(w > original for w in source),
                  minimum_gap_after=old-max(before), overflow_after=sum(w > old for w in before))
    if any(v != expected[k] for k, v in replay.items()):
        raise ValueError(f"Incorrect reconstructed A3 measurements on {panel}.{group} at {scale}%: {replay}")
    result = dict(replay, budget_a3=old, minimum_gap_a3=replay["minimum_gap_after"],
                  overflow_a3=replay["overflow_after"], budget=area, minimum_gap_after=area-max(after),
                  overflow_after=0, body_variants=len(bodies), changed_body_variants=len(changed),
                  identical_body_variants=len(bodies)-len(changed), identical_suffix_variants=len(suffixes),
                  identical_value_variants=len(values),
                  changed_rows=sum((r["name"], r["strike"]) in changed for r in rows))
    if panel == "score":
        if changed != {(NORDLAND, False), (NORDLAND, True)}:
            raise ValueError(f"Expected both Nordland score masks to change at {scale}%")
        focus = examples[NORDLAND]
        result["nordland"] = _nordland(raster, scale, [r for r, _ in focus], prior,
                                       old-max(w[1] for _, w in focus), area-max(w[2] for _, w in focus))

    # Keep the A3 ten-title state set, plus the tightest stock row per other selected name.
    for name, entries in sorted(examples.items()):
        if (panel, name) not in a3_extremes.LOCKED:
            entries = [max(entries, key=lambda item: item[1][2])]
        for r, widths in entries:
            strike, suffix, value = r["strike"], r["suffix"], r["value"]
            heights = [raster.stats(style, px, name, strike)[1] for style in ("old_" + panel, panel)]
            writer.writerow((LABELS[panel], f"{scale}%", r["scene"], LEVELS[r["difficulty"]], r["turn"],
                             r["state"], name, "是" if strike else "否", suffix, value, *bodies[name, strike],
                             *heights, *sides[suffix], *sides[value], old, area, widths[1], widths[2],
                             old-widths[1], area-widths[2], "是" if (name, strike) in changed else "否"))
    return result


def analyze(raster, rows, extra, selected, prior):
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("字段", "缩放", "场景", "难度", "回合", "状态", "正文", "正文划线", "后缀", "分值",
                     "原正文宽", "A3正文宽", "A4正文宽", "A3墨高", "A4墨高",
                     "原后缀宽", "A3后缀宽", "A4后缀宽", "原分值宽", "A3分值宽", "A4分值宽",
                     "A3可用", "A4可用", "A3总宽", "A4总宽", "A3余量", "A4余量", "正文像素变化"))
    extra = list(extra)
    stocks = defaultdict(list)
    for row in rows:
        stocks[row["panel"]].append(row)
    if stocks.keys() != FIELDS.keys() or any(r["panel"] != "description" for r in extra):
        raise ValueError("Unexpected stock or supplement field")
    widths = {}
    for panel, subset in stocks.items():
        names = {r["name"] for r in subset}
        detail = widths[panel] = dict(selected_names=len(selected[panel]),
                                      stock_rules=len(names & selected[panel].keys()))
        if any(v != prior["widths"][panel][k] for k, v in detail.items()):
            raise ValueError(f"Changed A3 body selection on {panel}")
        groups = {"scales": subset}
        if panel == "description":
            groups["supplement"] = extra
        for group, samples in groups.items():
            detail[group] = {str(scale): _measure(raster, samples, panel, scale, prior, group,
                                                   selected[panel], writer) for scale in SCALES}
    return widths, stream.getvalue().encode("utf-8-sig")
