"""Place the ten real A2/A3 title pairs in their native 150% columns."""
from io import BytesIO

from a3_extremes import LOCKED
from a3_type import FIELDS, pixels
from d2_report import LABELS


# Order by visual task. The full names come from the archived ten-title set.
SCENES = (("primary", "leningrad_novgorod"), ("score", "lyuban_offensive"),
          ("bonus", "tallinn_cesis"), ("score", "tallinn_cesis"), ("score", "cairo"),
          ("primary", "dnieper"), ("primary", "gallop"), ("primary", "proskurov_chernovtsi"),
          ("primary", "korsun_shevchenkovsk"), ("primary", "uman_odessa"))


def examples(cases):
    seen = set()
    for field, scene in SCENES:
        row = next(r for r in cases if r["panel"] == field and r["scenario"] == scene and not r["variant"]
                   and r["phase"] == "opening" and r["difficulty"] == "easy" and (field, r["name"]) in LOCKED)
        seen.add((field, row["name"]))
        yield row
    if seen != set(LOCKED):
        raise ValueError("Comparison must show each focus title once")


def board(raster, cases, report):
    c = raster.rt.cairo
    width, height = 848, 1318
    sheet = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    ctx = c.Context(sheet)
    ivory, muted, white, green, gold = "F1E6CC", "B0BEC5", "F1F5F4", "83DFBE", "E5C089"

    def color(tone):
        ctx.set_source_rgb(*(v/255 for v in bytes.fromhex(tone)))

    def rect(x, y, w, h, tone):
        color(tone)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    def draw(text, x, y, size, tone, font="Sans", right=False):
        if not text:
            return 0
        mask = raster.bitmap(font, size, text)
        w, h = len(mask[0]), len(mask)
        stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, w)
        data = bytearray(b"".join(line.ljust(stride, b"\0") for line in mask))
        alpha = c.ImageSurface.create_for_data(data, c.FORMAT_A8, w, h, stride)
        color(tone)
        ctx.mask_surface(alpha, x-w if right else x, y)
        return w

    rect(0, 0, width, height, "101B22")
    rect(36, 26, 5, 33, green)
    draw("十个极窄标题的排版对照", 54, 17, 28, white)
    draw("D2    /    ALPHA 3", 812, 22, 18, green, right=True)
    draw("UI 150%    ·    目标与计分面板    ·    每栏 375 像素", 36, 64, 14, muted)
    draw("离线字样    /    原尺寸", 812, 64, 14, muted, right=True)
    data = report["resources"]
    geometry = report["geometry"]["scales"]["150"]
    pads = geometry["old_pad"], geometry["pad"]
    for col, x in enumerate((36, 437)):
        heading = ("Alpha 2", "Alpha 3")[col]
        info = data[("a2", "a3")[col]]
        tone = (gold, green)[col]
        rect(x, 106, 375, 66, "192931")
        rect(x, 106, 375, 3, tone)
        draw(heading, x+13, 122, 21, tone)
        draw(f'{info["count"]} 份字体    {info["raw_bytes"]/1e6:.2f} MB', x+361, 126, 16, white, right=True)
    for i, row in enumerate(examples(cases)):
        y = 184 + i*104
        field, title = row["panel"], row["name"]
        px = pixels(FIELDS[field].base, 150)
        draw(row["scene"]+"   /   "+LABELS[field], 36, y, 14, white)
        a, b = (raster.width(s, px, title) for s in ("old_"+field, field))
        draw(f"名称  {a} → {b} px", 812, y, 14, green, right=True)
        for col, x in enumerate((36, 437)):
            top = y+29
            style = "" if col else "old_"
            rect(x, top, 375, 63, "1F2D36")
            if field == "score":
                name_width = draw(title, x+18, top+14, px, ivory, style+field)
                draw(row["suffix"], x+18+name_width, top+14, 22, muted, style+"time")
                draw(row["value"], x+355, top+14, 22, muted, style+"time", right=True)
            else:
                left = x+pads[col]
                rect(left+66, top+10, 1, 43, "495762")
                if field == "primary":
                    draw("50", left+13, top+13, 24, gold, style+"primary")
                    draw(title, left+82, top+12, px, ivory, style+field)
                    draw(row["suffix"], x+373-pads[col], top+17, 18, muted, style+"turn", right=True)
                else:
                    draw("奖励", left+10, top+20, 14, gold)
                    draw(title, left+82, top+4, px, ivory, style+field)
                    draw(row["description"], left+82, top+25, 21, "D4C9AB", style+"description")
    rect(36, 1232, 776, 1, "455963")
    draw("标注只量名称。字体体积只计 D2 未压缩文件，共用字体算一次。", 36, 1242, 14, muted)
    draw("文字使用游戏原生字形与面板行宽。背景和奖励栏为示意，实际显示仍待实机确认。", 36, 1268, 14, muted)
    out = BytesIO()
    sheet.write_to_png(out)
    return out.getvalue()
