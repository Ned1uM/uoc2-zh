"""Two native-size columns. Draw every string as an independent SDL_ttf run."""
from io import BytesIO

from a2_type import FIELDS, pixels
from d2_board import NORDLAND
from d2_report import FOCUS, LABELS

# Main and bonus names, one- and two-digit deadlines, and score states.
EXAMPLES = (
    ("leningrad_novgorod", "primary", FOCUS, "opening"),
    ("lyuban_offensive", "score", FOCUS, "opening"),
    ("moscow_offensive_left", "primary", "纳罗-福明斯克", "opening"),
    ("unternehmen_25", "primary", "前往斯科普里", "opening"),
    ("crimea", "score", "克拉斯诺佩列科普斯克", "opening"),
    ("tallinn_cesis", "bonus", NORDLAND, "opening"),
    ("tallinn_cesis", "score", "Destroy " + NORDLAND, "opening"),
    ("leningrad_novgorod", "score", FOCUS, "captured"),
    ("taman", "primary", "图兹拉沙嘴", "opening"),
)


def board(raster, cases):
    c = raster.rt.cairo
    lefts, width, height = (36, 437), 848, 1170
    sheet = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    ctx = c.Context(sheet)
    body, quiet, bright, accent, gold = "F0E3C7", "A8BAC0", "EDF3F0", "83DFBE", "DBBD82"

    def color(tone):
        ctx.set_source_rgb(*(v/255 for v in bytes.fromhex(tone)))

    def rect(x, y, w, h, tone):
        color(tone)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    def draw(text, x, y, size, tone, font="Sans", *, right=False, strike=False):
        if not text:
            return 0
        rows = raster.bitmap(font, size, text, strike)
        w, h = len(rows[0]), len(rows)
        stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, w)
        data = bytearray(b"".join(row.ljust(stride, b"\0") for row in rows))
        mask = c.ImageSurface.create_for_data(data, c.FORMAT_A8, w, h, stride)
        color(tone)
        ctx.mask_surface(mask, x-w if right else x, y)
        return w

    rect(0, 0, width, height, "101B22")
    rect(36, 27, 5, 32, accent)
    draw("目标与计分面板", 54, 17, 29, bright)
    draw("D2    /    ALPHA 2", 812, 20, 19, accent, right=True)
    draw("UI 150%     ·     原尺寸离线对照     ·     每栏 375 像素", 36, 66, 15, quiet)
    draw("BUILD   25892462", 812, 66, 14, quiet, right=True)
    for x, head, tone in zip(lefts, ("Alpha 1    /    上一版", "Alpha 2    /    调整间距后"), (gold, accent)):
        draw(head, x, 102, 17, tone)
        rect(x, 133, 375, 2, tone)

    for i, (scene, panel, name, phase) in enumerate(EXAMPLES):
        level = "easy" if phase == "opening" else "classic"
        row = next(r for r in cases if not r["variant"] and r["scenario"] == scene and r["panel"] == panel
                   and r["name"] == name and r["phase"] == phase and r["difficulty"] == level)
        y = 144 + 104*i
        header = row["scene"] + "  /  " + LABELS[panel] + (" · 模拟完成" if row["strike"] else "")
        draw(header, 36, y, 14, bright)
        px = pixels(FIELDS[panel].base, 150)
        original = raster.stats("Bold", px, name, row["strike"])
        old, new = [raster.stats(f, px, name, row["strike"]) for f in ("old_"+panel, panel)]
        tag = f"名称  {old[0]} → {new[0]} px"
        if old == new:
            tag += "    原样对照"
        elif new == original:
            tag += "    恢复原字形"
        draw(tag, 812, y, 14, quiet if old == new else accent, right=True)
        for col, x in enumerate(lefts):
            cy = y + 29
            rect(x, cy, 375, 63, "1E2B34")
            if panel != "score":
                rect(x+84, cy+10, 1, 43, "495762")
                if panel == "primary":
                    draw("50", x+31, cy+13, 24, gold, "primary" if col else "old_primary")
                else:
                    draw("奖励", x+28, cy+20, 14, gold)
            if panel == "score":
                tw = draw(name, x+18, cy+14, px, body, "score" if col else "old_score", strike=row["strike"])
                font = "time" if col else "Regular"
                draw(row["suffix"], x+18+tw, cy+14, 22, quiet, font)
                draw(row["value"], x+355, cy+14, 22, quiet, font, right=True)
            elif panel == "primary":
                draw(name, x+100, cy+12, px, body, "primary" if col else "old_primary")
                draw(row["suffix"], x+355, cy+17, 18, quiet, "turn" if col else "Bold", right=True)
            else:
                draw(name, x+100, cy+4, px, body, "bonus" if col else "old_bonus")
                draw(row["description"], x+100, cy+25, 21, "D6CBAC",
                     "description" if col else "old_description")
    rect(36, 1089, 776, 1, "42545B")
    draw("标注只计名称宽度。括号、汉字和回合数保留原笔画，时限间距单独调整。", 36, 1100, 14, quiet)
    draw("使用游戏字体和原行宽，背景与奖励栏为示意。完成样本仅验证显示。", 36, 1125, 14, quiet)
    stream = BytesIO()
    sheet.write_to_png(stream)
    return stream.getvalue()
