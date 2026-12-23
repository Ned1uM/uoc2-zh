"""Build large sets of exact title rules on the D1 same-source CID CFF face."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from unicodedata import category

import d1_serif_font as serif


Plan = tuple[int, bool, str]
Names = tuple[str, ...]
_require = serif._require
_open = serif._open
_save = serif._save


@dataclass(frozen=True)
class Expanded:
    control: bytes
    outlines: bytes
    glyph_order: Names
    variants: Mapping[serif.Variant, str]
    rules: Mapping[tuple[str, Plan], tuple[Names, Names]]
    positioning: Mapping[str, tuple[int, int]]
    blank: str | None


def subset(source: bytes) -> bytes:
    """Start with the A/B face, including its complete Unicode and layout data."""
    return serif.subset(source)


def _plan(text, value, cmap):
    _require(isinstance(value, tuple) and len(value) == 3, f"Invalid title plan {text!r}")
    size, half, display = value
    for spelling in (text, display):
        _require(isinstance(spelling, str) and all(category(ch) not in {"Cc", "Cf", "Cs", "Zl", "Zp"}
                                                  for ch in spelling), f"Control character in {spelling!r}")
    before = serif._plan(text, (size, half), cmap)
    drawn = serif._plan(display, (size, half), cmap)
    _require(len(drawn) <= len(before), f"Display text has more glyphs than its input: {text!r}")
    _require(text.startswith(" ") == display.startswith(" "), f"Changed automatic prefix for {text!r}")
    return before, drawn


def _append_blank(font, order):
    from fontTools.pens.t2CharStringPen import T2CharStringPen

    top = font["CFF "].cff.topDictIndex[0]
    names = set(order)
    name = next(cid for i in range(1, top.CIDCount) if (cid := f"cid{i:05d}") not in names)
    space = font.getBestCmap()[0x20]
    fd_id = top.FDSelect[font.getGlyphID(space)]
    private = top.FDArray[fd_id].Private
    width = None if private.defaultWidthX == 0 else -private.nominalWidthX
    charstring = T2CharStringPen(width, None).getCharString(private=private, globalSubrs=top.GlobalSubrs)
    strings = top.CharStrings
    strings.charStrings[name] = len(strings.charStringsIndex)
    strings.charStringsIndex.append(charstring)
    top.FDSelect.append(fd_id)
    font["hmtx"].metrics[name] = (0, 0)
    font["vmtx"].metrics[name] = (0, 0)
    order = (*order, name)
    font.setGlyphOrder(list(order))
    top.charset = list(order)
    top.numGlyphs = font["maxp"].numGlyphs = len(order)
    return name, order


def expand(control: bytes, candidates: Iterable[Mapping[str, Plan]], *, postscript=serif.POSTSCRIPT) -> Expanded:
    """Add the union of the requested outlines, deferring contextual compilation."""
    with _open(control) as original:
        cmap = original.getBestCmap()
        _require(len(cmap) == serif.CODEPOINTS and original["name"].getDebugName(6) == postscript,
                 "Use the same-source control from subset()")
        capacity = serif.MAX_GLYPHS - original["maxp"].numGlyphs
    punctuation = {cmap[ord(ch)] for ch in serif.PUNCTUATION}
    choices, specs = {}, set()
    needs_blank = False
    for plans in candidates:
        for text, plan in plans.items():
            before, drawn = _plan(text, plan, cmap)
            size, half, display = plan
            keys = [(g, size, half and g in punctuation) for g in drawn]
            if display.startswith(" "):
                keys[0] = (drawn[0], *serif.CONTROL)
            specs.update(key for key in keys if key[1:] != serif.CONTROL)
            needs_blank |= len(before) > len(drawn)
            choices[text, plan] = before, keys

    count = len(specs) + needs_blank
    _require(count <= capacity, f"Need {count} variant glyphs but the full subset has {capacity} CID slots")
    variants, positioning, blank = {}, {}, None
    with _open(control) as font:
        order, outlines = tuple(font.getGlyphOrder()), control
        if specs or needs_blank:
            if specs:
                halts = serif._halt_values(font, punctuation) if any(v[2] for v in specs) else {}
                order, variants, positioning = serif._append_variants(font, specs, halts)
            if needs_blank:
                blank, order = _append_blank(font, order)
            outlines = _save(font)
    with _open(outlines) as saved:
        top = saved["CFF "].cff.topDictIndex[0]
        _require(tuple(saved.getGlyphOrder()) == order and len(top.FDSelect) == len(order) and
                 len(top.CharStrings) == len(order) == saved["maxp"].numGlyphs and
                 saved.getBestCmap() == cmap, "Saved CID outline inventory is inconsistent")
    rules = {}
    for (text, plan), (before, keys) in choices.items():
        drawn = tuple(variants.get(key, key[0]) for key in keys)
        padding = (blank,) * (len(before) - len(drawn))
        rules[text, plan] = before, drawn + padding
    return Expanded(control, outlines, order, MappingProxyType(variants), MappingProxyType(rules),
                    MappingProxyType(positioning), blank)


def _subtable(batch, glyph_map, *, positioning=False):
    from fontTools.otlLib.builder import buildCoverage
    from fontTools.ttLib.tables import otTables as ot

    names = sorted({glyph for before, _ in batch for glyph in before}, key=glyph_map.__getitem__)
    classes = {glyph: i for i, glyph in enumerate(names, 1)}
    first_glyphs = defaultdict(list)
    for before, records in batch:
        first_glyphs[before[0]].append((before[1:], records))
    if positioning:
        sub = ot.ChainContextPos()
        set_type, rule_type = ot.ChainPosClassSet, ot.ChainPosClassRule
        sets_attr, rules_attr, records_attr = "ChainPosClassSet", "ChainPosClassRule", "PosLookupRecord"
    else:
        sub = ot.ChainContextSubst()
        set_type, rule_type = ot.ChainSubClassSet, ot.ChainSubClassRule
        sets_attr, rules_attr, records_attr = "ChainSubClassSet", "ChainSubClassRule", "SubstLookupRecord"
    sub.Format = 2
    sub.Coverage = buildCoverage(first_glyphs, glyph_map)
    sub.InputClassDef = ot.ClassDef()
    sub.InputClassDef.classDefs = classes
    # With a class definition that names no glyphs, class zero matches any
    # adjacent glyph, including .notdef and added variants.
    sub.BacktrackClassDef = ot.ClassDef()
    sub.BacktrackClassDef.classDefs = {}
    sub.LookAheadClassDef = sub.BacktrackClassDef
    sets = [None] * (len(classes) + 1)
    for first, rows in first_glyphs.items():
        class_set = set_type()
        rules = []
        for tail, records in rows:
            inputs = [classes[glyph] for glyph in tail]
            for backtrack, lookahead, adjustments in (([0], [], []), ([], [0], []), ([], [], records)):
                rule = rule_type()
                rule.Backtrack, rule.Input, rule.LookAhead = backtrack, inputs, lookahead
                setattr(rule, records_attr, adjustments)
                rules.append(rule)
        setattr(class_set, rules_attr, rules)
        sets[classes[first]] = class_set
    setattr(sub, sets_attr, sets)
    return sub


def _context_subtables(rows, glyph_map, *, positioning=False):
    """Bound inner offsets, which are still 16-bit under an extension lookup."""
    batch, estimated = [], 0
    for before, records in rows:
        # Three rule records and a conservative charge for ClassDef/coverage.
        weight = 42 + 16 * len(before) + 4 * len(records)
        if batch and estimated + weight > 46000:
            yield _subtable(batch, glyph_map, positioning=positioning)
            batch, estimated = [], 0
        batch.append((before, records))
        estimated += weight
    if batch:
        yield _subtable(batch, glyph_map, positioning=positioning)


def _gsub(font, rules):
    from fontTools.otlLib.builder import buildLookup, buildSingleSubstSubtable
    from fontTools.ttLib.tables import otTables as ot

    table = font["GSUB"].table
    original_count = len(table.LookupList.Lookup)
    glyph_map = font.getReverseGlyphMap()
    by_length, moves, pairs = defaultdict(list), [], {}
    for before, after in sorted(rules.items()):
        records = []
        for i, (source, dest) in enumerate(zip(before, after, strict=True)):
            if source == dest:
                continue
            key = (source, dest)
            if key not in pairs:
                index = next((i for i, move in enumerate(moves) if source not in move), len(moves))
                if index == len(moves):
                    moves.append({})
                moves[index][source] = dest
                pairs[key] = original_count + index
            record = ot.SubstLookupRecord()
            record.SequenceIndex, record.LookupListIndex = i, pairs[key]
            records.append(record)
        by_length[len(before)].append((before, records))
    lookups = [buildLookup([buildSingleSubstSubtable(move)], table="GSUB") for move in moves]
    roots = []
    # A guard for a shorter exact name must not suppress a registered
    # longer name with that prefix. Keep each length in its own lookup.
    for length in sorted(by_length, reverse=True):
        roots.append(original_count + len(lookups))
        subtables = list(_context_subtables(by_length[length], glyph_map))
        lookups.append(buildLookup(subtables, table="GSUB", extension=True))
    serif._append_lookups(table, "calt", lookups, roots)


def compile_plans(state: Expanded, plans: Mapping[str, Plan]) -> bytes:
    """Compile one candidate from a shared set of outline variants."""
    rules = {}
    for text, plan in plans.items():
        _require((text, plan) in state.rules, f"Title plan was not expanded: {text!r}")
        before, after = state.rules[text, plan]
        _require(before not in rules or rules[before] == after, f"Conflicting cmap sequences: {text!r}")
        rules[before] = after
    rules = {before: after for before, after in rules.items() if before != after}
    if not rules:
        return state.control
    used = {glyph for after in rules.values() for glyph in after}
    positioning = {name: value for name, value in state.positioning.items() if name in used}
    with _open(state.outlines) as font:
        font.setGlyphOrder(list(state.glyph_order))
        _gsub(font, rules)
        if positioning:
            serif._install_gpos(font, positioning)
        blob = _save(font)
    with _open(state.outlines) as source, _open(blob) as saved:
        for tag in ("CFF ", "cmap", "hmtx", "vmtx", "VORG"):
            _require(source.reader[tag] == saved.reader[tag], f"Layout compilation changed {tag}")
    return blob


def build(control: bytes, plans: Mapping[str, Plan]) -> bytes:
    return compile_plans(expand(control, [plans]), plans)
