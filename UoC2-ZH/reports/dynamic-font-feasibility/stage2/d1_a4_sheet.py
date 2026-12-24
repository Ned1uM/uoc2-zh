"""Re-render both archives at their actual anchors. No game images in the output."""
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path

import d1_a4_select as select
import d1_paint as paint
import d1_serif as ab
import d1_serif_package as package
from d1_paint import require


# Select a real subtitle for each example. Fitting still uses all its other models.
KINDS = {11236: "ss_pzgr_42", 13806: "ger_vg_44", 15007: "ger_fsjg_42", 15830: "ger_pzgr_42",
         11865: "ger_pz_42", 11866: "ger_pz_42", 10798: "ita_arm_42", 14501: "ss_geb_42",
         13243: "ger_pz_dlc9", 16162: "ger_pzgr_dlc9", 10780: "ss_pz_43"}


def compare(rt, work, data, active, chosen):
    edition = package.A3
    info = json.loads((edition.release / "manifest.json").read_bytes())
    blob = (edition.release / info["archive"]).read_bytes()
    require(ab.sha(blob) == info["zip_sha256"], "Changed A3 archive")
    old = package.read_zip(blob, edition=edition)[edition.font]
    paths, previous = paint.isolated(rt, work, "PreviousSample", old)
    current = active[1]
    require(current["unit_type_font"] == previous["unit_type_font"] and
            current["unit_type_h"] == previous["unit_type_h"] == 48, "Unexpected subtitle change")
    outputs, samples = {}, {}
    with paint.painter(rt, paths) as before, paint.painter(rt, active[0]) as after:
        for i, s in enumerate(select.SCALES):
            rows = {}
            for n, kind in KINDS.items():
                require(kind in data.direct[n], f"Review sample type at {n}")
                desc, = data.resources[kind]["definitions"]
                unit = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / desc["source"]).read_bytes())
                color = current["unit_type_colors"][unit["faction"]]
                x = data.layouts[s]["title_anchor_after_shadow"][0]
                text = data.titles[n]
                old_rec, old_ink = before(previous["unit_font"], text, s, (x, edition.unit_h*s//100))
                at = (x, current["unit_h"]*s//100)
                rec, ink = after(current["unit_font"], text, s, at)
                plain = after(paint.without_shadow(current["unit_font"]), text, s, at)
                sub, sub_ink = after(current["unit_type_font"], desc["zh_subtitle"], s, (x, 48*s//100), color)
                expected = chosen[n][1][i]
                require(rec["ink"]["bounds"] == expected.bounds and
                        select.fingerprint(rec, ink, *plain) == expected.digest and
                        old_rec["font"] == "PreviousSample-Bold.ttf" and rec["font"] == Path(package.A4.font).name,
                        f"Sample drift at {n}/{s}")
                details = dict(kind=kind, before=old_rec["ink"]["bounds"], after=expected.bounds,
                               subtitle=sub["ink"]["bounds"], min_subtitle=expected.subtitle,
                               dy=expected.bounds[1]-old_rec["ink"]["bounds"][1])
                samples.setdefault(str(n), {})[str(s)] = details
                rows[n] = old_ink, ink, sub_ink
            outputs[f"d1-a4-{s}.png"] = board(rt, s, rows)
    return outputs, samples


def board(rt, scale, rows, *, review=False, headings=None):
    c = rt.cairo
    panel = 250*scale//100
    step = 74*scale//100
    header, width = 98, 2*panel+120
    height = header+step*len(rows)+50
    page = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    gc = c.Context(page)

    def ink(color):
        gc.set_source_rgb(*(v/255 for v in bytes.fromhex(color)))

    def fill(x, y, w, h, color):
        ink(color)
        gc.rectangle(x, y, w, h)
        gc.fill()

    with ExitStack() as stack:
        handles = {}
        draw = rt.native.renderer(rt.sdl, rt.ttf)

        def label(text, x, center, size=15, color="C6D2D8", end=False, *, centered=False):
            if size not in handles:
                handle = rt.native.open_font(rt.ttf, rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf", size)
                stack.callback(rt.ttf.TTF_CloseFont, handle)
                handles[size] = handle
            pixels = draw(handles[size], text)
            w, h = len(pixels[0]), len(pixels)
            x -= w//2 if centered else w if end else 0
            y = center - h//2
            require(0 <= x <= width-w and 0 <= y <= height-h, "Caption out of bounds")
            stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, w)
            buf = bytearray(b"".join(row.ljust(stride, b"\0") for row in pixels))
            mask = c.ImageSurface.create_for_data(buf, c.FORMAT_A8, w, h, stride)
            ink(color)
            gc.mask_surface(mask, x, y)

        fill(0, 0, width, height, "141F26")
        label("部队名称与副标题", 18, 28, 21, "F4F0EA")
        context = f"UI {scale}%" if scale != 200 else "增援悬停窗内部画布"
        label(f"离线原尺寸    /    {context}", width-20, 28, 15, "ABD6E5", True)
        fill(0, 56, width, header-56, "22313A")
        label("编号", 18, 76)
        if headings is not None:
            left, right = headings
            label(left, 80+panel//2, 76, 17, centered=True)
            label(right, 100+panel+panel//2, 76, 17, "F3CE91", centered=True)
        elif review:
            label("Alpha 4  /  v1.5.1", 80+panel//2-72, 76, 17)
            label("Alpha 5  /  v1.5.2 复核稿", 100+panel+panel//2-100, 76, 17, "F3CE91")
        else:
            label("Alpha 3", 80+panel//2-32, 76, 17)
            label("Alpha 4", 100+panel+panel//2-32, 76, 17, "F3CE91")
        for i, (n, row) in enumerate(rows.items()):
            before, after, subtitle = row[:3]
            y = header+i*step
            if not i % 2:
                fill(0, y, width, step, "1D2A32")
            label(str(n), 16, y+step//2, 14)
            for x, surface, sub in ((80, before, subtitle), (100+panel, after, row[-1])):
                fill(x, y+2, panel, step-4, "30383E")
                for image, left, top in (surface, sub):
                    gc.set_source_surface(image, x+left, y+top)
                    gc.paint()
        if headings is not None:
            note = "两列分别按对应复核稿试排，保留文字阴影。图中省略单位模型和徽章。"
        else:
            note = ("右列按复核稿试排，增强包不含译文。两列均保留阴影，省略模型和徽章。"
                    if review else "两列使用相同兵种与右对齐位置，保留文字阴影。图中省略单位模型和徽章。")
        label(note, 17, height-26, 14)
    out = BytesIO()
    page.write_to_png(out)
    return out.getvalue()
