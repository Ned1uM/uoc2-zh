"""Check pairs of actual bonus lines at their native anchors, without a window."""
import ctypes as ct
from functools import lru_cache

from d2_metrics import FIELDS, pixels


def counted_pairs(cases, extra):
    """Join native descriptions to their own titles. Strikes are layout probes only.

    Return grid rows alone. Use vertical(raster, cases + counted_pairs(cases, extra))
    for the union, or pass the grid directly for separate counts.
    """
    from d2_cases import COUNTED
    from d2_counts import MAX_DISPLAY_COUNT

    # Cases retain the exact formatted text but no numeric threshold. Resolve
    # by model + full text, without parsing digits from the translation.
    index, counts = {}, {}
    for row in extra:
        if row.get("phase") != "count_grid":
            continue
        model, threshold = key = row["model"], row["threshold"]
        pair = model, row["name"]
        if model not in COUNTED or row["panel"] != "description" or pair in index:
            raise ValueError(f"Invalid or ambiguous grid row: {pair!r}")
        index[pair] = key
        values = counts.setdefault(key, {})
        if row["count"] in values:
            raise ValueError(f"Duplicate count for {key!r}")
        values[row["count"]] = row["name"]

    titles = {}
    for row in cases:
        if row["panel"] != "bonus" or row["model"] not in COUNTED:
            continue
        pair = row["model"], row["description"]
        if pair not in index:
            raise ValueError(f"Counted objective missing from grid: {pair!r}")
        titles.setdefault(index[pair], set()).add(row["name"])
    if not titles or titles.keys() != counts.keys():
        raise ValueError("Unmatched count thresholds or no matching titles")

    result = []
    for (model, threshold), names in sorted(titles.items()):
        values = counts[model, threshold]
        if values.keys() != set(range(MAX_DISPLAY_COUNT + 1)):
            raise ValueError(f"Incomplete {model} sample range at {threshold}")
        for count, description in sorted(values.items()):
            for name in sorted(names):
                for strike in (False, True):
                    result.append(dict(panel="bonus", phase="count_grid", model=model,
                                       threshold=threshold, count=count, name=name,
                                       description=description, strike=strike, strike_description=strike))
    return result


def _metrics(ttf, handle, ch):
    left, lo, hi, advance = [ct.c_int() for _ in range(4)]
    if ttf.TTF_GlyphMetrics(handle, ord(ch), ct.byref(left), None, ct.byref(lo),
                            ct.byref(hi), ct.byref(advance)):
        raise ValueError(f"Cannot measure glyph {ch!r}")
    return left.value, hi.value - lo.value, advance.value


def _mask(raster, scale, panel, modified, text, strike):
    field = FIELDS[panel]
    style = panel if modified else field.weight
    px = pixels(field.base, scale)
    handle = raster._font(style, px, strike)
    ttf = raster.rt.ttf
    # Objective sheet lines 276–306 use topleft / baseleft respectively.
    # tools.draw.align_with_font uses glyph A for the top alignment.
    pad = pixels(3, scale)
    anchor = (pad + _metrics(ttf, handle, "A")[1] if panel == "bonus"
              else pixels(30, scale) - pad)
    top = anchor - ttf.TTF_FontAscent(handle)
    # Match Scratch._render_text's negative-bearing workaround. This applies
    # even to short unmodified names. The two runs share the same x origin.
    left = _metrics(ttf, handle, text[0])[0]
    skip = 0
    if left < 0:
        text = " " + text
        skip = _metrics(ttf, handle, " ")[2] + left
        if skip < 0:
            raise ValueError("Unsupported left bearing exceeds the advance of a space")
    rows = raster.bitmap(style, px, text, strike)
    # One nonzero byte per occupied column. Bitwise AND then counts shared
    # pixels regardless of the original antialiasing level. No panel crop.
    solid = b"\0" + b"\1" * 255
    return {top + y: int.from_bytes(row[skip:].translate(solid), "little")
            for y, row in enumerate(rows) if any(row)}


def _contact(name, description):
    overlap = touch = 0
    for y, ink in name.items():
        overlap += (ink & description.get(y, 0)).bit_count()
        touch += (ink & (description.get(y + 1, 0) | description.get(y - 1, 0))).bit_count()
    return overlap, touch


def _compare(raster, pairs, scale):
    @lru_cache(8192)
    def mask(panel, modified, text, strike):
        return _mask(raster, scale, panel, modified, text, strike)

    result = dict(before_overlap=0, after_overlap=0, new_overlap=0, cleared_overlap=0,
                  increased_existing_overlap=0, before_touch_only=0, after_touch_only=0,
                  new_contact=0, max_shared_pixels_before=0, max_shared_pixels_after=0,
                  examples={})
    for name, description, strike, strike_description in pairs:
        (a, ta), (b, tb) = [
            _contact(mask("bonus", modified, name, strike),
                     mask("description", modified, description, strike_description))
            for modified in (False, True)
        ]
        result["max_shared_pixels_before"] = max(result["max_shared_pixels_before"], a)
        result["max_shared_pixels_after"] = max(result["max_shared_pixels_after"], b)
        for key, condition in (
            ("before_overlap", a > 0), ("after_overlap", b > 0),
            ("new_overlap", not a and b), ("cleared_overlap", a and not b),
            ("increased_existing_overlap", b > a > 0),
            ("before_touch_only", not a and ta), ("after_touch_only", not b and tb),
            ("new_contact", not (a or ta) and (b or tb)),
        ):
            if not condition:
                continue
            result[key] += 1
            if key in ("before_overlap", "new_overlap", "new_contact", "increased_existing_overlap"):
                result["examples"].setdefault(key, dict(
                    name=name, description=description, strike=strike,
                    strike_description=strike_description, shared_before=a, shared_after=b,
                    vertical_neighbors_before=ta, vertical_neighbors_after=tb))
    mask.cache_clear()
    return result


def vertical(raster, cases):
    """Compare by unique rendered pair, including each line's strikethrough."""
    pairs = sorted({(r["name"], r["description"], bool(r["strike"]), bool(r["strike_description"]))
                    for r in cases if r["panel"] == "bonus" and r.get("description")},
                   key=lambda pair: (pair[1], pair[0], pair[2:]))
    if not pairs:
        raise ValueError("No bonus title/description pairs to check")
    return dict(unique_pairs=len(pairs), ink_alpha_min=1, panel_cropped=False,
                overlap="same pixel", touch_only="vertical neighbors without overlap",
                new_contact="neither before, either after",
                scales={str(scale): _compare(raster, pairs, scale) for scale in (100, 150, 200)})
