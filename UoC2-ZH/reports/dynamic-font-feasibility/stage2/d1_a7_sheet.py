"""Original-size CPU rasters with measured model occupancy, without game artwork."""
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path

import d1_a4_select as vertical
import d1_clearance as gap
import d1_paint as paint
import d1_serif as serif
import d1_serif_package as package
from d1_paint import require


REFERENCE = (14335, 12549, 13258, 11236)
CHANGED = (13556, 11914, 12455, 13165, 16642, 16645, 14706, 12348, 13928, 12869, 13864)
PREFERRED_KIND = {12549: "ss_pz_dlc8", 13258: "ss_pz_dlc8", 11236: "ss_pzgr_42"}


def samples(data, editions, decisions):
    before, after = editions[-2:]
    chosen, compounds, *_ = decisions
    changed = {n for n, row in after.items() if row["title"] != before[n]["title"]}
    new_doubles = [n for n in changed if after[n]["test_n"] in compounds]
    long_new = max(new_doubles, key=lambda n: (len(after[n]["title"]), -n), default=None)
    members = dict.fromkeys((*REFERENCE, *(n for n in CHANGED if n in changed),
                             *((long_new,) if long_new is not None else ())))
    records = {}
    for n in members:
        row = after[n]
        test_n = row["test_n"]
        evidenced = set(row["direct"]) | set(row["conditional"])
        require(evidenced and row["title"] == data.titles[test_n], f"Missing sample context {n}")
        worst = chosen[test_n][1][vertical.SCALES.index(150)].kind
        kind = PREFERRED_KIND.get(n, worst)
        records[n] = test_n, (kind if kind in evidenced else sorted(evidenced)[0])
    return records


def coarse_model(rows, width, height, cell):
    """Aggregate the measured alpha mask into a non-pictorial 2-D occupancy grid."""
    result = []
    for y in range(0, height, cell):
        merged = 0
        for k in range(y, min(height, y+cell)):
            merged |= rows.get(k, 0)
        if not merged:
            continue
        for x in range(0, width, cell):
            if merged & (((1 << cell)-1) << x):
                result.append((x, y))
    return result


def board(rt, data, scale, cards):
    c = rt.cairo
    layout = data.layouts[scale]
    w, full_height = (v-2*layout["shadow"] for v in layout["window_size"])
    border = layout["border"]
    art_bottom = max(max(data.strong[case["kind"], scale], default=0) for _, case, *_ in cards)
    text_bottom = max(case["subtitle_bounds"][3] for _, case, *_ in cards)
    h = min(full_height, max(art_bottom, text_bottom) + 20)
    cell = 8 if scale == 150 else 10
    margin, inset, spaced, header, footer = 20, 14, 18, 104, 58
    step = h + 66
    width = 2*w + 2*margin + spaced
    height = header + step*len(cards) + footer
    image = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    context = c.Context(image)

    def color(tone):
        context.set_source_rgb(*(v / 255 for v in bytes.fromhex(tone)))

    def rect(x, y, rw, rh, tone):
        color(tone)
        context.rectangle(x, y, rw, rh)
        context.fill()

    with ExitStack() as resources:
        handles = {}
        renderer = rt.native.renderer(rt.sdl, rt.ttf)

        def label(text, x, y, size=14, tone="C5D3D8"):
            if size not in handles:
                path = rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf"
                handle = rt.native.open_font(rt.ttf, path, size)
                resources.callback(rt.ttf.TTF_CloseFont, handle)
                handles[size] = handle
            pixels = renderer(handles[size], text)
            tw, th = len(pixels[0]), len(pixels)
            require(x+tw <= width and y+th <= height, f"Board caption overflows: {text}")
            stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, tw)
            raw = bytearray(b"".join(row.ljust(stride, b"\0") for row in pixels))
            mask = c.ImageSurface.create_for_data(raw, c.FORMAT_A8, tw, th, stride)
            color(tone)
            context.mask_surface(mask, x, y)

        rect(0, 0, width, height, "111B24")
        title = "部队信息框  |  UI 150%" if scale == 150 else "增援悬停窗  |  44 px 内部绘制"
        label(title, margin, 13, 24, "F3F4EF")
        label("原尺寸标题及模型区 · 两栏使用相同候选译文", margin, 48, 15)
        label("基础包单装", margin, 78, 15)
        label("联装 D1 Alpha 7", margin+w+spaced, 78, 15, "F1CD91")
        for i, (n, details, before, after, subtitle) in enumerate(cards):
            top = header + step*i
            kind = details["kind"]
            rect(margin, top, width-2*margin, 24, "20313E")
            label(f'{n}  ·  {kind}  ·  {details["design"]}', margin+9, top+2, 13)
            for col, surfaces in enumerate(((before, subtitle), (after, subtitle))):
                x, y = margin + col*(w+spaced), top+25
                rect(x, y, w, h, "52707D")
                shown_border = border if h == full_height else 0
                rect(x+border, y+border, w-2*border, h-border-shown_border, "263943")
                context.save()
                context.rectangle(x+border, y+border, w-2*border, h-border-shown_border)
                context.clip()
                for gx, gy in coarse_model(data.strong[kind, scale], w, h, cell):
                    rect(x+gx, y+gy, cell-1, cell-1, "315A60")
                markers = data.markers[scale]
                for gy in range(border, min(h-shown_border, max(markers, default=-1)+1)):
                    end = markers.get(gy, border-1)
                    if end >= border:
                        rect(x+border, y+gy, end-border+1, 1, "645239")
                for source, left, first in surfaces:
                    context.set_source_surface(source, x+left, y+first)
                    context.paint()
                context.restore()
                bounds = details["before_bounds"] if col == 0 else details["bounds"]
                caption = f"白字上沿 {bounds[1]} px    左沿 {bounds[0]} px"
                tone = "C5D3D8"
                if col:
                    caption += f'    模型交叠 {details["model_hits"]}/{details["model_pixels"]} px'
                elif bounds[0] < border:
                    caption += "    超出左框"
                    tone = "F2A790"
                label(caption, x+inset, y+h+9, 13, tone)
        label("青色格为模型高不透明度像素的占位，棕色为徽章最大包络。", margin, height-footer+8, 14)
        note = ("离线相对位置及边界，面部与武器仍需实机判断。" if scale == 150 else
                "离线内部画布。实机最终窗口位置、裁切和点击区待验。")
        label(note, margin, height-footer+29, 14)
    png = BytesIO()
    image.write_to_png(png)
    return png.getvalue()


def compare(rt, work, data, active, chosen, *, records, subtitles, compounds):
    stock, original = paint.isolated(rt, work)
    unit = active[1]
    require(unit["unit_type_font"] == original["unit_type_font"] and unit["unit_type_h"] == original["unit_type_h"],
            "Subtitle style differs in comparison")
    outputs, summary = {}, {}
    with paint.painter(rt, stock) as before, paint.painter(rt, active[0]) as after:
        for scale in (150, 200):
            index = vertical.SCALES.index(scale)
            x = data.layouts[scale]["title_anchor_after_shadow"][0]
            cards = []
            for n, (test_n, kind) in records.items():
                text = data.titles[test_n]
                if scale == 200 and n not in (*REFERENCE[2:], 12869, 13864) and test_n not in compounds:
                    continue
                previous, left = before(original["unit_font"], text, scale,
                                        (x, original["unit_h"]*scale//100))
                at = (x, unit["unit_h"]*scale//100)
                current, right = after(unit["unit_font"], text, scale, at)
                body, plain = after(paint.without_shadow(unit["unit_font"]), text, scale, at)
                expected = chosen[test_n][1][index]
                require(current["ink"]["bounds"] == expected.bounds
                        and vertical.fingerprint(current, right, body, plain) == expected.digest
                        and previous["font"] == serif.FONT and current["font"] == Path(package.A7.font).name
                        and not previous["missing"] and not current["missing"],
                        f"Sample differs from measurement at {n}/{scale}")
                definition, = data.resources[kind]["definitions"]
                desc = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / definition["source"]).read_bytes())
                color = unit["unit_type_colors"][desc["faction"]]
                blue = subtitles[kind][-1]
                sub, third = after(unit["unit_type_font"], blue, scale,
                                   (x, unit["unit_type_h"]*scale//100), color)
                require(not sub["missing"], f"Missing blue text at {n}/{scale}")
                rows = data.strong[kind, scale]
                hits = sum((rows.get(y, 0) & sum(1 << x for x in xs if x >= 0)).bit_count()
                           for y, xs in gap.mask(plain, 128).items())
                tier = chosen[test_n][0][0]
                case = dict(kind=kind, test_n=test_n, title=text, subtitle=blue,
                            design=f"{'双行' if test_n in compounds else '单行'} {tier}/22",
                            bounds=expected.bounds, before_bounds=previous["ink"]["bounds"],
                            subtitle_bounds=sub["ink"]["bounds"], model_hits=hits,
                            model_pixels=data.areas[kind, scale], subtitle_gap=expected.subtitle,
                            marker_gap=expected.marker, frame_gap=expected.margin)
                summary.setdefault(str(n), {})[str(scale)] = case
                cards.append((n, case, left, right, third))
            require(cards, f"No representative samples available for {scale}")
            outputs[f"d1-a7-{'reinforcement' if scale == 200 else scale}.png"] = board(rt, data, scale, cards)
    return outputs, summary
