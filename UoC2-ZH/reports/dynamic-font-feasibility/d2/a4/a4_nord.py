"""One whole-run score variant for the Nordland objective in Tallinn."""

SCORE = 'Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师'
# SDL_ttf at the unchanged 15 px design size (22 px at UI 150%).
A3_PX = {100: 185, 150: 271, 200: 369}
TITLE_PX = {100: 191, 150: 282, 200: 383}

# Tracking is subtracted from the scaled advance, in thousandths of an em.
# Keep the Latin serifs apart and retain a word space before the first Han.
PREFIX_TRACKING = (-15, -15, -12, 9, -3, -12, -2, 42)
# Use outer quote space to widen the Han. Give 清党 space from 第1, and
# 掷弹 space from 装甲. Keep 北欧 distinct without moving the score value.
TRACKING = {"清": -2, "军": 17, "第": 52, "“": 22, "北": -32, "”": 286,
            "装": 40, "掷": 5, "师": 0}


def plan(text, run, available_px):
    """Fit the exact score name after reserving the value and gap at 150%.

    One tested plan serves all three scales. Fail closed if its room shrinks,
    so that the compiler cannot silently introduce an untested squeeze.
    """
    if text != SCORE:
        raise ValueError("Expected the complete Nordland score title")
    if type(available_px) is not int or available_px < TITLE_PX[150]:
        raise ValueError("Nordland requires at least 282 px for the title at 150%")
    for i, (ch, glyph) in enumerate(zip(text, run, strict=True)):
        if i < len(PREFIX_TRACKING):
            yield glyph, 52, 74, PREFIX_TRACKING[i]
        elif ch == "1":
            yield glyph, 56, 74, 290 if text[i+1] == "“" else 30
        elif ch in "“”":
            yield glyph, 56, 74, TRACKING[ch]
        else:
            yield glyph, 61, 82, TRACKING.get(ch, 25)


def _bounds(raster, style, px, width):
    plain = raster.bitmap(style, px, SCORE)
    struck = raster.bitmap(style, px, SCORE, True)
    if len(plain[0]) != width or len(struck[0]) != width or len(plain) != len(struck):
        raise ValueError(f"Unexpected Nordland title dimensions for {style} at {px} px")
    ink = [y for y, row in enumerate(plain) if any(row)]
    changes = [y for y, pair in enumerate(zip(plain, struck)) if pair[0] != pair[1]]
    if not ink or len(changes) != 1 or struck[changes[0]] != b"\xff" * width:
        raise ValueError(f"Unexpected Nordland strike for {style} at {px} px")
    return dict(surface_height_px=len(plain), ink_top_px=ink[0], ink_bottom_px=ink[-1],
                strike_y_px=changes[0])


def verify(raster):
    """The taller Han must fit inside the same full-line ink box and strike row."""
    report = {}
    for scale, width in TITLE_PX.items():
        px = 15 * scale // 100
        before = _bounds(raster, "old_score", px, A3_PX[scale])
        after = _bounds(raster, "score", px, width)
        if before != after:
            raise ValueError(f"Nordland vertical extent or strike changed at {scale}%")
        report[str(scale)] = dict(a3_width_px=A3_PX[scale], a4_width_px=width, **after)
    return report
