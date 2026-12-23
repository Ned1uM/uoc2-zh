"""Cairo contact sheet of native title surfaces. No resizing, model art or UI capture."""
from contextlib import ExitStack
from io import BytesIO

from d1_paint import require


def board(rt, scale, ids, plans, images, results, *, shortened=None, paired=None):
    cairo = rt.cairo
    px = 22 * scale // 100
    key = str(scale)
    face = rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf"
    label_face = rt.p.FONT_DIR / "NotoSansCJKsc-Regular.otf"
    left, inset = 92, 20
    cells = (356, 196, 276) if scale == 100 else (526, 248, 396)
    if shortened is not None:
        cells = tuple(max(width, max(results[tag][str(n)][key]["width"] for n in ids) + inset + 12)
                      for width, tag in zip(cells, ("base", "alpha1", "selected"), strict=True))
    right = [left + sum(cells[:i+1]) - inset for i in range(3)]
    width = left + sum(cells)
    header, line = 116, 81 if scale == 100 else 97
    if paired is not None:
        line = {100: 91, 150: 111, 200: 130}[scale]
    foot = header + line * len(ids)
    small_row = 52 if scale == 100 else 64
    height = foot + 153 + 3*small_row
    if shortened is not None:
        height = foot + 82
    page = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    gc = cairo.Context(page)
    ink, muted, mint = "F1F3EE", "A2B6BD", "7DE4C7"
    dim, grid, gold = "78949D", "29414B", "EAB978"

    def fill(color):
        gc.set_source_rgb(*(v / 255 for v in bytes.fromhex(color)))

    def box(x, y, w, h, color):
        fill(color)
        gc.rectangle(x, y, w, h)
        gc.fill()

    with ExitStack() as stack:
        handles = {}
        draw = rt.native.renderer(rt.sdl, rt.ttf)

        def label(text, x, center, size=15, color=muted, end=False, bold=False):
            pair = (size, bold)
            if pair not in handles:
                h = rt.native.open_font(rt.ttf, face if bold else label_face, size)
                stack.callback(rt.ttf.TTF_CloseFont, h)
                handles[pair] = h
            rows = draw(handles[pair], text)
            w, h = len(rows[0]), len(rows)
            x -= w if end else 0
            y = center - h // 2
            require(0 <= x <= width-w and 0 <= y <= height-h, "Caption out of bounds")
            stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
            buf = bytearray(b"".join(row.ljust(stride, b"\0") for row in rows))
            mask = cairo.ImageSurface.create_for_data(buf, cairo.FORMAT_A8, w, h, stride)
            fill(color)
            gc.mask_surface(mask, x, y)

        def print_title(tag, n, x, center, available):
            (ax, ay), (surface, sx, sy) = images[tag][n, scale]
            rec = results[tag][str(n)][key]
            a, b, c, d = rec["ink_bounds"]
            # Integer translation only. Use a shared alignment anchor for all three columns.
            require(rec["width"] <= available and ax-a <= available and c <= ax, "Title too wide")
            require(center+b-ay >= 0 and center+d-ay <= height, "Title outside board")
            gc.set_source_surface(surface, x-ax+sx, center-ay+sy)
            gc.paint()

        box(0, 0, width, height, "101D26")
        box(0, 0, width, 4, mint)
        label("卡塞林" if shortened is None else "D1", 21, 38, 27, ink, bold=True)
        box(120, 26, 1, 25, "46636B")
        label("部队标题对照" if shortened is None else "卡塞林五例与全库抽样", 138, 39, 18, muted)
        context = f"UI {scale}%" if scale != 200 else "增援悬停窗内部画布"
        label(f"离线原尺寸     /     {context}     /     {px} px", width-inset, 38, 17, mint, True, True)
        box(0, 74, width, header-74, "20333F")
        label("编号", 21, 95, 15, muted)
        captions = ("原版宋体", "Alpha 1   得意黑", "Alpha 2   同源宋体")
        if paired is not None:
            captions = ("原版宋体", "Alpha 2   同源宋体", "Alpha 3   同源宋体")
        for i, caption in enumerate(captions):
            label(caption, right[i], 95, 16, mint if i == 2 else ink, True, True)
        for row, n in enumerate(ids):
            y = header + row * line
            if row % 2 == 0:
                box(0, y, width, line, "162832")
            box(left+cells[0]+cells[1], y, cells[2], line, "173333" if row % 2 == 0 else "142D2F")
            label(str(n), 21, y+line//2, 15, muted)
            for i, tag in enumerate(("base", "alpha1", "selected")):
                print_title(tag, n, right[i], y + (line-22)//2, cells[i]-inset)
                value = results[tag][str(n)][key]
                note = f'{value["width"]} px'
                color = dim
                if i == 2:
                    step, half = plans.get(n, (22, False))
                    note = (f"{step}/22" if step != 22 else "原比例") + (" · 标点半宽" if half else "")
                    if paired is not None and n in paired:
                        note = "14/22 · 双行全称"
                    if shortened is not None and n in shortened:
                        note += " · 简写"
                    note += f'   /   {value["width"]} px'
                    color = mint
                elif value["left_margin"] < 0:
                    note += "   /   越左界"
                    color = gold
                label(note, right[i], y+line-19, 14, color, True)
            if row < len(ids)-1:
                box(inset, y+line-1, width-2*inset, 1, grid)

        if shortened is not None:
            box(0, foot, width, 1, "47616B")
            box(0, header+5*line, width, 2, mint)
            first = "上五行为《卡塞林》首回合。下方依次检查同名部队、兵力状态、极长专名和自动补空格。"
            second = "标题按相同右锚点原尺寸绘制，含阴影，未叠加游戏图像。简写只影响面板显示。"
            if paired is not None:
                first = "上五行为《卡塞林》首回合。下方对比专名、番号、兵力状态和自动补空格。"
                second = "标题含阴影，按相同右锚点原尺寸绘制。未叠加游戏图像。"
                if scale == 200:
                    second += "44 px 为增援悬停窗内部绘制尺寸，屏幕显示时另有缩放。"
            label(first, inset, foot+26, 15, ink)
            label(second, inset, foot+53, 14, muted)
            label("D1   /   ALPHA 3" if paired is not None else "D1   /   ALPHA 2",
                  width-inset, foot+54, 14, mint, True, True)
            stream = BytesIO()
            page.write_to_png(stream)
            return stream.getvalue()

        n = 10798
        box(0, foot, width, 1, "47616B")
        label("半人马   /   相同字号下的标点间距", inset, foot+29, 18, ink, bold=True)
        label("半宽仅调整留白，字形比例不变", width-inset, foot+29, 15, muted, True)
        box(0, foot+55, width, 36, "20333F")
        x1, x2 = (360, 628) if scale == 100 else (518, 913)
        label("比例", inset, foot+73, 15)
        for x, heading in ((x1, "原间距"), (x2, "半宽间距"), (x2+106, "节省宽度"), (width-inset, "与可选徽章的间距")):
            label(heading, x, foot+73, 15, muted, True)
        for i, size in enumerate((18, 16, 14)):
            original, compact = (("full", "selected") if size == 14 else (f"full{size}", f"half{size}"))
            full, half = (results[k][str(n)][key] for k in (original, compact))
            center = foot+91+i*small_row+small_row//2
            if i == 2:
                box(0, center-small_row//2, width, small_row, "142D2F")
            label(f"{size}/22", inset, center, 15, mint if i == 2 else muted, bold=i == 2)
            print_title(original, n, x1, center, x1-75)
            print_title(compact, n, x2, center, x2-x1-12)
            label(f'{full["width"] - half["width"]} px', x2+106, center, 15, mint, True)
            gap = half["marker_gap"]
            label(f"{gap:+d} px", width-inset, center, 15, mint if gap >= 0 else gold, True, True)
        box(inset, height-61, width-2*inset, 1, grid)
        label("负值表示半宽方案会进入可选徽章的占位范围。绿色行是本次样本选档。", inset, height-40, 14, muted)
        label("原生绘制，含阴影。各列按右锚点对齐，保留越界文字。未叠加模型。", inset, height-19, 14, muted)
        label("D1   /   A+B", width-inset, height-22, 14, muted, True, True)
    stream = BytesIO()
    page.write_to_png(stream)
    return stream.getvalue()
