"""Compare real font masks and native widths under each edition's own geometry."""
from collections import defaultdict
from io import StringIO
import csv

from a3_type import FIELDS, original_budget, budget, gap, margin, pixels
from a3_extremes import LOCKED
from d2_metrics import SCALES
from d2_report import LABELS
import a2_readability


def readability(raster, rows):
    # The A2 analyzer labels the first two experimental masks a1 and a2.
    # Rename those fields explicitly, leaving literal strings unchanged.
    def edition_names(value):
        if isinstance(value, dict):
            return {{"a1": "a2", "a2": "a3"}.get(k, k): edition_names(v) for k, v in value.items()}
        return value
    result = edition_names(a2_readability.evaluate(raster, rows))
    titles = result["titles"]
    if (titles["width"]["narrower"] or titles["ink_height"]["shorter"]
            or titles["a2"]["below_75"] != 10 or titles["a3"]["below_75"] >= 10):
        raise ValueError("Unexpected title regression or no improvement in the lowest-width group")
    return result


def measure(raster, rows, panel, scale, before):
    original, prior, current = (
        [gap(raster, r, scale, edition) for r in rows] for edition in ("original", "a2", "a3"))
    if min(current) < 0:
        raise ValueError(f"Overflow at {scale}%: {rows[current.index(min(current))]}")
    if min(prior) != before["minimum_gap_after"]:
        raise ValueError(f"Incorrect reconstructed A2 measurements at {scale}% in {panel}")
    if scale == 150:
        for r, free in zip(rows, current, strict=True):
            if free < margin(panel, r["name"]):
                raise ValueError(f"Insufficient margin for {r['name']!r} in {panel}")
    return dict(rows=len(rows), original_budget=original_budget(panel, scale), budget=budget(panel, scale),
                minimum_gap_before=min(original), minimum_gap_a2=min(prior), minimum_gap_after=min(current),
                overflow_before=sum(g < 0 for g in original), overflow_after=0)


def analyze(raster, rows, extra, selected, prior):
    stream = StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("字段", "场景", "难度", "回合", "状态", "正文", "后缀", "分值", "原正文宽",
                     "A2正文宽", "A3正文宽", "A2墨高", "A3墨高", "A2可用", "A3可用",
                     "A2总宽", "A3总宽", "A2余量", "A3余量", "原宽75%以下专项"))
    widths = {}
    for panel, field in FIELDS.items():
        subset = [r for r in rows if r["panel"] == panel]
        by_name = defaultdict(list)
        for r in subset:
            by_name[r["name"]].append(r)
        detail = widths[panel] = dict(selected_names=len(selected[panel]),
                                      stock_rules=len(set(by_name) & selected[panel].keys()))
        samples = {"scales": subset}
        if panel == "description":
            samples["supplement"] = extra
        for group, sample in samples.items():
            base = prior["widths"][panel][group]
            detail[group] = {str(k): measure(raster, sample, panel, k, base[str(k)]) for k in SCALES}
        px = pixels(field.base, 150)
        area2, area3 = original_budget(panel, 150), budget(panel, 150)
        for name, group in sorted(by_name.items()):
            styles = (field.weight, "old_"+panel, panel)
            w, w2, w3 = [raster.width(s, px, name) for s in styles]
            if not w2 <= w3 <= w:
                raise ValueError(f"Unexpected change in {panel}: {name}")
            if name not in selected[panel] and w2 == w3:
                continue
            # Keep every state for the ten narrowest names, and the most
            # constrained observed row for each other affected name.
            special = (panel, name) in LOCKED
            focus = group if special else [min(group, key=lambda r: gap(raster, r, 150, "a3"))]
            for r in focus:
                h2, h3 = [raster.stats(s, px, name, r["strike"])[1] for s in styles[1:]]
                g2, g3 = [gap(raster, r, 150, e) for e in ("a2", "a3")]
                level = {"easy": "简单", "normal": "普通", "classic": "经典"}[r["difficulty"]]
                writer.writerow((LABELS[panel], r["scene"], level, r["turn"], r["state"], name,
                                 r["suffix"], r["value"], w, w2, w3, h2, h3, area2, area3,
                                 area2-g2, area3-g3, g2, g3, "是" if special else ""))
    return widths, stream.getvalue().encode("utf-8-sig")
