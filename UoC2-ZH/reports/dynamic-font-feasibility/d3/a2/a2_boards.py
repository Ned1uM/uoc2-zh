"""One device pixel per output pixel. Plain annotation backgrounds, no screenshots."""
from dataclasses import asdict
from hashlib import sha256
from statistics import median

import a2_raster as raster
import a2_geometry as geo
import d3_board
import d3_carriers
import d3_layout
from d3_metrics import TITLE, LEADER, LONG, POPOV

PAPER, MUTE, GREEN, GOLD, CORAL = "F0F4F0", "ABBEC4", "77DEBF", "F3C889", "F7AC98"
BG, CELL, CARD, HAIR = "101C24", "1B2D38", "223946", "36505A"


class Board(d3_board.Chart):
    def __init__(self, font, w, h, heading, caption):
        self.w, self.h, self.font = w, h, font
        self.pixels = bytearray(bytes.fromhex(BG) * w * h)
        self.rect(28, 26, 5, 33, GREEN)
        self.label(heading, 48, 17, 29)
        self.label("D3  /  ALPHA 2", w-28, 24, 20, GREEN, True)
        self.label(caption, 29, 68, 16, MUTE)

    def finish(self):
        return d3_board._png(self.w, self.h, self.pixels)

    def composite(self, pixels, ox, oy, clip):
        """Place Cairo premultiplied BGRA in the SDL sprite's clipped rectangle."""
        w, h, raw = pixels
        x, y, dx, dy = clip
        if min(x, y) < 0 or x+dx > self.w or y+dy > self.h or len(raw) != 4*w*h:
            raise ValueError("Out of board bounds")
        for v in range(max(y, oy), min(y+dy, oy+h)):
            for u in range(max(x, ox), min(x+dx, ox+w)):
                i = 4*((v-oy)*w+u-ox)
                b, g, r, a = raw[i:i+4]
                if a:
                    p = 3*(v*self.w+u)
                    for k, value in enumerate((r, g, b)):
                        self.pixels[p+k] = value + (self.pixels[p+k]*(255-a)+127)//255

    def header(self, game, x, y, frame, mask=None, state=None, title_only=False):
        """Render the actual clipped labels, then the divider in front of them."""
        row = frame["rects"][TITLE if title_only else "title_row"]
        dx, dy = x-row[0], y-row[1]
        if title_only:
            keys = (TITLE,)
        else:
            self.rect(x-12, y-11, 375, 96, CELL)
            self.rect(dx+frame["rects"]["cp_remaining"][0], y, 58, 57, "152631")
            keys = ("cp_remaining", "cp_total", TITLE, LEADER, "separator_h")
        for key in keys:
            layer = geo.paint(game, self.font, 150, frame, key, mask if key == TITLE else None, state)
            if not layer[0]:
                continue
            if key == "separator_h":
                left, top, w, h = frame["rects"][key]
                origin = left, top
            else:
                left, top, w, h = frame["visible"][key]
                origin = frame["sprites"][key][:2]
            self.composite(layer, dx+origin[0], dy+origin[1], (dx+left, dy+top, w, h))


def comparison(game, font, rows, masks, data):
    chart = Board(font, 1180, 1008, "司令部详情　｜　同一栏宽下的完整名称",
                  "UI 150%　·　原尺寸离线合成　·　名称栏 228 px　·　保留设计字号 20、将领行与指挥点")
    examples = [
        (POPOV, "leningrad_novgorod", "原反馈 · 波波夫", None),
        (LONG, "balaton", "最长标题", None),
        ("列宁格勒方面军", "leningrad_novgorod", "常规标题 · 逐像素相同", None),
        ("罗马尼亚第4集团军", "disaster_on_the_volga", "长将领姓名仍左裁 10 px", None),
        ("摩洛哥驻军司令部", "tutorial_94", "无将领 · 保留空行", None),
        (POPOV, "leningrad_novgorod", "压制 · 合成 1/1", "suppressed"),
        (POPOV, "kurland_pocket", "补给不足 · 合成 0/-", "brass"),
    ]
    for x, label, tone in ((28, "场景与取值", PAPER), (354, "增强 v1.1.0　·　原布局", GOLD),
                           (759, "D3 Alpha 2　·　整名匹配", GREEN)):
        chart.rect(x, 112, 297 if x == 28 else 375, 2, tone)
        chart.label(label, x, 123, 18, tone)
    new = geo._Sizes(font, 150, masks)
    for idx, (name, scenario, note, state) in enumerate(examples):
        row = next(r for r in rows if r["name"] == name and r["scenario"] == scenario and not r["variant"])
        y = 177 + 110*idx
        chart.label(name, 28, y-6, 18)
        chart.label(row["scene"], 28, y+22, 15, MUTE)
        chart.label(note, 28, y+51, 15, CORAL if idx == 3 else GREEN)
        rem, total = {None: (row["cp_remaining_text"], row["cp_total_text"]),
                      "suppressed": ("1", "/1"), "brass": ("0", "/-")}[state]
        for x, face in ((366, font), (771, new)):
            frame = d3_layout.layout(game, face, 150, title=name, general=row["general"],
                                     cp_remaining=rem, cp_total=total)
            if frame["sprites"][TITLE][2] != data[150][name]["width" if face is new else "original_width"]:
                raise ValueError("Chart did not use the measured title")
            chart.header(game, x, y, frame, masks[150, name] if face is new else None, state)
        chart.rect(28, y+91, 297, 1, HAIR)
    chart.rect(28, 948, 1106, 1, HAIR)
    chart.label("字模、阴影与分隔线按窗口坐标合成，背景为示意。将领姓名下沿仍可能被分隔线遮住。末两行演示不同补给与选中状态。", 28, 961, 15, MUTE)
    return chart.finish()


def all_titles(game, font, masks, data, targets):
    chart = Board(font, 1276, 1658, "全部 35 种超宽司令部标题",
                  "UI 150%　·　原尺寸离线字模　·　每组左侧为原布局，右侧为 Alpha 2　·　按原宽度降序排列")
    new = geo._Sizes(font, 150, masks)
    names = sorted(targets, key=lambda t: (-targets[t], t))
    for col in range(2):
        x = 28 + 620*col
        for off, label, color in ((0, "序号", MUTE), (54, "原布局　/　左端裁切", GOLD),
                                  (296, "整名匹配　/　完整显示", GREEN), (541, "墨高", MUTE)):
            chart.label(label, x+off, 112, 15, color)
        for j, title in enumerate(names[col*18:col*18+18]):
            y = 149 + 81*j
            chart.label(f"{col*18+j+1:02}", x+2, y+6, 19, MUTE)
            for off, face in ((54, font), (296, new)):
                chart.rect(x+off, y, 228, 44, CELL if face is font else CARD)
                frame = d3_layout.layout(game, face, 150, title=title)
                mask = None if face is font else masks[150, title]
                chart.header(game, x+off, y, frame, mask, title_only=True)
            row = data[150][title]
            chart.label(f"{row['original_width']} → {row['width']} px", x+54, y+46, 14, MUTE)
            chart.label(f"栏内余 {row['spare']} px", x+296, y+46, 14, GREEN)
            chart.label(str(row["current"]["ink_height"]), x+544, y+6, 19, GREEN)
            chart.rect(x, y+72, 585, 1, HAIR)
    chart.label("每个标题框宽 228 px，墨高单位为像素。所有样本共对应 164 条出场记录，含变体与双方阵营。", 28, 1613, 15, MUTE)
    return chart.finish()


def _trial_stats(mask):
    """Column gaps across the whole title, not segmentations of individual Han glyphs."""
    values = raster._stats(mask)
    strong = [max(column) >= 128 for column in zip(*mask, strict=True)]
    blanks = [len(run) for run in bytes(strong).strip(b"\0").split(b"\1") if run]
    return values | dict(internal_blank_runs=len(blanks), median_blank_width=median(blanks) if blanks else 0)


def trials(game, font, source, masks, ref):
    """Use the original Alpha 1 GSUBs and three one-variable controls for the two extremes."""
    import a2_font as face
    names = (LONG, POPOV)
    options = {
        "uniform": (face._Design(550, 550, 550), face._Design(710, 710, 710)),
        "tall": (face._Design(555, 555, 750), face._Design(710, 710, 840)),
        "taller": (face._Design(555, 515, 800), face._Design(710, 670, 890)),
    }
    choices = {title: [pair[i] for pair in options.values()] for i, title in enumerate(names)}
    outlines, runs, variants = face._expand(source, choices)
    drawn = {"original": {n: raster._stock(font, n, 30) for n in names},
             "alpha2": {n: masks[150, n] for n in names}}
    with raster.renderer(game) as (sdl, ttf, draw):
        def read(blob):
            with raster.native.font_handle(sdl, ttf, blob, 30) as opened:
                return {n: raster.native.measured(ttf, draw, opened, n) for n in names}
        first = d3_carriers._add_rules(source)
        archived = ref["carriers"]["replacement_experiment"]
        if sha256(first).hexdigest() != archived["replacement_sha256"]:
            raise ValueError("Two-rule comparison does not reproduce Alpha 1")
        drawn["alpha1"] = read(first)
        for key, pair in options.items():
            designs = dict(zip(names, pair, strict=True))
            drawn[key] = read(face._compile(outlines, runs, variants, designs))
    chart = Board(font, 1216, 849, "字面与字距　｜　两条极长名称的取舍",
                  "UI 150%　·　SDL_ttf 原尺寸字模　·　右对齐　·　浅色区域宽 228 px，首行保留完整原字模以示超宽部分")
    columns = (686, 1166)
    for x, n in zip(columns, names):
        chart.label(n, x, 112, 19, PAPER, True)
    captions = [
        ("original", "原始字模", "设计字号 20"),
        ("alpha1", "Alpha 1", "两条整名等比缩小"),
        ("uniform", "等比放大", "尽量用足栏宽"),
        ("tall", "增加字面高度", "保留原字宽与步进的比例"),
        ("taller", "更高的窄体", "同下方字距，纵向多 5 个百分点"),
        ("alpha2", "Alpha 2　选用", "收窄字面，增加字间留白"),
    ]
    report = {}
    for i, (key, label, note) in enumerate(captions):
        y = 166 + i*103
        accent = GREEN if key == "alpha2" else GOLD if key in ("alpha1", "original") else PAPER
        chart.rect(29, y-10, 1157, 1, HAIR)
        chart.label(label, 30, y-1, 20, accent)
        chart.label(note, 30, y+35, 15, MUTE)
        report[key] = {}
        for j, (x, title) in enumerate(zip(columns, names)):
            mask = drawn[key][title]
            info = _trial_stats(mask)
            if key in options:
                info["per_mille"] = asdict(options[key][j])
            report[key][title] = info
            w = info["width"]
            chart.rect(x-228, y, 228, 44, CARD)
            chart.rect(x-229, y, 1, 44, GREEN if key == "alpha2" else HAIR)
            chart.mask((w, len(mask), b"".join(mask)), x-w, y, "F4EBD7")
            detail = (f"宽 {w}　·　墨高 {info['ink_height']}　·　"
                      f"内部空列带中位宽 {info['median_blank_width']:g} px")
            chart.label(detail, x, y+51, 15, accent, True)
            if key == "alpha1":
                old = archived["sizes"]["30"]["titles"][title]["selective"]
                if old["pixels_sha256"] != info["sha256"]:
                    raise ValueError("Alpha 1 control differs from its frozen image")
            if key == "alpha2" and (w > 228 or info["ink_height"] <= report["alpha1"][title]["ink_height"]):
                raise ValueError("The two extreme titles must be complete and taller")
    chart.rect(29, 778, 1157, 1, HAIR)
    chart.label("墨高按非零像素计算。空列带只统计字模内部连续的空列，阈值为不透明度 128，包含字内空隙。均为离线测量。", 29, 796, 15, MUTE)
    return chart.finish(), report
