"""Measure clear columns between adjacent Alpha 2 ink masks. No screen capture."""
import ctypes as ct
from functools import lru_cache
from pathlib import Path
import sys


D2 = str(Path(__file__).resolve().parents[1])
if D2 not in sys.path:
    sys.path.insert(0, D2)
from d2_metrics import FIELDS, SCALES, budget, pixels


def _extent(raster, style, px, text, strike):
    """Return the placed advance and half-open ink interval relative to its origin."""
    width = raster.width(style, px, text, strike)
    skip = 0
    if raster.padded(style, px, text):
        # Match Scratch's negative-bearing path in d2_paint. Strike bars may
        # cover the artificial space, so scan within the actual placed rect.
        font = raster._font(style, px, False)
        metrics = raster.rt.ttf.TTF_GlyphMetrics
        bearing, advance = ct.c_int(), ct.c_int()
        if (metrics(font, ord(text[0]), ct.byref(bearing), None, None, None, None)
                or metrics(font, ord(" "), None, None, None, None, ct.byref(advance))):
            raise ValueError(f"Cannot measure Scratch padding for {text!r}")
        skip = advance.value + bearing.value
        text = " " + text
    mask = raster.bitmap(style, px, text, strike)
    if skip < 0 or abs(len(mask[0]) - skip - width) > 2:
        raise ValueError(f"Scratch width mismatch for {style} {px} {text!r}")
    left, right = width, 0
    for scan in mask:
        span = scan[skip:skip + width]
        if any(span):
            left = min(left, len(span) - len(span.lstrip(b"\0")))
            right = max(right, len(span.rstrip(b"\0")))
    if right <= left:
        raise ValueError(f"No placed ink for {style} {px} {text!r}")
    return width, left, right


def _scale(raster, rows, scale):
    @lru_cache(None)
    def ink(style, px, text, strike):
        return _extent(raster, style, px, text, strike)

    pairs = {}

    def check(pair, row, end, start):
        free = start - end
        limit = 2 if scale == 150 and pair == "score_name_turn" else 1
        if free < limit:
            raise ValueError(f"Insufficient ink gap {pair} at {scale}%: {free}px for "
                             f"{row['name']!r}, {row['suffix']!r}, {row['value']!r}")
        item = pairs.setdefault(pair, dict(rows=0, required=limit))
        item["rows"] += 1
        if "minimum" not in item or free < item["minimum"]:
            item.update(minimum=free, left_end=end, right_start=start,
                        example={key: row[key] for key in ("name", "suffix", "value", "strike")})

    for row in rows:
        panel = row["panel"]
        suffix = row["suffix"]
        space = budget(panel, scale)
        px = pixels(FIELDS[panel].base, scale)
        width, _, end = ink(panel, px, row["name"], row["strike"])
        if panel == "primary":
            if suffix:
                sw, sl, _ = ink("turn", pixels(12, scale), suffix, row["strike_suffix"])
                check("primary_name_turn", row, end, space - sw + sl)
            continue

        # The score suffix starts at the name's advance, not its last painted
        # column. Both the deadline and the separate value use objective_font_turns.
        vw, vl, _ = ink("time", px, row["value"], row["strike_value"])
        start = space - vw + vl
        if not suffix:
            check("score_name_value", row, end, start)
        else:
            if suffix.startswith(" （第 "):
                kind = "turn"
            elif suffix.startswith(" (") and suffix.endswith(")"):
                kind = "points"
            else:
                raise ValueError(f"Unexpected score suffix {suffix!r}")
            _, sl, sr = ink("time", px, suffix, row["strike_suffix"])
            check(f"score_name_{kind}", row, end, width + sl)
            check(f"score_{kind}_value", row, width + sr, start)
    if len(pairs) != 6:
        raise ValueError(f"Missing adjacent fields in the stock sample at {scale}%")
    return pairs


def verify(raster, rows):
    """Check stock rows. Every nonzero mask sample counts, across all baselines."""
    stock = [r for r in rows if r["panel"] in ("primary", "score")]
    return {str(scale): _scale(raster, stock, scale) for scale in SCALES}
