"""Actual 1:1 title rasters on a neutral background. No game art or UI capture."""
from io import BytesIO
import d1_profiles as p
from d1_paint import require


def samples(rt, paths, unit, inputs, ids):
    """Capture the real prefixed, right-anchored paint output, including shadows."""
    output = {}
    with p.paint.painter(rt, paths) as render:
        for n in ids:
            data = []
            for scale in p.gap.SCALES:
                x = inputs.layouts[scale]["title_anchor_after_shadow"][0]
                point = (x, p.pos.anchor_for(unit["unit_h"], scale))
                record, canvas = render(unit["unit_font"], inputs.titles[n], scale, point)
                data.append((record, p.profile(canvas)))
                output[n, scale] = (point, canvas)
            output[n] = dict(gaps=p.margins_for(inputs, data, p.types_for(inputs, n)),
                             signature=p.signature(data))
    return output


def board(rt, source, ids, before, after, index, *, labels=("调整前", "合并后")):
    import d1_context as ctx
    cairo = rt.cairo
    scale = p.gap.SCALES[index]
    px = 22 * scale // 100
    threshold = p.pos.MARGIN[index]
    side = 86
    spread = 248 if px == 22 else 368
    column = spread + 85
    line = 52 if px == 22 else 66
    top = 99
    width, height = side + 2*column + 14, top + line*len(ids) + 51
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    pen = cairo.Context(surface)
    fg, dim = (0.95, 0.966, 0.97), (0.70, 0.77, 0.80)
    green, amber = (0.39, 0.90, 0.75), (1, 0.72, 0.43)

    def box(x, y, w, h, color):
        pen.set_source_rgb(*color)
        pen.rectangle(x, y, w, h)
        pen.fill()

    sdl, ttf = ctx.bind_game(rt.p.GAME)
    raster = ctx.renderer(sdl, ttf)
    with ctx.font_handle(sdl, ttf, source, 18) as normal, ctx.font_handle(sdl, ttf, source, 24) as large:
        def label(value, x, y, color=dim, face=normal, right=False):
            mask = raster(face, value)
            w, h = len(mask[0]), len(mask)
            x -= w if right else 0
            require(0 <= x <= width-w and 0 <= y <= height-h, "Label outside preview")
            stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
            raw = bytearray(b"".join(row.ljust(stride, b"\0") for row in mask))
            alpha = cairo.ImageSurface.create_for_data(raw, cairo.FORMAT_A8, w, h, stride)
            pen.set_source_rgb(*color)
            pen.mask_surface(alpha, x, y)

        box(0, 0, width, height, (0.059, 0.098, 0.136))
        box(20, 21, 4, 22, green)
        label("部队标题   /   人物间距", 34, 15, fg, large)
        label(f"离线原像素     {scale}%     {px} px", width-22, 19, green, right=True)
        box(0, 59, width, 40, (0.13, 0.20, 0.24))
        label("编号", 20, 67)
        for col, name in enumerate(labels):
            x = side + col*column + spread
            label(name, x, 67, fg, right=True)
            label("间距", x+65, 67, right=True)
        for row, n in enumerate(ids):
            y = top + row*line
            if row % 2 == 0:
                box(0, y, width, line, (0.087, 0.139, 0.18))
            label(str(n), 20, y+line//2-11)
            for col, images in enumerate((before, after)):
                x = side + col*column + spread
                (ax, ay), (image, left, upper) = images[n, scale]
                gap = images[n]["gaps"][index][0]
                require(images[n]["signature"][index][0] <= spread, "Preview needs more width")
                box(x+8, y+10, 1, line-20, (0.25, 0.32, 0.36))
                pen.set_source_surface(image, x-ax+left, y+line//2-ay+upper)
                pen.paint()
                label(str(gap), x+65, y+line//2-11, green if gap >= threshold else amber, right=True)
        label(f"单位为像素，含文字阴影。绿色达到 {threshold} px 余量，负值表示占位范围相交。", 20, height-37)

    data = BytesIO()
    surface.write_to_png(data)
    return data.getvalue()
