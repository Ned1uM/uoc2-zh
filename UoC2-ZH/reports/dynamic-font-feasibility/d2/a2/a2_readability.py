"""Compare stock body masks at UI 150%. Geometry does not rate human legibility."""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys

D2 = str(Path(__file__).resolve().parents[1])
if D2 not in sys.path:
    sys.path.insert(0, D2)
from d2_metrics import FIELDS, pixels


PLACE = "克拉斯诺格瓦尔杰伊斯克"
NORDLAND = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
FOCUS = {
    "primary": {PLACE, "克拉斯诺阿尔梅伊斯科耶", "索日河桥头堡", "图兹拉沙嘴"},
    "bonus": {PLACE, NORDLAND},
    "description": {"战俘数至少 135（当前：134）", "兵力点损失少于 105 个（当前：104）"},
    "score": {PLACE, "Destroy " + NORDLAND},
}
VERSIONS = ("source", "a1", "a2")


def _dimensions(stats, original):
    w, h, _ = stats
    return dict(width=w, ink_height=h, width_ratio=round(w / original[0], 5),
                identical_to_source=stats == original)


def _focus(raster, styles, px, text, values):
    """Alpha mass in equivalent opaque pixels avoids treating faint edges as solid."""
    result = {}
    for key, style, stats in zip(VERSIONS, styles, values):
        data = b"".join(raster.bitmap(style, px, text))
        result[key] = dict(_dimensions(stats, values[0]), ink_pixels=len(data) - data.count(0),
                           opaque_equivalent_px=round(sum(data) / 255, 2),
                           missing=raster.missing(style, px, set(text)))
    return result


def _summary(group):
    if not group:
        return dict(names=0, rows=0)

    def distribution(index):
        # Compare exact fractions, never rounded values. Break ties by panel and text.
        def order(key):
            source = group[key][0]
            return Fraction(group[key][index][0], source[0]), key

        key = min(group, key=order)
        source, sample = group[key][0], group[key][index]
        return dict(
            below_75=sum(4 * v[index][0] < 3 * v[0][0] for v in group.values()),
            minimum_ink_height=min(v[index][1] for v in group.values()),
            narrowest=dict(panel=key[0], name=key[1], source_width=source[0],
                           **_dimensions(sample, source)))

    widths = Counter()
    heights = Counter()
    occurrences = Counter()
    width_restored = pixels_restored = 0
    for source, old, new, count in group.values():
        change = "wider" if new[0] > old[0] else "narrower" if new[0] < old[0] else "same"
        widths[change] += 1
        occurrences[change] += count
        heights["taller" if new[1] > old[1] else "shorter" if new[1] < old[1] else "same"] += 1
        width_restored += old[0] < source[0] == new[0]
        pixels_restored += old != source and new == source
    keys = ("wider", "same", "narrower")
    return dict(names=len(group), rows=sum(occurrences.values()),
                width={k: widths[k] for k in keys},
                row_width={k: occurrences[k] for k in keys},
                ink_height={k: heights[k] for k in ("taller", "same", "shorter")},
                original_width_restored=width_restored, original_pixels_restored=pixels_restored,
                a1=distribution(1), a2=distribution(2))


def evaluate(raster, rows):
    """Use split stock rows only. Count one full string per panel, not one per turn.

    A completed-only description may have no unstruck instance. Report such strings
    separately to keep the line drawn through them out of ordinary ink heights.
    """
    counts = Counter((r["panel"], r["name"], bool(r.get("strike"))) for r in rows)
    normal, struck_only, focus = {}, {}, {}
    for (panel, text, strike), count in sorted(counts.items()):
        if strike and (panel, text, False) in counts:
            continue
        field = FIELDS[panel]
        px = pixels(field.base, 150)
        styles = (field.weight, "old_" + panel, panel)
        values = tuple(raster.stats(style, px, text, strike) for style in styles)
        group = struck_only if strike else normal
        group[panel, text] = (*values, count)
        if not strike and text in FOCUS[panel]:
            focus.setdefault(panel, {})[text] = _focus(raster, styles, px, text, values)

    return dict(
        scale=150, stock_rows=sum(counts.values()),
        scope="Body masks only, before placement. No deadline suffix, score value or live readability test.",
        unit="One unstruck string per field. row_width counts repeated unstruck rows.",
        titles=_summary({k: v for k, v in normal.items() if k[0] != "description"}),
        panels={p: _summary({k: v for k, v in normal.items() if k[0] == p}) for p in FIELDS},
        strike_only=_summary(struck_only), focus=focus)
