"""Compare native-size UI 150% header and score masks. No window or game state."""
from io import BytesIO

import a4_strike
from a4_nord import SCORE as TALLINN


# The two presenters share their header origin, baseline and size switch.
# These three v1.5.3 titles have no spaces and each occupies one line.
HEADERS = ("proskurov_chernovtsi", "korsun_shevchenkovsk", "tallinn_cesis")
SCORES = (("tallinn_cesis", TALLINN, "opening"),
          ("tallinn_cesis", TALLINN, "captured"),
          ("lyuban_offensive", "克拉斯诺格瓦尔杰伊斯克", "opening"))
NAME, TURN, POINTS = "F4E6C9", "9ACDE9", "F1C784"


def examples(rows):
    """Use the same difficulty before and after completion. Never synthesize a strike."""
    titles = {key: set() for key in HEADERS}
    scores = {key: [] for key in SCORES}
    for row in rows:
        if row["panel"] != "score" or row["variant"] or row["difficulty"] != "classic":
            continue
        if row["scenario"] in titles:
            titles[row["scenario"]].add(row["scene"])
        key = row["scenario"], row["name"], row["phase"]
        if key in scores:
            scores[key].append(row)
    if any(len(items) != 1 for items in (*titles.values(), *scores.values())):
        raise ValueError("Missing or ambiguous comparison sample")
    selected = [items[0] for items in scores.values()]
    if ([row["strike"] for row in selected] != [False, True, False]
            or any(row["strike_value"] or row["strike_suffix"] for row in selected)
            or selected[0]["suffix"] or selected[1]["suffix"] or not selected[2]["suffix"]):
        raise ValueError("Score comparison states differ")
    return [next(iter(names)) for names in titles.values()], selected


def header_mask(raster, style, title, threshold):
    px = 37 if raster.width(style, 37, title) < threshold else 27
    return px, raster.bitmap(style, px, title)


def score_runs(raster, row, bounds, prefix):
    """Place the deadline after the name advance and anchor the value at the right."""
    def run(field, text, strike):
        return a4_strike._render(raster, field, prefix+field, 150, row[text], row[strike])

    left, right = bounds
    width, top, _, name = run("score", "name", "strike")
    size, value_y, _, value = run("time", "value", "strike_value")
    runs = [(left, top, name, NAME)]
    end = left + width
    if row["suffix"]:
        advance, suffix_y, _, suffix = run("time", "suffix", "strike_suffix")
        runs.append((end, suffix_y, suffix, TURN))
        end += advance
    start = right - size
    if end > start:
        raise ValueError("Comparison score overlaps its value")
    return runs + [(start, value_y, value, POINTS)]


def board(raster, rows, report):
    titles, scores = examples(rows)
    geometry = report["geometry"]["scales"]["150"]
    frame = report["headers"]["scales"]["150"]["frame"]
    bounds = geometry["score"]["old_x"], geometry["score_x"]
    span, bar = frame["content_width"], frame["titlebar"]
    if (geometry["body_width"], span, bar) != (375, 375, 105):
        raise ValueError("Board requires the original UI 150% geometry")
    width, height, columns = 870, 1060, (36, 459)
    c = raster.rt.cairo
    sheet = c.ImageSurface(c.FORMAT_ARGB32, width, height)
    ctx = c.Context(sheet)
    white, muted, mint, amber = "F1F5F4", "B3C2C8", "85E1C0", "E8BF85"

    def color(tone):
        ctx.set_source_rgb(*(v/255 for v in bytes.fromhex(tone)))

    def rect(x, y, w, h, tone):
        color(tone)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    def paint(mask, x, y, tone):
        # Preserve all pixels, including the old header beyond the right border.
        w, h = len(mask[0]), len(mask)
        if x < 0 or x+w > width or y < 0 or y+h > height:
            raise ValueError("Text outside the comparison canvas")
        stride = c.ImageSurface.format_stride_for_width(c.FORMAT_A8, w)
        data = bytearray(b"".join(line.ljust(stride, b"\0") for line in mask))
        alpha = c.ImageSurface.create_for_data(data, c.FORMAT_A8, w, h, stride)
        color(tone)
        ctx.mask_surface(alpha, x, y)

    def label(text, x, y, px=15, tone=white, right=False):
        mask = raster.bitmap("Sans", px, text)
        paint(mask, x-len(mask[0]) if right else x, y, tone)

    def baseline(mask, style, px, x, y, tone):
        ascent = raster.rt.ttf.TTF_FontAscent(raster._font(style, px, False))
        paint(mask, x, y-ascent, tone)

    def metric(old, new, y, field):
        a, b = len(old[0]), len(new[0])
        if old == new:
            label(f"{field}字形不变    {a} px", 834, y, 15, muted, right=True)
        else:
            label(f"{field}    {a} → {b} px", 834, y, 15, mint, right=True)

    rect(0, 0, width, height, "101B22")
    rect(36, 26, 5, 32, mint)
    label("战役页眉与计分行", 55, 16, 29)
    label("D2    /    ALPHA 4", 834, 22, 19, mint, right=True)
    label("UI 150%    ·    离线字模对照    ·    1:1 原尺寸", 36, 65, 15, muted)
    label("每栏 375 像素", 834, 65, 15, muted, right=True)
    for i, x in enumerate(columns):
        tone = (amber, mint)[i]
        rect(x, 106, span, 55, "192931")
        rect(x, 106, span, 3, tone)
        label(("Alpha 3    /    调整前", "Alpha 4    /    调整后")[i], x+14, 117, 20, tone)
        left, right = bounds[i]
        label(f"计分区  {right-left} px", x+span-14, 122, 15, white, right=True)

    for i, title in enumerate(titles):
        top = 211 + i*151
        styles = ("Bold", "header")
        (px, old), (current, new) = [header_mask(raster, s, title, frame["wrap_threshold"]) for s in styles]
        expected_change = i == 0
        if px != current or (old != new) != expected_change:
            raise ValueError("Unexpected header size switch or changed control")
        caption = ("超长页眉", "长页眉", "常规页眉")[i]
        label(f"{caption}    /    {px} px", 36, top-31)
        metric(old, new, top-31, "标题")
        for col, x in enumerate(columns):
            mask = (old, new)[col]
            rect(x, top, span, bar, "1F2E37")
            overflow = len(mask[0]) - frame["inner_budget"]
            if overflow > 0:
                if col or overflow > columns[1]-columns[0]-span:
                    raise ValueError("Unexpected header overflow")
                edge = x+span-frame["border"]
                rect(edge, top, overflow, bar, "653A3B")
                rect(edge, top, frame["border"], bar, "F2A188")
            baseline(mask, styles[col], px, x+frame["x"], top+frame["y"], NAME)
            # v1.5.3 id_sheet_objectives / id_sheet_score_sheet.
            sub = ("old_primary", "primary")[col] if i == 0 else "Bold"
            text = "目标" if i == 0 else "分数页"
            baseline(raster.bitmap(sub, 18, text), sub, 18, x+33, top+87, muted)

    rect(36, 640, 798, 1, "405560")
    label("计分区", 36, 653, 19)
    for x, text, tone in ((603, "名称", NAME), (685, "时限", TURN), (767, "分值", POINTS)):
        rect(x, 663, 11, 11, tone)
        label(text, x+18, 656, 15, tone)
    for i, row in enumerate(scores):
        top = 727 + i*94
        kind = ("开局", "模拟完成，仅名称划线", "开局，双位数时限")[i]
        label(row["scene"]+"    /    "+kind, 36, top-29)
        runs = [score_runs(raster, row, bounds[col], prefix)
                for col, prefix in enumerate(("old_", ""))]
        if row["strike"]:
            # The full-width deletion bar spans the complete name mask.
            gaps = [line[-1][0] - line[0][0] - len(line[0][2][0]) for line in runs]
            label(f"分值前余量    {gaps[0]} → {gaps[1]} px", 834, top-29, 15, mint, right=True)
        else:
            metric(runs[0][0][2], runs[1][0][2], top-29, "名称")
        for x, line in zip(columns, runs):
            rect(x, top, span, 54, "1F2E37")
            # The native 15 px alignment box starts 20 px into this swatch.
            for start, y, mask, tone in line:
                paint(mask, x+start, top+20+y, tone)

    rect(36, 987, 798, 1, "405560")
    label("红底标出旧页眉越过右边框的部分。计分时限紧跟名称，分值靠右对齐。", 36, 996, 14, muted)
    label("背景与配色为示意。完成状态仅模拟排版，非实机截图。", 36, 1021, 14, muted)
    stream = BytesIO()
    sheet.write_to_png(stream)
    return stream.getvalue()
