"""Whole-run typography and mounted-font checks for the Nordland objective."""
from io import BytesIO


NORDLAND = '肃清党卫军第11“北欧”志愿装甲掷弹兵师'
TITLES = {"bonus": NORDLAND, "score": "Destroy " + NORDLAND}
SCALES = (100, 150, 200)
BUDGETS = {"bonus": (177, 267, 354), "score": (224, 337, 448)}
MIN_GAPS = {"bonus": (1, 3, 2), "score": (2, 6, 3)}


def plan(text, run):
    """Vary glyph advance only inside these two exact names."""
    if text not in TITLES.values():
        raise ValueError("Nordland plan requested for another title")
    score = text == TITLES["score"]
    for i, (ch, glyph) in enumerate(zip(text, run, strict=True)):
        x = (54 if ch.isascii() and ch != "1" else 58) if score else 71
        track = 25 if i + 1 < len(text) else 0
        if text[i+1:i+2] == "“" or ch == "”":
            # Remove outer full-width quote whitespace. Keep the ink itself.
            track = 270 if score else 335
        elif ch == "北":
            track = -32
        elif score and ch in "tro":
            track = 10
        yield glyph, x, max(x, 74), track


def _outlines(path, text):
    """Recover the mounted font's exact CFF run from our guarded GSUB rules."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(path.read_bytes()), lazy=True) as face:
        cmap = face.getBestCmap()
        src = [cmap[ord(c)] for c in text]
        lookups = face["GSUB"].table.LookupList.Lookup
        matches = []
        for lookup in lookups:
            if lookup.LookupType != 7:
                continue
            for ext in lookup.SubTable:
                sub = ext.ExtSubTable
                if not hasattr(sub, "ChainSubClassSet") or src[0] not in sub.Coverage.glyphs:
                    continue
                classes = sub.InputClassDef.classDefs
                tail = [classes.get(g, 0) for g in src[1:]]
                for rule in sub.ChainSubClassSet[classes[src[0]]].ChainSubClassRule:
                    if not rule.Backtrack and not rule.LookAhead and rule.Input == tail:
                        matches.append(rule.SubstLookupRecord)
        if len(matches) != 1 or len(matches[0]) != len(text):
            raise ValueError(f"Missing or ambiguous Nordland substitution in {path.name}")
        dst = src.copy()
        for record in matches[0]:
            i = record.SequenceIndex
            dst[i] = lookups[record.LookupListIndex].SubTable[0].mapping[src[i]]

        glyphs, em = face.getGlyphSet(), face["head"].unitsPerEm
        spans, x = [], 0
        for glyph in dst:
            pen = BoundsPen(glyphs)
            glyphs[glyph].draw(pen)
            left, _, right, _ = pen.bounds or (0, 0, 0, 0)
            spans.append(((x + left) / em, (x + right) / em))
            x += face["hmtx"][glyph][0]
        return spans


def _edges(text, spans, rows, px):
    """Scan a vertical divider at each outline boundary ±1 raster pixel.

    The weaker pixel of a horizontal pair limits the opacity of that bridge.
    Use the lowest peak across the three dividers. This diagnostic does not
    infer subjective legibility or assume every antialiasing fringe is blank.
    """
    edges = {}
    for i in range(text.index("第"), text.index("志")):
        right, left = spans[i][1]*px, spans[i+1][0]*px
        middle = round((right + left)/2)
        peak = min(max(min(row[x-1], row[x]) for row in rows)
                   for x in range(middle-1, middle+2))
        edges[text[i:i+2]] = dict(outline_gap_px=round(left-right, 4), bridge_alpha=peak)
    return edges


def verify(raster):
    """Compare unstruck full lines. The separate numerator is measured at its widest."""
    report = {}
    for panel, text in TITLES.items():
        styles = {"a2": "old_" + panel, "a3": panel}
        spans = {label: _outlines(raster.files[style], text) for label, style in styles.items()}
        tests = {}
        for scale, width, gap in zip(SCALES, BUDGETS[panel], MIN_GAPS[panel], strict=True):
            px = (14 if panel == "bonus" else 15) * scale // 100
            pair = {}
            for label, style in styles.items():
                rows = raster.bitmap(style, px, text)
                edges = _edges(text, spans[label], rows, px)
                pair[label] = dict(width_px=len(rows[0]), edges=edges)
            value = 0 if panel == "bonus" else raster.width("Regular", px, "20/20")
            free = width - pair["a3"]["width_px"] - value
            old, new = (pair[v]["edges"] for v in ("a2", "a3"))
            if free < gap or min(e["outline_gap_px"] for e in new.values()) <= 0:
                raise ValueError(f"Nordland width or boundary failed at {scale}% in {panel}")
            if new["北欧"]["outline_gap_px"] <= old["北欧"]["outline_gap_px"]:
                raise ValueError(f"Nordland spacing did not improve at {scale}% in {panel}")
            if scale == 150 and new["北欧"]["bridge_alpha"] >= 128:
                raise ValueError(f"Strong Nordland raster contact in {panel}")
            tests[str(scale)] = dict(**pair, score_value_px=value, remaining_px=free)
        report[panel] = tests
    return report
