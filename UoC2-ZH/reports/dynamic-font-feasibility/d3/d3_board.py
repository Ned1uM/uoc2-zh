"""1:1 diagnostic chart using SDL_ttf masks on a neutral background, without game artwork."""
from struct import pack
from zlib import crc32, compress
from d3_layout import layout
from d3_metrics import POPOV, LONG, TITLE, LEADER, GAP_STYLES

PAPER, DIM, TEAL, AMBER, RED = "EEF3EF", "B4C5C8", "7ADAC3", "EDC485", "FFA991"


def _png(w, h, pixels):
    def chunk(key, data):
        return pack(">I", len(data)) + key + data + pack(">I", crc32(key + data))

    stream = b"".join(b"\0" + pixels[i:i+3*w] for i in range(0, len(pixels), 3*w))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", compress(stream, 9)) + chunk(b"IEND", b""))


class Chart:
    def __init__(self, font):
        self.w, self.h = 1200, 778
        self.pixels = bytearray(bytes.fromhex("101C24") * self.w * self.h)
        self.font = font

    def rect(self, x, y, w, h, tone):
        if min(x, y, w, h) < 0 or x+w > self.w or y+h > self.h:
            raise ValueError("Chart bounds")
        line = bytes.fromhex(tone) * w
        for v in range(y, y+h):
            pos = 3*(v*self.w+x)
            self.pixels[pos:pos+len(line)] = line

    def mask(self, raster, x, y, tone, clip=None):
        w, h, alpha = raster
        color = bytes.fromhex(tone)
        l, t, dx, dy = clip or (0, 0, self.w, self.h)
        if len(alpha) != w*h or min(l, t) < 0 or l+dx > self.w or t+dy > self.h:
            raise ValueError("Raster bounds")
        for v in range(max(t, y), min(t+dy, y+h)):
            for u in range(max(l, x), min(l+dx, x+w)):
                a = alpha[(v-y)*w+u-x]
                if a:
                    i = 3*(v*self.w+u)
                    for k, ink in enumerate(color):
                        self.pixels[i+k] = (ink*a+self.pixels[i+k]*(255-a)+127)//255

    def label(self, text, x, y, size=16, tone=PAPER, right=False):
        glyphs = self.font.mask(text, size, "sans_bold")
        if not 0 <= x - glyphs[0]*right <= self.w - glyphs[0]:
            raise ValueError("Label outside chart: " + text)
        self.mask(glyphs, x-glyphs[0]*right, y, tone)

    def example(self, x, y, f, choice=None):
        # Place all four labels on the same card at actual window-relative offsets.
        rowx, rowy, rw, _ = f["rects"]["title_row"]
        if (rw, f["title_width"]) != (351, 228):
            raise ValueError("Reconsider the chart for the new title box")
        dx, dy = x+12-rowx, y+12-rowy
        self.rect(x, y, 375, 121, "1C303C")
        self.rect(dx+f["rects"][TITLE][0], y+5, 228, 76, "243B48")
        box = f["rects"]["cp_remaining"]
        self.rect(dx+box[0], dy+box[1], box[2], box[3], "101C24")
        sx, sy, sw, sh = f["separator_line"]
        self.rect(dx+sx, dy+sy, sw, sh, "52616A")
        for key in ("cp_remaining", "cp_total", TITLE, LEADER):
            text = f["paint_text"][key]
            if not text:
                continue
            ox, oy = f["ink_origins"][key]
            l, t, w, h = f["visible"][key]
            image = self.font.mask(text, f["font_px"][key])
            if key == TITLE:
                if choice is not None:
                    old, new = choice
                    if image != old or new[1] != old[1] or new[0] > 228:
                        raise ValueError("Original and selective title masks do not align")
                    image = new
                    left, _, budget, _ = f["rects"][key]
                    ox = l = left + budget - image[0]
                    w = image[0]
                width = image[0]
            color = {TITLE: "F5ECD7", LEADER: "A8BD70"}.get(key, "D3C8B2")
            self.mask(image, dx+ox, dy+oy, color, (dx+l, dy+t, w, h))
        self.label(f"名称宽 {width} px", x+16, y+89, 15, DIM)
        self.label(("左裁 " if width > 228 else "余量 ") + str(abs(width-228)) + " px",
                   x+358, y+89, 15, RED if width>228 else TEAL, True)


def board(game, font, css, rows, masks):
    chart = Chart(font)
    chart.rect(25, 24, 5, 37, TEAL)
    chart.label("司令部详情　名称与指挥点", 45, 18, 29)
    chart.label("D3  /  ALPHA 1", 1175, 24, 20, TEAL, True)
    chart.label("UI 150%　·　离线字模 1∶1　·　浅色区域为名称与将领所在的 228 px 右栏", 26, 69, 16, DIM)
    for col, (title, tone) in enumerate([("原版　20 px", AMBER), ("中文 CSS　统一 14 px", PAPER),
                                         ("整名匹配　只缩小两个长名", TEAL)]):
        x = 24 + 388*col
        chart.rect(x, 112, 375, 3, tone)
        chart.label(title, x+2, 123, 18, tone)
    for index, (scenario, title) in enumerate((("leningrad_novgorod", POPOV), ("balaton", LONG),
                                               ("leningrad_novgorod", "列宁格勒方面军"))):
        row = next(r for r in rows if r["scenario"] == scenario and not r["variant"] and r["name"] == title)
        y = 166+182*index
        chart.label(title, 25, y, 19)
        chart.label(row["scene"]+"　/　"+row["general"], 1174, y+1, 16, DIM, True)
        for col in range(3):
            f = layout(game, font, title=title, general=row["general"], cp_remaining=row["cp_remaining_text"],
                       cp_total=row["cp_total_text"], css=css if col == 1 else None,
                       styles=GAP_STYLES if col == 2 else None)
            chart.example(24+388*col, y+38, f, masks.get(title) if col==2 else None)
    chart.rect(24, 715, 1151, 1, "43565D")
    chart.label("第三栏保留原字号，单独缩小两条长名，将领行上移 4 px。图中仅展示离线排版，不含游戏背景、阴影或实机图层。", 25, 728, 15, DIM)
    return _png(chart.w, chart.h, chart.pixels)
