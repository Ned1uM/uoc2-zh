"""Render an offline comparison from uncropped, original SDL_ttf masks."""
from io import BytesIO

from d2_metrics import FIELDS, gap, pixels, split_descriptions
from d2_report import FOCUS, LABELS

NORDLAND = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
EXAMPLES = (
    ("leningrad_novgorod", "primary", FOCUS, "opening", "easy"),
    ("lyuban_offensive", "score", FOCUS, "opening", "easy"),
    ("lyuban_offensive", "bonus", FOCUS, "opening", "easy"),
    ("prague_moravia", "bonus", "俘获中央集团军群", "near_limit", "classic"),
    ("berlinaxis", "bonus", "保持部队完整", "near_limit", "classic"),
    ("tallinn_cesis", "bonus", NORDLAND, "opening", "classic"),
    ("tallinn_cesis", "score", "Destroy " + NORDLAND, "opening", "classic"),
    ("leningrad_novgorod", "score", FOCUS, "captured", "classic"),
    ("taman", "primary", "图兹拉沙嘴", "opening", "easy"),
)


def examples(cases):
    for scene, panel, name, phase, difficulty in EXAMPLES:
        yield next(r for r in cases if not r["variant"] and r["scenario"] == scene and r["panel"] == panel
                   and r["name"] == name and r["phase"] == phase and r["difficulty"] == difficulty)


def board(raster, cases):
    c = raster.rt.cairo
    cards = list(examples(cases))
    margin, lefts, step, top = 32, (32, 431), 105, 136
    width, height = 838, top + step*len(cards) + 86
    sheet = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    ctx = c.Context(sheet)
    cream, white, grey, mint, coral, gold = "F8E8C8", "F0F4F3", "A7BABF", "77D9C5", "FFA48E", "D9BA79"

    def color(hex_):
        ctx.set_source_rgb(*(channel / 255 for channel in bytes.fromhex(hex_)))

    def rect(x, y, w, h, tone):
        color(tone)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    def draw(text, x, y, px=14, tone=grey, font="Sans", right=False, strike=False):
        if not text:
            return 0
        rows = raster.bitmap(font, px, text, strike)
        w, h = len(rows[0]), len(rows)
        stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, w)
        data = bytearray(b"".join(row.ljust(stride, b"\0") for row in rows))
        mask = c.ImageSurface.create_for_data(data, c.FORMAT_A8, w, h, stride)
        color(tone)
        ctx.mask_surface(mask, x-w if right else x, y)
        return w

    rect(0, 0, width, height, "101B22")
    rect(margin, 27, 5, 33, mint)
    draw("目标与计分面板", margin+18, 18, 29, white)
    draw("D2   /   ALPHA 1", width-margin, 20, 18, mint, right=True)
    draw("离线字样对照     ·     UI 150%     ·     每栏 375 像素", margin, 65, 15)
    draw("BUILD  25892462", width-margin, 66, 14, grey, right=True)
    for x, heading, tint in zip(lefts, ("当前配套   /   v1.5.3 + D1", "加入 D2   /   同一份译文"), (cream, mint)):
        draw(heading, x, 99, 16, tint)
        rect(x, 129, 375, 2, tint)

    for index, row in enumerate(cards):
        y = top + index*step
        lines = list(split_descriptions([row]))
        panel = row["panel"]
        suffix = {"near_limit": " · 模拟计数", "captured": " · 模拟完成"}.get(row["phase"], "")
        caption = row["scene"] + "   /   " + LABELS[panel] + suffix
        draw(caption, margin, y+3, 14, white)
        for changed, x in enumerate(lefts):
            minimum = min(gap(raster, line, 150, changed) for line in lines)
            title = f"超出 {-minimum} px" if minimum < 0 else f"余 {minimum} px"
            draw(title, x+374, y+4, 13, coral if minimum < 0 else mint, right=True)
            cy = y + 32
            rect(x, cy, 375, 64, "1D2C35")
            # The campaign icon rail is a neutral marker. Do not copy game art.
            if panel != "score":
                rect(x+84, cy+10, 1, 44, "455661")
                if panel == "primary":
                    draw("50", x+31, cy+13, 24, gold, "Bold")
                else:
                    draw("奖励", x+29, cy+20, 14, gold)
            ctx.save()
            ctx.rectangle(x, cy, 375, 64)
            ctx.clip()
            for line in lines:
                field = line["panel"]
                spec = FIELDS[field]
                font = field if changed else spec.weight
                at = x + (18 if field == "score" else 100)
                dy = {"primary": 12, "bonus": 4, "description": 25, "score": 14}[field]
                tw = draw(line["name"], at, cy+dy, pixels(spec.base, 150),
                          cream if field != "description" else "D6CBAC", font, strike=line["strike"])
                if field == "primary":
                    draw(line["suffix"], x+355, cy+17, 18, grey, "Bold", right=True)
                elif field == "score":
                    draw(line["suffix"], at+tw, cy+14, 22, grey, "Regular")
                    draw(line["value"], x+355, cy+14, 22, grey, "Regular", right=True)
            ctx.restore()
            if minimum < 0:
                rect(x+372, cy, 3, 64, coral)
    rect(margin, height-77, width-2*margin, 1, "40535C")
    draw("采用游戏字形和行宽，背景与奖励栏为示意。双行按较小余量标注。", margin, height-64)
    draw("完成与计数为合成状态。计分中的固定英文仍保留，实际窗口与可读性待实测。", margin, height-39)
    output = BytesIO()
    sheet.write_to_png(output)
    return output.getvalue()
