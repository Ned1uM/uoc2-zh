"""Measure whole rows against the original, A1 and A2, and keep the deltas distinct."""
from io import StringIO
from collections import Counter
import csv

from a2_type import FIELDS, SLOT, gap, other
from d2_metrics import budget, pixels, reserve, SCALES, side_text
from d2_report import LABELS, FOCUS

EDITIONS = ("original", "a1", "a2")


def analyze(raster, rows, extra, selected, prior):
    report = {}
    stream = StringIO()
    out = csv.writer(stream, lineterminator="\n")
    out.writerow(("字段", "场景", "难度", "回合", "状态", "正文", "后缀", "分值", "原正文宽",
                  "A1正文宽", "A2正文宽", "A1墨高", "A2墨高", "原总宽", "A1总宽", "A2总宽",
                  "A1余量", "A2余量", "可用宽度"))

    def measure(panel, sample, scale):
        columns = [[gap(raster, row, scale, edition) for row in sample] for edition in EDITIONS]
        original, old, after = columns
        limit = reserve(panel, scale) if scale == 150 else 0
        if min(after) < limit:
            raise ValueError(f"Margin < {limit}px at {scale}%: {sample[after.index(min(after))]}")
        return dict(rows=len(sample), budget=budget(panel, scale), overflow_before=sum(g < 0 for g in original),
                    minimum_gap_before=min(original), overflow_after=sum(g < 0 for g in after),
                    minimum_gap_after=min(after), minimum_gap_a1=min(old))

    for panel, field in FIELDS.items():
        subset = [r for r in rows if r["panel"] == panel]
        names = {r["name"] for r in subset}
        counts = Counter()
        examples = {}
        focus = []
        px = pixels(field.base, 150)
        face = (field.weight, "old_"+panel, panel)
        for r in subset:
            name = r["name"]
            a1 = gap(raster, r, 150, "a1")
            a2 = gap(raster, r, 150, "a2")
            widths = tuple(raster.width(s, px, name, r["strike"]) for s in face)
            if widths[2] < widths[1] or widths[2] > widths[0]:
                raise ValueError(f"Title width regression at {panel}: {name!r} {widths}")
            if widths[2] > widths[1]:
                counts["wider_body_rows"] += 1
            if widths[2] < widths[0]:
                counts["selected_rows"] += 1
            if other(raster, r, 150) != sum(side_text(raster, r, 150)):
                counts["side_spacing_changed_rows"] += 1
            tight = min(a1, a2)
            if name == FOCUS or r["key"] == "id_objective_name_brief_Krasnogvardeysk":
                focus.append(r)
            elif (widths[0] != widths[1] or widths[1] != widths[2]) and (
                    name not in examples or tight < examples[name][0]):
                examples[name] = tight, r
        detail = report[panel] = dict(counts, stock_rules=len(names & selected[panel].keys()),
                                      selected_names=len(selected[panel]),
                                      scales={str(k): measure(panel, subset, k) for k in SCALES})
        for scale, summary in detail["scales"].items():
            if summary["minimum_gap_a1"] != prior["widths"][panel]["scales"][scale]["minimum_gap_after"]:
                raise ValueError(f"A1 reference gaps changed: {panel} {scale}")
        if panel == "description":
            detail["supplement"] = {str(s): measure(panel, extra, s) for s in SCALES}
        for r in focus + [examples[name][1] for name in sorted(examples)]:
            metrics = [raster.stats(s, px, r["name"], r["strike"]) for s in face]
            area = budget(panel, 150)
            gaps = [gap(raster, r, 150, edition) for edition in EDITIONS]
            level = {"easy": "简单", "normal": "普通", "classic": "经典"}[r["difficulty"]]
            out.writerow((LABELS[panel], r["scene"], level, r["turn"], r["state"], r["name"],
                          r["suffix"], r["value"], *(x[0] for x in metrics), metrics[1][1], metrics[2][1],
                          *(area-g for g in gaps), *gaps[1:], area))
    return report, stream.getvalue().encode("utf-8-sig")
