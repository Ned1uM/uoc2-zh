"""Build Alpha 6 with optional, guarded tracking for selected single-line titles."""

from collections import defaultdict

import d1_a3_font as a3
import d1_a4_font as a4
from d1_a5_font import audit
import d1_serif_font as serif
import d1_serif_roster_font as roster


FAMILY = "UoC2D1Serif6"
POSTSCRIPT = FAMILY + "-Bold"
VERSION = "0.6"
_require = serif._require


def subset(source):
    return a3.subset(source, family=FAMILY, version=VERSION, alpha=6)


def _tracking_sequences(state, plans, lines, tracking, mapped):
    """Use actual post-GSUB sequences, sharing each registered space alias's value."""
    for text, amount in tracking.items():
        _require(isinstance(text, str) and text and not text[0].isspace() and text in plans and text not in lines,
                 f"Tracking requires a registered, unprefixed single-line title: {text!r}")
        _require(type(amount) is int and 0 < amount <= 32768, f"Invalid tracking for {text!r}")

    adjustments = {}
    for text, plan in plans.items():
        before, after = state.rules[text, plan]
        amount = tracking.get(text.removeprefix(" "), 0)
        eligible = ()
        if amount:
            _require(before == after or not set(after) <= mapped,
                     f"Tracked replacement can match ordinary mapped text: {text!r}")
            start = 1 if text.startswith(" ") else 0
            eligible = tuple(i for i in range(start, len(after)) if after[i] != state.blank)[:-1]
        effective = (amount, eligible) if eligible else (0, ())
        _require(after not in adjustments or adjustments[after] == effective,
                 f"Conflicting tracking for the same shaped glyph sequence: {text!r}")
        adjustments[after] = effective

    return {seq: value for seq, value in adjustments.items() if value[0]}


def _append_tracking(face, sequences):
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue
    from fontTools.ttLib.tables import otTables as ot

    table = face["GPOS"].table
    start = len(table.LookupList.Lookup)
    glyph_map = face.getReverseGlyphMap()
    glyphs = defaultdict(set)
    for sequence, (amount, positions) in sequences.items():
        glyphs[amount].update(sequence[i] for i in positions)

    lookups, indices = [], {}
    for amount, covered in sorted(glyphs.items()):
        adjustment = buildValue({"XAdvance": -amount})
        subtables = buildSinglePos({glyph: adjustment for glyph in covered}, glyph_map)
        indices[amount] = start + len(lookups)
        lookups.append(buildLookup(subtables, table="GPOS"))

    by_length = defaultdict(list)
    for sequence, (amount, positions) in sorted(sequences.items()):
        records = []
        for position in positions:
            record = ot.PosLookupRecord()
            record.SequenceIndex, record.LookupListIndex = position, indices[amount]
            records.append(record)
        by_length[len(sequence)].append((sequence, records))

    roots = []
    for length in sorted(by_length, reverse=True):
        roots.append(start + len(lookups))
        subtables = list(roster._context_subtables(by_length[length], glyph_map, positioning=True))
        lookups.append(buildLookup(subtables, table="GPOS", extension=True))
    serif._append_lookups(table, "kern", lookups, roots)


def build(control, plans, lines, offsets, *, tracking=None, postscript=POSTSCRIPT):
    """Return (font, outline state, compound aliases), preserving the A5 layout API."""
    sizes = {text: plans[text][0] for text in lines}
    actual, state, aliases = a4.build(control, plans, lines, offsets, postscript=postscript,
                                     line_options={"design": sizes})
    if not tracking:
        return actual, state, aliases
    with serif._open(actual) as face:
        face.setGlyphOrder(list(state.glyph_order))
        sequences = _tracking_sequences(state, plans, lines, tracking, set(face.getBestCmap().values()))
        if sequences:
            _append_tracking(face, sequences)
            actual = serif._save(face)
    return actual, state, aliases
