"""D2 Alpha 1. Measure independent text runs on the pinned SDL_ttf renderer."""
from contextlib import ExitStack
import ctypes as ct
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256


@dataclass(frozen=True)
class Field:
    family: str
    style: str
    base: int
    weight: str = "Bold"

    @property
    def filename(self):
        return self.family + "-" + self.weight + ".ttf"


FIELDS = {
    "primary": Field("UoC2D2Obj1", "objective_font", 16),
    "bonus": Field("UoC2D2Bonus1", "bonus_name_font", 14),
    "description": Field("UoC2D2Desc1", "bonus_description_font", 14, "Regular"),
    "score": Field("UoC2D2Score1", "objective_font", 15),
}
SCALES = (150, 100, 200)


def pixels(dim, scale):
    return dim * scale // 100


def budget(panel, scale):
    # 250 px #content. Deduct both borders and side padding, then campaign icon rail.
    row = pixels(250, scale) - 2 * (pixels(1, scale) + pixels(12, scale))
    return row if panel == "score" else row - pixels(55, scale)


def reserve(panel, scale):
    # The score's 15 px face rounds down to 22 px at 150%. Leave room for
    # the same single design at integer 15 and 30 px, including the value.
    return pixels({"primary": 4, "score": 8}.get(panel, 2), scale)


class Raster:
    def __init__(self, rt, font_files):
        self.rt = rt
        self.files = font_files
        self._stack = ExitStack()
        self._handles = {}
        self._render = rt.native.renderer(rt.sdl, rt.ttf)
        self.width = lru_cache(None)(self._width)
        self.bitmap = lru_cache(512)(self._bitmap)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.width.cache_clear()
        self.bitmap.cache_clear()
        self._stack.close()
        self._handles.clear()

    def _font(self, style, px, strike):
        key = style, px, strike
        if key not in self._handles:
            ttf = self.rt.ttf
            h = self.rt.native.open_font(ttf, self.files[style], px)
            self._stack.callback(ttf.TTF_CloseFont, h)
            if strike:
                ttf.TTF_SetFontStyle(h, 8)  # TTF_STYLE_STRIKETHROUGH
            self._handles[key] = h
        return self._handles[key]

    def _width(self, style, px, text, strike=False):
        if not text:
            return 0
        ttf = self.rt.ttf
        handle = self._font(style, px, strike)
        x, y = ct.c_int(), ct.c_int()
        rc = ttf.TTF_SizeUTF8(handle, text.encode("utf8"), ct.byref(x), ct.byref(y))
        if rc or x.value <= 0:
            raise ValueError(f"SDL_ttf could not measure {style} at {px} px: {text!r}")
        return x.value

    def _bitmap(self, style, px, text, strike=False):
        # No resampling, stretching, or synthetic string ellipsis in this test.
        data = self._render(self._font(style, px, strike), text)
        if len(data[0]) != self.width(style, px, text, strike):
            raise ValueError(f"Extent and raster differ for {text!r}")
        return tuple(data)

    def missing(self, style, px, characters):
        handle = self._font(style, px, False)
        return sorted(ch for ch in characters if not self.rt.ttf.TTF_GlyphIsProvided32(handle, ord(ch)))

    def padded(self, style, px, text):
        left = ct.c_int()
        rc = self.rt.ttf.TTF_GlyphMetrics(self._font(style, px, False), ord(text[0]),
                                          ct.byref(left), None, None, None, None)
        if rc:
            raise ValueError(f"Could not read first bearing: {text!r}")
        return left.value < 0

    def stats(self, style, px, text, strike=False):
        rows = self.bitmap(style, px, text, strike)
        ink = [i for i, row in enumerate(rows) if any(row)]
        if not ink:
            raise ValueError(f"No visible glyphs for {text!r}")
        return len(rows[0]), ink[-1] - ink[0] + 1, sha256(b"".join(rows)).digest()


def split_descriptions(cases):
    """Keep each independent line. Never add the bonus text to the title width."""
    for row in cases:
        yield row
        desc = row.get("description")
        if row["panel"] == "bonus" and desc:
            yield dict(row, panel="description", name=desc, suffix="", value="",
                       strike=row.get("strike_description", False), description="")


def side_text(raster, row, scale):
    name = row["panel"]
    if name == "primary":
        return raster.width("Bold", pixels(12, scale), row["suffix"]), 0
    if name == "score":
        return tuple(raster.width("Regular", pixels(15, scale), row[k])
                     for k in ("suffix", "value"))
    if row["suffix"] or row["value"]:
        raise ValueError("Unexpected inline fields on a bonus row")
    return 0, 0


def gap(raster, row, scale, modified):
    panel = row["panel"]
    info = FIELDS[panel]
    other = sum(side_text(raster, row, scale))
    text_width = raster.width(panel if modified else info.weight, pixels(info.base, scale),
                              row["name"], row.get("strike", False))
    return budget(panel, scale) - other - text_width


def targets(raster, rows):
    """Use the tightest 150% allowance for each complete name on each separate field."""
    result = {panel: {} for panel in FIELDS}
    for row in rows:
        panel, name = row["panel"], row["name"]
        room = budget(panel, 150) - sum(side_text(raster, row, 150)) - reserve(panel, 150)
        if not name or room <= 0:
            raise ValueError(f"No room for {name!r} on {panel}")
        field = result[panel]
        if gap(raster, row, 150, False) < reserve(panel, 150):
            field[name] = min(field.get(name, room), room)
    return {p: dict(sorted(names.items())) for p, names in result.items()}


def coverage(raster, rows, selected, controls, padding=None):
    """Compare pixels of unaffected labels, shared numbers and whole-name near misses."""
    results = {}
    for panel, field in FIELDS.items():
        texts = {(row["name"], bool(row.get("strike"))) for row in rows if row["panel"] == panel}
        extras = {(s, False) for s in controls}
        padded = (padding or {}).get(panel, set())
        for name in selected[panel]:
            extras.update(((s, False) for s in ("甲"+name, name+"乙", " "+name, name+" ")))
        samples = sorted(texts | extras)
        chars = set("".join(name for name, _ in texts))
        missing = raster.missing(panel, pixels(field.base, 150), chars)
        if missing:
            raise ValueError(f"{panel}: missing characters {missing!r}")
        for scale in SCALES:
            px = pixels(field.base, scale)
            preserved = hits = 0
            for name, strike in samples:
                before = raster.stats(field.weight, px, name, strike)
                after = raster.stats(panel, px, name, strike)
                if name.startswith(" ") and name[1:] in padded:
                    bare = raster.width(panel, px, name[1:])
                    space = raster.width(panel, px, " ")
                    if abs(after[0] - bare - space) > 2:
                        raise ValueError(f"Scratch leading space bypasses rule: {name!r}")
                elif name in selected[panel]:
                    if scale == 150 and after[0] > selected[panel][name]:
                        raise ValueError(f"Width target missed: {panel} {name!r} = {after[0]}")
                    hits += 1
                else:
                    if before != after:
                        raise ValueError(f"Non-target pixels changed on {panel} at {scale}%: {name!r}")
                    preserved += 1
            results[f"{panel}_{scale}"] = dict(glyphs_checked=len(chars), selected_variants=hits,
                                               preserved_variants=preserved, missing=missing)
    return results
