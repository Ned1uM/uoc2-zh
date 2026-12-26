"""Reproducible row-level budgets. Keep stock and generated samples separate."""
from collections import defaultdict
import csv
from io import StringIO

from d2_metrics import FIELDS, SCALES, budget, gap, pixels, reserve

LABELS = {"primary": "主要目标", "bonus": "额外目标", "description": "额外说明", "score": "计分"}
FOCUS = "克拉斯诺格瓦尔杰伊斯克"


def summarize(raster, rows, scale, panel):
    room = budget(panel, scale)
    before = [gap(raster, r, scale, False) for r in rows]
    after = [gap(raster, r, scale, True) for r in rows]
    if min(after) < 0 or (scale == 150 and min(after) < reserve(panel, scale)):
        index = after.index(min(after))
        raise ValueError(f"Spacing missed on {panel} {scale}%: {rows[index]} ({after[index]} px)")
    if any(b > a for b, a in zip(before, after)):
        raise ValueError(f"Widened a field on {panel} at {scale}%")
    worst = rows[before.index(min(before))]
    return dict(rows=len(rows), budget=room, overflow_before=sum(v < 0 for v in before),
                overflow_after=sum(v < 0 for v in after), minimum_gap_before=min(before),
                minimum_gap_after=min(after), widest_before=worst["name"],
                overflow_distinct_names_before=len({r["name"] for r, g in zip(rows, before) if g < 0}))


def analyze(raster, rows, extra, selected):
    report = {}
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("字段", "场景", "难度", "回合", "状态", "正文", "期限或当回合分值", "分值栏", "可用宽度",
                     "原总宽", "原型总宽", "原余量", "原型余量", "原正文墨高", "原型正文墨高"))
    for panel, field in FIELDS.items():
        subset = [r for r in rows if r["panel"] == panel]
        by_name = defaultdict(list)
        for r in subset:
            by_name[r["name"]].append(r)
        changed = [r for r in subset if r["name"] in selected[panel]]
        detail = report[panel] = dict(distinct_names=len(by_name), changed_rows=len(changed),
                                     already_fit_rows=sum(gap(raster, r, 150, False) >= 0 for r in changed),
                                     selected_names=len(selected[panel]),
                                     stock_rules=len(set(by_name) & set(selected[panel])),
                                     scales={str(s): summarize(raster, subset, s, panel) for s in SCALES})
        if panel == "description":
            detail["supplement"] = {str(s): summarize(raster, extra, s, panel) for s in SCALES}
        # One tightest stock row per distinct changed string. Include all three
        # deadlines in the two reference scenes and their completed versions.
        def measurements(r):
            return tuple(gap(raster, r, 150, mode) for mode in (False, True))

        examples = []
        for name, group in sorted(by_name.items()):
            if name == FOCUS:
                examples.extend(r for r in group if r["phase"] in {"opening", "captured", "deadline"})
            elif name in selected[panel]:
                examples.append(min(group, key=measurements))
        if panel == "description":
            examples.extend(r for r in subset if r["scenario"] == "lyuban_offensive"
                            and r["phase"] == "opening" and r["key"] == "id_objective_name_brief_Krasnogvardeysk")
        area, px = budget(panel, 150), pixels(field.base, 150)
        def narrowest(group):
            def ratio(name):
                return raster.width(panel, px, name) / raster.width(field.weight, px, name)
            name = min(sorted({r["name"] for r in group}), key=ratio)
            return dict(name=name, ratio=round(ratio(name), 3),
                        ink_height=raster.stats(panel, px, name)[1])

        detail["stock_narrowest_150"] = narrowest(subset)
        if panel == "description":
            detail["supplement_narrowest_150"] = narrowest(extra)
        for r in examples:
            before, after = measurements(r)
            name = r["name"]
            heights = [raster.stats(f, px, name, r["strike"])[1] for f in (field.weight, panel)]
            phase = {"easy": "简单", "normal": "普通", "classic": "经典"}[r["difficulty"]]
            writer.writerow((LABELS[panel], r["scene"], phase, r["turn"], r["state"], name,
                             r["suffix"], r["value"], area,
                             area-before, area-after, before, after, *heights))
    return report, stream.getvalue().encode("utf-8-sig")
