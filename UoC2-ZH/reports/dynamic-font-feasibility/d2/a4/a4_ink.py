"""Measure the complete Tallinn score mask and its Han strokes on both mounted faces."""
from pathlib import Path
import sys

D2 = str(Path(__file__).resolve().parents[1])
if D2 not in sys.path:
    sys.path.insert(0, D2)
from a3 import a3_nord
from d2_metrics import pixels


TITLE = a3_nord.TITLES["score"]
VISIBLE = [i for i, ch in enumerate(TITLE) if not ch.isspace()]
HAN = [i for i in VISIBLE if "一" <= TITLE[i] <= "鿿"]
THRESHOLD = 128
CONTROLS = {
    "prefix": ["甲" + TITLE, " " + TITLE],
    "suffix": [TITLE + "乙", TITLE + " "],
    "truncated": [TITLE[1:], TITLE[:-1], a3_nord.NORDLAND, TITLE.removesuffix("志愿装甲掷弹兵师")],
    "changed": [TITLE.replace("11", "12"), TITLE.replace("北欧", "北海")],
    "ordinary": ["Destroy", "北欧", "第11“北欧”", "志愿装甲掷弹兵师", "Buffs",
                 *dict.fromkeys(TITLE[i] for i in VISIBLE)],
}


def _controls(raster, px):
    # Compare identical complete runs. Shaping the pieces independently would
    # miss existing ligatures and trigger a different whole-title rule.
    checked = {}
    for group, names in CONTROLS.items():
        for text in names:
            for strike in (False, True):
                if raster.bitmap("old_score", px, text, strike) != raster.bitmap("score", px, text, strike):
                    raise ValueError(f"Changed {group} control at {px}px, strike={strike}: {text!r}")
        checked[group] = 2 * len(names)
    return checked


def _ink(rows):
    indices = [i for i, row in enumerate(rows) if any(row)]
    if not indices:
        raise ValueError("Empty score mask")
    alpha = sum(map(sum, rows))
    return dict(ink_height_px=indices[-1]-indices[0]+1, strong_rows=sum(max(row) >= THRESHOLD for row in rows),
                alpha_sum=alpha,
                opaque_equivalent_px=round(alpha/255, 2))


def _body(rows, spans, px):
    """Use actual GSUB outlines to partition one unstruck SDL_ttf surface.

    Treat the space as a separator between y and 肃. The three Han groups
    exclude the prefix, digits and quotes. Internal tracking adds no outline
    width and blank columns do not contribute to the stroke-column count.
    """
    width = len(rows[0])
    if len(spans) != len(TITLE) or abs(spans[-1][1]*px - width) > 2:
        raise ValueError(f"Unexpected score outline extent at {px}px")
    edges, cuts = {}, [0]
    for i, j in zip(VISIBLE, VISIBLE[1:]):
        right, left = spans[i][1]*px, spans[j][0]*px
        center = round((right+left)/2)
        if not cuts[-1] < center < width-1 or center < 2:
            raise ValueError(f"Invalid score boundary at {px}px: {TITLE[i:j+1]}")
        cuts.append(center)
        # Same ±1 pixel allowance and weaker-neighbour test as Alpha 3.
        peak = min(max(min(row[x-1], row[x]) for row in rows) for x in range(center-1, center+2))
        edges[TITLE[i:j+1]] = dict(outline_gap_px=round(left-right, 4), bridge_alpha=peak)
    cuts.append(width)
    regions = [slice(cuts[k], cuts[k+1]) for k, i in enumerate(VISIBLE) if i in HAN]
    han = [b"".join(row[region] for region in regions) for row in rows]
    outlines = sum((spans[i][1]-spans[i][0])*px for i in HAN)
    peaks = [max(col) for col in zip(*rows, strict=True)]
    columns = {TITLE[i]: sum(v >= THRESHOLD for v in peaks[region])
               for i, region in zip(HAN, regions, strict=True)}
    return dict(width_px=width, **_ink(rows),
                han=dict(**_ink(han), outline_width_px=round(outlines, 4),
                         strong_columns=sum(columns.values()), strong_columns_by_character=columns),
                maximum_bridge_alpha=max(item["bridge_alpha"] for item in edges.values()),
                strong_contacts=[key for key, item in edges.items() if item["bridge_alpha"] >= THRESHOLD],
                edges=edges)


def _extent(rows):
    """Half-open span of all nonzero ink, including faint antialiasing."""
    occupied = [i for i, col in enumerate(zip(*rows, strict=True)) if any(col)]
    if not occupied:
        raise ValueError("Empty placed score run")
    return occupied[0], occupied[-1]+1


def _placement(raster, scale, prefix, padding):
    """Independent score and name anchors, including both struck title states."""
    px, pad, border = (pixels(dim, scale) for dim in (15, padding, 1))
    room = pixels(250, scale) - 2*(border+pad)
    states = {}
    for value, strike in (("-/20", False), ("20/20", True), ("0/20", True)):
        name = raster.bitmap(prefix+"score", px, TITLE, strike)
        score = raster.bitmap(prefix+"time", px, value)
        left, end = _extent(name)
        start, right = _extent(score)
        x = room - len(score[0])
        # Sheet origins use the content edge, while the right anchor has
        # already deducted both borders. Compare with the inner frame.
        state = dict(strike=strike, value_width_px=len(score[0]), remaining_px=x-len(name[0]),
                     ink_gap_px=x+start-end, frame_left_px=pad-border+left,
                     frame_right_px=pad+border+len(score[0])-right)
        if min(state[key] for key in ("remaining_px", "ink_gap_px", "frame_left_px", "frame_right_px")) <= 0:
            raise ValueError(f"Score clearance lost at {scale}% for {value}: {state}")
        states[value] = state
    return dict(budget_px=room, states=states)


def _check(old, new, scale):
    # Width alone can grow from a larger space or added tracking. Require
    # wider Han outlines, more high-coverage raster columns and actual ink.
    if (new["width_px"] <= old["width_px"]
            or any(new["han"][k] <= old["han"][k] for k in ("outline_width_px", "strong_columns"))
            or any(b["alpha_sum"] <= a["alpha_sum"] or b["ink_height_px"] < a["ink_height_px"]
                   or b["strong_rows"] < a["strong_rows"]
                   for a, b in ((old, new), (old["han"], new["han"])))):
        raise ValueError(f"Insufficient score ink or Han stroke coverage at {scale}%")
    crowded = [key for key, edge in new["edges"].items()
               if edge["outline_gap_px"] <= 0 or edge["bridge_alpha"] >= THRESHOLD]
    if crowded:
        raise ValueError(f"Crowded score boundaries at {scale}%: {crowded}")


def verify(raster):
    """Report offline evidence only. The bridge threshold is a diagnostic proxy."""
    editions = (("a3", "old_", 12), ("a4", "", 8))
    spans = {key: a3_nord._outlines(raster.files[prefix+"score"], TITLE)
             for key, prefix, _ in editions}
    scales = {}
    for scale in (100, 150, 200):
        px = pixels(15, scale)
        pair = {}
        for key, prefix, padding in editions:
            rows = raster.bitmap(prefix+"score", px, TITLE)
            pair[key] = _body(rows, spans[key], px) | _placement(raster, scale, prefix, padding)
        _check(pair["a3"], pair["a4"], scale)
        scales[str(scale)] = dict(px=px, **pair, controls=_controls(raster, px))
    return dict(title=TITLE, reference_scale=150, scales=scales, threshold=THRESHOLD,
                han_characters="".join(TITLE[i] for i in HAN), control_texts=CONTROLS,
                controls_unit="Identical A3/A4 masks per group, unstruck and struck.",
                ink="Unstruck title. Alpha sum / 255 gives fully opaque equivalent pixels. Strong rows and "
                    "columns contain at least one pixel at or above threshold.",
                han="Sum of Han outline widths. Pixel counts use slices of the complete mask, divided "
                    "midway between adjacent outlines. Character assignments are approximate.",
                contact="Lowest peak shared alpha over three vertical dividers at the outline midpoint +/- 1 px. "
                        "A diagnostic, not a reading test.")
