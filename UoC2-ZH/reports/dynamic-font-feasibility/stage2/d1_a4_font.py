"""Build D1 Alpha 4 with an independent vertical offset for each exact title."""

from collections import defaultdict
from dataclasses import replace
from types import MappingProxyType

import d1_a3_double as double
import d1_a3_font as a3
import d1_serif_font as serif
import d1_serif_roster_font as roster


FAMILY = "UoC2D1Serif4"
POSTSCRIPT = FAMILY + "-Bold"
VERSION = "0.4"
DESCENT = 1080
_require = serif._require


def set_metrics(face):
    """Extend the lower SDL drawing area without moving the font ascender."""
    face["hhea"].descent = -DESCENT
    face["OS/2"].usWinDescent = DESCENT


def subset(source: bytes) -> bytes:
    """Keep Alpha 3's repertoire and original controls under an Alpha 4 name."""
    return a3.subset(source, family=FAMILY, version=VERSION, alpha=4)


def _expand(control, plans, lines, line_options, *, postscript=POSTSCRIPT):
    compound_plans = {text: text.removeprefix(" ") for text in plans if text.removeprefix(" ") in lines}
    normal = {text: plan for text, plan in plans.items() if text not in compound_plans}
    _require(lines.keys() <= plans.keys(), "A two-line title is missing an exact plan")
    state = roster.expand(control, [normal], postscript=postscript)
    if not lines:
        return state, {}
    outlines, order, blank = state.outlines, state.glyph_order, state.blank
    if blank is None:
        _require(len(order) < serif.MAX_GLYPHS, "No CID slot for the two-line padding glyph")
        with serif._open(outlines) as face:
            blank, order = roster._append_blank(face, order)
            outlines = serif._save(face)
    options = line_options or {}
    sizes = double._validate(lines, options.get("design", 14))
    outlines, aliases = double.append(outlines, lines, **options)
    with serif._open(outlines) as face:
        cmap, order = face.getBestCmap(), tuple(face.getGlyphOrder())
    rules = dict(state.rules)
    for text, original in compound_plans.items():
        expected = (sizes[original], any(ch in serif.PUNCTUATION for ch in original), text)
        _require(plans[text] == expected, f"Unexpected two-line design or display: {text!r}")
        # The packed compound's size is already validated above. Reuse the
        # single-line validator only for the exact text and cmap checks.
        before, _ = roster._plan(text, (14, expected[1], text), cmap)
        prefix = (before[0],) if text.startswith(" ") else ()
        after = prefix + (aliases[original],) + (blank,) * (len(before) - len(prefix) - 1)
        rules[text, plans[text]] = before, after
    return replace(state, outlines=outlines, glyph_order=order, rules=MappingProxyType(rules), blank=blank), aliases


def _positioned_sequences(state, plans, offsets, mapped):
    _require(offsets.keys() <= plans.keys(), "A YPlacement has no exact title plan")
    values = {}
    for text, plan in plans.items():
        before, after = state.rules[text, plan]
        offset = offsets.get(text, 0)
        _require(type(offset) is int and -32768 <= offset <= 32767, f"Invalid YPlacement for {text!r}")
        if offset and before != after:
            _require(not set(after) <= mapped,
                     f"Positioned replacement can match ordinary mapped text: {text!r}")
        _require(after not in values or values[after] == offset,
                 f"Conflicting YPlacement for the same shaped glyph sequence: {text!r}")
        values[after] = offset
    return {glyphs: offset for glyphs, offset in values.items() if offset}


def _gpos(face, offsets, blank):
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue
    from fontTools.ttLib.tables import otTables as ot

    table = face["GPOS"].table
    start = len(table.LookupList.Lookup)
    glyph_map = face.getReverseGlyphMap()
    by_offset, by_length = defaultdict(set), defaultdict(list)
    for sequence, offset in offsets.items():
        by_offset[offset].update(glyph for glyph in sequence if glyph != blank)
    lookups, indices = [], {}
    for offset, glyphs in sorted(by_offset.items()):
        _require(glyphs, "Cannot position an empty title")
        value = buildValue({"YPlacement": offset})
        subtables = buildSinglePos({glyph: value for glyph in glyphs}, glyph_map)
        indices[offset] = start + len(lookups)
        lookups.append(buildLookup(subtables, table="GPOS"))

    for sequence, offset in sorted(offsets.items()):
        records = []
        for i, glyph in enumerate(sequence):
            if glyph != blank:
                record = ot.PosLookupRecord()
                record.SequenceIndex, record.LookupListIndex = i, indices[offset]
                records.append(record)
        by_length[len(sequence)].append((sequence, records))
    roots = []
    for length in sorted(by_length, reverse=True):
        roots.append(start + len(lookups))
        subtables = list(roster._context_subtables(by_length[length], glyph_map, positioning=True))
        lookups.append(buildLookup(subtables, table="GPOS", extension=True))
    serif._append_lookups(table, "kern", lookups, roots)


def build(control, plans, lines, offsets, *, line_options=None, postscript=POSTSCRIPT):
    """Return the exact font, its unpositioned outline state, and two-line CIDs."""
    state, aliases = _expand(control, plans, lines, line_options, postscript=postscript)
    substituted = roster.compile_plans(state, plans)
    with serif._open(substituted) as face:
        face.setGlyphOrder(list(state.glyph_order))
        mapped = set(face.getBestCmap().values())
        positions = _positioned_sequences(state, plans, offsets, mapped)
        set_metrics(face)
        if positions:
            _gpos(face, positions, state.blank)
        return serif._save(face), state, aliases
