"""Derive the D3 exact-title outlines from the released D2 Bonus4 face."""

from dataclasses import asdict, dataclass
from hashlib import sha256

import d1_serif_font as serif
from d1_serif_roster_font import _gsub
from fontTools.misc.roundTools import otRound
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.t2CharStringPen import T2CharStringPen
from fontTools.pens.transformPen import TransformPen


SOURCE_SHA256 = "b8c9c7a7c8b320b2201dd361139077f92598ed0ebee2638e7d4df98e847bb314"
BUDGETS = {20: 152, 30: 228, 40: 304}


@dataclass(frozen=True, order=True)
class _Design:
    advance: int
    x: int
    y: int
    pivot: int = 380


# Original SDL surface width at UI 150% selects geometry. The lookup itself
# is keyed by the full title. Pivot 380 is the original Han em center.
_DESIGNS = {
    407: _Design(555, 515, 750),
    317: _Design(710, 670, 840),
    305: _Design(739, 719, 880),
    300: _Design(752, 732, 880),
    287: _Design(785, 765, 920),
    270: _Design(835, 815, 960),
    257: _Design(877, 857, 970),
    240: _Design(938, 918, 1000),
}


def _add_outlines(font, specs):
    top = font["CFF "].cff.topDictIndex[0]
    strings = top.CharStrings
    order = font.getGlyphOrder().copy()
    if (not hasattr(top, "ROS") or not strings.charStringsAreIndexed
            or len(top.FDSelect) != len(order) or len(order) + len(specs) > serif.MAX_GLYPHS):
        raise ValueError("Expected indexed CID CFF with fixed glyph IDs and spare slots")
    used = set(order)
    available = (f"cid{i:05d}" for i in range(1, min(top.CIDCount, 65536)))
    free = (name for name in available if name not in used)
    glyphs = font.getGlyphSet()
    hmtx, vmtx = font["hmtx"].metrics, font["vmtx"].metrics
    vorg = font["VORG"]
    variants = {}
    for glyph, design in sorted(specs):
        alias = next(free)
        fd_id = top.FDSelect[font.getGlyphID(glyph)]
        private = top.FDArray[fd_id].Private
        advance, bearing = hmtx[glyph]
        new_advance = otRound(advance * design.advance / 1000)
        x, y = design.x / 1000, design.y / 1000
        # Share the extra gap evenly across the two sidebearings.
        offset = (new_advance - advance * x) / 2
        transform = Transform(xx=x, yy=y, dx=offset, dy=design.pivot * (1 - y))
        width = None if new_advance == private.defaultWidthX else new_advance - private.nominalWidthX
        pen = T2CharStringPen(width, glyphs)
        glyphs[glyph].draw(TransformPen(pen, transform))
        charstring = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs)
        bounds = BoundsPen(glyphs)
        charstring.draw(bounds)
        if bounds.bounds is None:
            left, vertical = otRound(bearing * x + offset), vmtx[glyph][1]
        else:
            left = otRound(bounds.bounds[0])
            vertical = otRound(vorg[glyph] - bounds.bounds[3])
        hmtx[alias] = new_advance, left
        vmtx[alias] = vmtx[glyph][0], vertical
        vorg[alias] = vorg[glyph]
        strings.charStrings[alias] = len(strings.charStringsIndex)
        strings.charStringsIndex.append(charstring)
        top.FDSelect.append(fd_id)
        order.append(alias)
        variants[glyph, design] = alias
    top.charset = order
    top.numGlyphs = font["maxp"].numGlyphs = len(order)
    font.setGlyphOrder(order)
    return variants


def _expand(source, designs):
    with serif._open(source) as font:
        cmap = font.getBestCmap()
        runs = {title: tuple(cmap[ord(char)] for char in title) for title in designs}
        specs = {(glyph, design) for title, choices in designs.items()
                 for glyph in runs[title] for design in choices}
        variants = _add_outlines(font, specs)
        return serif._save(font), runs, variants


def _compile(outlines, runs, variants, designs):
    with serif._open(outlines) as font:
        rules = {runs[title]: tuple(variants[glyph, design] for glyph in runs[title])
                 for title, design in designs.items()}
        if len(rules) != len(designs):
            raise ValueError("Several HQ names share the same cmap sequence")
        _gsub(font, rules)
        return serif._save(font)


def build(source: bytes, widths: dict[str, int]) -> tuple[bytes, dict]:
    """Use the 35 recorded HQ names and their original 30 px surface widths.

    Design ratios are thousandths of the source outline and advance. Pivot
    is in font units above the native baseline. The font stays in memory.
    """
    if sha256(source).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the released v1.1.0 D2 Bonus4 font bytes")
    if len(widths) != 35 or set(widths.values()) != _DESIGNS.keys():
        raise ValueError("Expected all 35 measured over-budget HQ titles")
    if any(type(width) is not int or not title or not all(char.isalnum() or char in "（）" for char in title)
           for title, width in widths.items()):
        raise ValueError("Invalid measured HQ title")
    designs = {title: _DESIGNS[width] for title, width in sorted(widths.items())}
    outlines, runs, variants = _expand(source, {title: (design,) for title, design in designs.items()})
    blob = _compile(outlines, runs, variants, designs)
    return blob, {title: {"source_width_150": widths[title], **asdict(design)}
                  for title, design in designs.items()}
