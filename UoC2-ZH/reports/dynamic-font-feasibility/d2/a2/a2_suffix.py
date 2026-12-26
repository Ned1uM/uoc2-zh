"""D2 Alpha 2 deadline spacing on the original hinted glyphs (GPOS only)."""
from collections import defaultdict
from pathlib import Path
import re
import sys


TURN = re.compile(r" （第 [1-9][0-9]? 回合）")


def install(face, suffixes) -> int:
    """Attach only supplied whole turn labels. No changes to glyphs or GSUB."""
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue
    from fontTools.ttLib.tables import otTables as ot

    stage = str(Path(__file__).resolve().parents[2] / "stage2")
    if stage not in sys.path:
        sys.path.insert(0, stage)
    import d1_serif_font as serif
    import d1_serif_roster_font as roster

    labels = sorted(set(suffixes))
    if not labels or any(TURN.fullmatch(text) is None for text in labels):
        raise ValueError("Only nonempty lists of complete one- or two-digit turn labels are supported")
    cmap = face.getBestCmap()
    space = face["hmtx"][cmap[32]][0]
    if face["head"].unitsPerEm != 1000 or space not in (251, 258):
        raise ValueError("Unexpected source metrics for the deadline suffix")
    table = face["GPOS"].table
    offset = len(table.LookupList.Lookup)
    glyph_map = face.getReverseGlyphMap()

    # Preserve a small leading separation from the title and the original
    # widths of every Han character and digit. Moving the opening bracket
    # removes 580 units of its 642/651-unit left bearing. Only the trailing
    # bearing of the closing bracket shrinks. Neither outline is scaled.
    adjustments = ((" ", 0, 130-space), (" ", 0, 30-space),
                   ("（", -580, -580), ("）", 0, -580))
    lookups = []
    for ch, dx, advance in adjustments:
        value = buildValue({"XPlacement": dx, "XAdvance": advance})
        subtables = buildSinglePos({cmap[ord(ch)]: value}, glyph_map)
        lookups.append(buildLookup(subtables, table="GPOS"))

    by_length = defaultdict(list)
    for text in labels:
        records = []
        for i, ch in enumerate(text):
            if ch not in " （）":
                continue
            index = {" ": int(i != 0), "（": 2, "）": 3}[ch]
            record = ot.PosLookupRecord()
            record.SequenceIndex = i
            record.LookupListIndex = offset + index
            records.append(record)
        by_length[len(text)].append((tuple(cmap[ord(c)] for c in text), records))

    # Only contextual roots enter kern. The shared guards reject adjacent
    # glyphs on either side, including a second space or a score value.
    roots = []
    for length in sorted(by_length, reverse=True):
        roots.append(offset + len(lookups))
        subs = list(roster._context_subtables(by_length[length], glyph_map, positioning=True))
        lookups.append(buildLookup(subs, table="GPOS", extension=True))
    serif._append_lookups(table, "kern", lookups, roots)
    return len(labels)
