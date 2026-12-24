"""Right-align two explicit lines in one unencoded CID per complete D1 title.

The caller owns word breaks, exact GSUB lookup, optional automatic leading
space, and zero-advance padding. All coordinates are in the pinned 1000 em.
"""
from collections.abc import Mapping
from fractions import Fraction
from math import ceil
from unicodedata import category

import d1_serif_font as serif


_require = serif._require
# The top of 希 otherwise leaves only one clear pixel at 22 px.
_LOWER = {"“希特勒青年团”装甲师": -431}
_SIDE = 135
_TRACK = 20
# A horizontal open segment closed on itself has zero filled area. This
# SDL_ttf build allocates its shaded surface from the outline control box.
# Leave room for the title's downward shadow without changing line metrics.
_TAIL = ((500, -690), (505, -690))
DESIGNS = frozenset((11, 12, 13, 14))


def _validate(rows, design):
    if isinstance(design, Mapping):
        sizes = design
    else:
        _require(type(design) is int and design == 14, "Use a per-title design for smaller compounds")
        sizes = dict.fromkeys(rows, design)
    _require(sizes.keys() == rows.keys() and all(type(size) is int and size in DESIGNS for size in sizes.values()),
             "Expected a two-line design from 11/22 through 14/22 for every title")
    for text, lines in rows.items():
        _require(isinstance(text, str) and isinstance(lines, (tuple, list)) and len(lines) == 2
                 and all(isinstance(line, str) and line and line.strip() == line for line in lines)
                 and text == "".join(lines) and all(category(c)[0] != "C" and category(c) not in
                                                    ("Zl", "Zp") for c in text)
                 and lines[0][-1] not in "“（" and lines[1][0] not in "”）、·",
                 f"Invalid double-line spelling or break in {text!r}")
    return sizes


def _layout(face, lines, halts, ratio):
    """Keep full source metrics except for the source's four halt records."""
    from fontTools.misc.roundTools import otRound

    cmap = face.getBestCmap()
    runs = []
    for line in lines:
        cursor, run = 0, []
        for ch in line:
            glyph = cmap.get(ord(ch))
            _require(glyph and glyph != ".notdef", f"Unmapped title character {ch!r}")
            dx, dw = halts.get(glyph, (0, 0))
            run.append((glyph, cursor + dx))
            cursor += face["hmtx"][glyph][0] + dw + _TRACK
        runs.append((cursor - _TRACK, run))
    advance = otRound(max(width for width, _ in runs) * ratio) + 2 * _SIDE
    _require(advance < 32768, "Title advance exceeds representable extent")
    # Bring the low, trailing comma and the tall opening/closing quotes
    # inside the body band so they do not consume the gap between lines.
    positions = []
    for (width, run), dy, line in zip(runs, (300, _LOWER.get(lines[1], -425)), lines, strict=True):
        for (glyph, x), ch in zip(run, line, strict=True):
            offset = -32 if dy < 0 and ch in "“”" else 100 if dy > 0 and ch == "，" else 0
            positions.append((glyph, advance - _SIDE + (x-width)*ratio, dy + offset))
    return advance, positions


def append(outlines: bytes, rows, design=14):
    """Return (expanded bytes, {full spelling: added CID name}) with no new lookups."""
    sizes = _validate(rows, design)
    if not rows:
        return outlines, {}
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen

    with serif._open(outlines) as face:
        order = face.getGlyphOrder().copy()
        top = face["CFF "].cff.topDictIndex[0]
        cmap = face.getBestCmap()
        _require(face["head"].unitsPerEm == 1000 and len(cmap) == serif.CODEPOINTS and
                 len(order) == len(top.FDSelect) == len(top.CharStrings) == face["maxp"].numGlyphs,
                 "Expected a same-source indexed CID CFF face")
        used = set(order)
        free = [name for i in range(1, min(top.CIDCount, 65536))
                if (name := f"cid{i:05d}") not in used]
        _require(len(rows) <= min(len(free), serif.MAX_GLYPHS-len(order)), "Insufficient free CIDs")
        aliases = dict(zip(sorted(rows), free[:len(rows)], strict=True))
        halts = serif._halt_values(face, {cmap[ord(ch)] for ch in serif.PUNCTUATION})
        glyphs, strings = face.getGlyphSet(), top.CharStrings
        fd = top.FDSelect[face.getGlyphID(cmap[ord("师")])]
        private = top.FDArray[fd].Private
        head, hhea = face["head"], face["hhea"]
        for text, alias in aliases.items():
            size = sizes[text]
            # Preserve the historical 14/22 Type 2 programs. Odd smaller
            # ratios can land exactly on half a unit, so keep their affine
            # math rational until the pen performs OpenType rounding.
            ratio = size / serif.BASE_SIZE if size == 14 else Fraction(size, serif.BASE_SIZE)
            advance, positions = _layout(face, rows[text], halts, ratio)
            width = None if advance == private.defaultWidthX else advance - private.nominalWidthX
            pen = T2CharStringPen(width, glyphs)
            for glyph, x, y in positions:
                matrix = Transform(xx=ratio, yy=ratio, dx=x, dy=y)
                glyphs[glyph].draw(TransformPen(pen, matrix))
            pen.moveTo(_TAIL[0])
            pen.lineTo(_TAIL[1])
            pen.closePath()
            cs = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs, optimize=False)
            bounds = BoundsPen(None)
            cs.draw(bounds)
            left, bottom, right, upper = bounds.bounds
            _require(0 <= left < right <= advance and head.yMin <= bottom < upper <= head.yMax,
                     f"Unexpected CFF extent for {text}")
            cs.compile()
            _require(len(cs.bytecode) <= 65535, f"Overlong Type 2 CharString for {text}")
            strings.charStrings[alias] = len(strings.charStringsIndex)
            strings.charStringsIndex.append(cs)
            top.FDSelect.append(fd)
            face["hmtx"][alias] = (advance, otRound(left))
            face["vmtx"][alias] = (1000, otRound(face["VORG"].defaultVertOriginY - upper))
            # Update the horizontal maxima for the newly wide glyph only.
            # Ascender, descender, line gap and all existing advances stay intact.
            head.xMax = max(head.xMax, ceil(right))
            hhea.xMaxExtent = max(hhea.xMaxExtent, ceil(right))
            hhea.advanceWidthMax = max(hhea.advanceWidthMax, advance)
            order.append(alias)
        top.FontBBox = [head.xMin, head.yMin, head.xMax, head.yMax]
        face.setGlyphOrder(order)
        top.charset = order
        top.numGlyphs = face["maxp"].numGlyphs = len(order)
        return serif._save(face), aliases


def reference(target, aliases, *, start=0xe000):
    """Direct-map the expected CIDs without any GSUB in this test-only font."""
    with serif._open(target) as face:
        source = face.getBestCmap()
        points = {text: chr(start+i) for i, text in enumerate(sorted(aliases))}
        mapping = {ord(value): aliases[text] for text, value in points.items()}
        _require(all(0xe000 <= cp <= 0xf8ff and cp not in source for cp in mapping)
                 and len(set(mapping.values())) == len(mapping)
                 and set(mapping.values()) <= set(face.getGlyphOrder()) - set(source.values()),
                 "Unsafe direct reference mapping")
        if "GSUB" in face:
            del face["GSUB"]
        for table in face["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap.update(mapping)
        return serif._save(face), points


def audit(target, rows, aliases, design=14, *, descent=286):
    """Rebuild expected contour commands from right to left, independent of GSUB.

    Compare every control point against the serialized target. Check the one
    extra, unfilled path explicitly so it cannot mask missing textual outlines.
    """
    from fontTools.misc.roundTools import otRound
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen, replayRecording

    sizes = _validate(rows, design)
    _require(set(rows) == set(aliases) and len(set(aliases.values())) == len(aliases),
             "Missing or duplicate double-line CID")
    out = {}
    with serif._open(target) as face:
        top = face["CFF "].cff.topDictIndex[0]
        strings, cmap = top.CharStrings, face.getBestCmap()
        _require(not set(cmap.values()).intersection(aliases.values()) and
                 len(face.getGlyphOrder()) == len(top.FDSelect) == face["maxp"].numGlyphs == len(strings),
                 "Double-line glyph inventory or character map changed")
        _require((face["hhea"].ascent, face["hhea"].descent, face["hhea"].lineGap) == (1151, -descent, 0)
                 and face["OS/2"].usWinDescent == descent, "Unexpected double-line font metrics")
        source = {}
        for text, alias in aliases.items():
            size = sizes[text]
            actual = RecordingPen()
            strings[alias].draw(actual)
            width = face["hmtx"][alias][0]
            expected, widths, gaps = [], [], []
            second = -431 if rows[text][1] == "“希特勒青年团”装甲师" else -425
            for line, y in zip(rows[text], (300, second), strict=True):
                cursor = 0
                parts = []
                for ch in reversed(line):
                    base = cmap[ord(ch)]
                    if base not in source:
                        pen = RecordingPen()
                        strings[base].draw(pen)
                        source[base] = pen.value
                    cursor += face["hmtx"][base][0] - (500 if ch in "“”（）" else 0)
                    right_delta = cursor + (500 if ch in "“（" else 0)
                    baseline = y + {(300, "，"): 100, (second, "“"): -32, (second, "”"): -32}.get((y, ch), 0)
                    parts.append([(op, tuple((width - 135 + otRound((u-right_delta)*size/22),
                                              baseline + otRound(v*size/22)) for u, v in points))
                                  for op, points in source[base]])
                    cursor += 20
                widths.append(otRound((cursor-20)*size/22))
                previous = None
                for ch, part in zip(line, reversed(parts), strict=True):
                    expected.extend(part)
                    bounds = BoundsPen(None)
                    replayRecording(part, bounds)
                    if bounds.bounds is None:
                        _require(ch.isspace(), f"Empty source character {ch!r}")
                        previous = None
                        continue
                    punct = ch in "“”（）·、，"
                    if previous is not None and (punct or previous[0]):
                        gaps.append(bounds.bounds[0]-previous[1])
                    previous = punct, bounds.bounds[2]
            _require(width == strings[alias].width == max(widths)+270, f"Bad double-line width for {text}")
            _require(actual.value == expected + [("moveTo", ((500, -690),)), ("lineTo", ((505, -690),)),
                                                  ("closePath", ())], f"Altered double-line paths for {text}")
            _require(all(gap > 0 for gap in gaps), f"Double-line punctuation collision in {text}")
            out[text] = dict(advance=width, widths=widths, commands=len(expected),
                             punctuation_gap=min(gaps, default=None))
    return out


def _gap(occupied):
    """Only consider spaces in the middle third, away from isolated diacritics."""
    ys = sorted(occupied)
    middle = (ys[0] + ys[-1]) / 2
    radius = (ys[-1] - ys[0] + 1) / 6
    return max((b-a-1 for a, b in zip(ys, ys[1:]) if abs((a+b)/2-middle) <= radius
                and a-ys[0] >= radius and ys[-1]-b >= radius), default=0)


def line_gap(canvas):
    """Count fully transparent rows between two lines of unshadowed body ink."""
    from d1_clearance import mask

    return _gap(mask(canvas, 1))


def verify_surface(record, canvas, plain):
    """Check the shadowed surface and unshadowed body from d1_paint.painter."""
    from d1_clearance import mask

    shadow = mask(canvas, 1)
    left, top, right, bottom = record["ink"]["bounds"]
    x, y, w, h = record["painted_rect"]
    _require([min(map(min, shadow.values())), min(shadow), max(map(max, shadow.values()))+1,
              max(shadow)+1] == [left, top, right, bottom] and not record["missing"]
             and x < left < right < x+w and y < top < bottom < y+h,
             f"Double-line ink touches the surface edge: {record['ink']['bounds']}")
    gap = line_gap(plain)
    _require(record["px"] in (22, 33, 44) and gap >= record["px"]//11,
             f"Double-line body gap {gap} at {record['px']} px")
    return gap
