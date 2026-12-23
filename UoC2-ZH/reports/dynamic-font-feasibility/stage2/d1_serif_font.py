"""Create a same-source CID CFF title font and select scales by complete text."""

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from types import MappingProxyType


SOURCE_SHA256 = "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b"
FAMILY = "UoC2D1Serif"
POSTSCRIPT = FAMILY + "-Bold"
CODEPOINTS = 43029
MAX_GLYPHS = 65535
BASE_SIZE = 22
PUNCTUATION = "“”（）"
CONTROL = (BASE_SIZE, False)

Plan = tuple[int, bool]
Variant = tuple[str, int, bool]


@dataclass(frozen=True)
class Expanded:
    """A reusable outline inventory for a set of candidate plans."""

    control: bytes
    outlines: bytes
    glyph_order: tuple[str, ...]
    variants: Mapping[Variant, str]
    rules: Mapping[tuple[str, Plan], tuple[tuple[str, ...], tuple[str, ...]]]
    positioning: Mapping[str, tuple[int, int]]


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _open(data):
    from fontTools.ttLib import TTFont

    return TTFont(BytesIO(data), lazy=True, recalcBBoxes=False, recalcTimestamp=False)


def _save(font):
    stream = BytesIO()
    font.save(stream, reorderTables=False)
    return stream.getvalue()


def _cmap_signature(font):
    return [(item.platformID, item.platEncID, item.format, item.language,
             item.uvsDict if item.format == 14 else item.cmap) for item in font["cmap"].tables]


def _rename(font):
    names = font["name"]
    values = {1: FAMILY, 3: POSTSCRIPT + "-Alpha2", 4: FAMILY + " Bold",
              5: "Version 0.2", 6: POSTSCRIPT, 16: FAMILY, 18: FAMILY + " Bold",
              20: POSTSCRIPT, 21: FAMILY, 25: POSTSCRIPT}
    for rec in names.names:
        if rec.nameID in values:
            rec.string = values[rec.nameID]
        elif rec.nameID == 10:
            rec.string = rec.toUnicode() + " Modified for UoC2 D1 Alpha 2 from the 1.001 source."
    cff = font["CFF "].cff
    top = cff.topDictIndex[0]
    source_ps = cff.fontNames[0]
    cff.fontNames[0] = POSTSCRIPT
    top.FamilyName, top.FullName = FAMILY, FAMILY + " Bold"
    for fd in top.FDArray:
        fd.FontName = fd.FontName.replace(source_ps, POSTSCRIPT, 1)


def subset(source: bytes) -> bytes:
    """Retain the source Unicode mappings, layout closure and original hints."""
    from fontTools import subset as ft_subset

    _require(sha256(source).hexdigest() == SOURCE_SHA256, "Expected the pinned 1.001 source font")
    with _open(source) as font:
        cmap = _cmap_signature(font)
        requested = set(font.getBestCmap())
        empty_subtables = []
        for table in font["cmap"].tables:
            if table.format == 14:
                requested.update(table.uvsDict)
                for variations in table.uvsDict.values():
                    requested.update(cp for cp, _ in variations)
            else:
                requested.update(table.cmap)
                if not table.cmap:
                    empty_subtables.append(table)
        options = ft_subset.Options(layout_features=["*"], name_IDs=["*"], name_languages=["*"],
                                    name_legacy=True, legacy_cmap=True, symbol_cmap=True,
                                    notdef_outline=True, prune_unicode_ranges=False,
                                    prune_codepage_ranges=False)
        subsetter = ft_subset.Subsetter(options=options)
        subsetter.populate(unicodes=requested)
        subsetter.subset(font)
        # FontTools drops an empty Macintosh format-6 source record.
        font["cmap"].tables.extend(table for table in empty_subtables if table not in font["cmap"].tables)
        _rename(font)
        blob = _save(font)
    with _open(blob) as result:
        _require(_cmap_signature(result) == cmap and len(result.getBestCmap()) == CODEPOINTS,
                 "Subset changed a source cmap")
        _require(0 < len(result.getGlyphOrder()) < MAX_GLYPHS and
                 result["maxp"].numGlyphs == len(result.getGlyphOrder()), "No usable CID headroom")
    return blob


def _feature_indexes(table, tag):
    return sorted({i for rec in table.FeatureList.FeatureRecord if rec.FeatureTag == tag
                   for i in rec.Feature.LookupListIndex})


def _halt_values(font, glyphs):
    """Read the four horizontal single-position records from the source."""
    table = font["GPOS"].table
    values = {}
    for index in _feature_indexes(table, "halt"):
        for sub in table.LookupList.Lookup[index].SubTable:
            if hasattr(sub, "ExtSubTable"):
                sub = sub.ExtSubTable
            for pos, glyph in enumerate(sub.Coverage.glyphs):
                if glyph in glyphs:
                    value = sub.Value if sub.Format == 1 else sub.Value[pos]
                    _require(set(vars(value)) <= {"XPlacement", "XAdvance"},
                             "Unexpected source half-width positioning")
                    values[glyph] = getattr(value, "XPlacement", 0), value.XAdvance
    _require(values.keys() == glyphs and all(advance < 0 for _, advance in values.values()),
             "Expected four source half-width punctuation records")
    return values


def _plan(text, plan, cmap):
    _require(isinstance(text, str) and bool(text) and text.strip() and
             all(ord(ch) >= 32 and ord(ch) in cmap and cmap[ord(ch)] != ".notdef" for ch in text),
             f"Invalid or unmapped title {text!r}")
    _require(isinstance(plan, tuple) and len(plan) == 2 and type(plan[0]) is int and
             14 <= plan[0] <= BASE_SIZE and type(plan[1]) is bool, f"Invalid plan for {text!r}")
    return tuple(cmap[ord(ch)] for ch in text)


def _append_variants(font, specs, halts):
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen

    order = font.getGlyphOrder().copy()
    top = font["CFF "].cff.topDictIndex[0]
    strings = top.CharStrings
    _require(hasattr(top, "ROS") and strings.charStringsAreIndexed and
             len(top.FDSelect) == len(order), "Expected indexed CID CFF with FDSelect")
    available = (f"cid{i:05d}" for i in range(1, min(top.CIDCount, 65536)))
    used = set(order)
    free = (name for name in available if name not in used)
    _require(len(order) + len(specs) <= MAX_GLYPHS, "Insufficient glyph slots for the selected variants")
    glyph_set = font.getGlyphSet()
    hmtx, vmtx = font["hmtx"].metrics, font["vmtx"].metrics
    vorg = font["VORG"]
    variants, positioning = {}, {}
    # Han ascends to 880 and descends to -120 in this 1000-unit design.
    pivot = vorg.defaultVertOriginY - font["head"].unitsPerEm / 2
    for glyph, size, half in sorted(specs):
        alias = next(free)
        fd_id = top.FDSelect[font.getGlyphID(glyph)]
        private = top.FDArray[fd_id].Private
        ratio = size / BASE_SIZE
        advance, bearing = hmtx[glyph]
        if size == BASE_SIZE:
            # GPOS positions the alternate without changing its outline. Preserve
            # the original hinted Type 2 program and its unpositioned metrics.
            charstring = strings[glyph]
            hmtx[alias] = advance, bearing
            vmtx[alias] = vmtx[glyph]
        else:
            advance = otRound(advance * ratio)
            width = None if advance == private.defaultWidthX else advance - private.nominalWidthX
            pen = T2CharStringPen(width, glyph_set)
            transform = Transform(xx=ratio, yy=ratio, dy=pivot * (1 - ratio))
            glyph_set[glyph].draw(TransformPen(pen, transform))
            charstring = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs)
            bounds = BoundsPen(glyph_set)
            charstring.draw(bounds)
            lsb, top_bearing = (otRound(bounds.bounds[0]), otRound(vorg[glyph] - bounds.bounds[3])) \
                if bounds.bounds is not None else (otRound(bearing * ratio), vmtx[glyph][1])
            hmtx[alias] = advance, lsb
            vmtx[alias] = vmtx[glyph][0], top_bearing
        vorg[alias] = vorg[glyph]
        strings.charStrings[alias] = len(strings.charStringsIndex)
        strings.charStringsIndex.append(charstring)
        top.FDSelect.append(fd_id)
        order.append(alias)
        variants[glyph, size, half] = alias
        if half:
            x, advance_delta = halts[glyph]
            positioning[alias] = otRound(x * ratio), otRound(advance_delta * ratio)
    top.charset = order
    top.numGlyphs = len(order)
    font.setGlyphOrder(order)
    font["maxp"].numGlyphs = len(order)
    return tuple(order), variants, positioning


def expand(control: bytes, candidates: Iterable[Mapping[str, Plan]], *, postscript=POSTSCRIPT) -> Expanded:
    """Add the union of the requested variants once, leaving source rules intact."""
    with _open(control) as font:
        cmap = font.getBestCmap()
        _require(len(cmap) == CODEPOINTS and font["name"].getDebugName(6) == postscript,
                 "Use the same-source control from subset()")
        punctuation = {cmap[ord(ch)] for ch in PUNCTUATION}
        specs, choices = set(), {}
        for plans in candidates:
            for text, plan in plans.items():
                sequence = _plan(text, plan, cmap)
                size, half = plan
                keys = [(glyph, size, half and glyph in punctuation) for glyph in sequence]
                # The automatic leading space keeps its full advance at every scale.
                if text.startswith(" "):
                    keys[0] = (sequence[0], *CONTROL)
                choices[text, plan] = sequence, keys
                specs.update(key for key in keys if key[1:] != CONTROL)
        if specs:
            halts = _halt_values(font, punctuation) if any(k[2] for k in specs) else {}
            order, variants, positioning = _append_variants(font, specs, halts)
            outlines = _save(font)
            with _open(outlines) as saved:
                top = saved["CFF "].cff.topDictIndex[0]
                _require(tuple(saved.getGlyphOrder()) == order and len(top.FDSelect) == len(order) and
                         len(top.CharStrings) == len(order) == saved["maxp"].numGlyphs and
                         saved.getBestCmap() == cmap, "Saved CID outline inventory is inconsistent")
        else:
            order, variants, positioning = tuple(font.getGlyphOrder()), {}, {}
            outlines = control
    rules = {(text, plan): (sequence, tuple(variants.get(key, key[0]) for key in keys))
             for (text, plan), (sequence, keys) in choices.items()}
    return Expanded(control, outlines, order, MappingProxyType(variants), MappingProxyType(rules),
                    MappingProxyType(positioning))


def _append_lookups(table, tag, lookups, roots):
    table.LookupList.Lookup.extend(lookups)
    table.LookupList.LookupCount = len(table.LookupList.Lookup)
    features = [record.Feature for record in table.FeatureList.FeatureRecord if record.FeatureTag == tag]
    _require(features, f"No source {tag} feature")
    for feature in features:
        feature.LookupListIndex = [*feature.LookupListIndex, *roots]
        feature.LookupCount = len(feature.LookupListIndex)


def _install_gsub(font, rules):
    from fontTools.otlLib.builder import buildCoverage, buildLookup, buildSingleSubstSubtable
    from fontTools.ttLib.tables import otTables as ot

    table = font["GSUB"].table
    original_count = len(table.LookupList.Lookup)
    glyph_map = font.getReverseGlyphMap()
    any_glyph = buildCoverage(glyph_map, glyph_map)

    def context(before, records, *, left=False, right=False):
        sub = ot.ChainContextSubst()
        sub.Format = 3
        sub.BacktrackCoverage = [any_glyph] if left else []
        sub.InputCoverage = [buildCoverage([glyph], glyph_map) for glyph in before]
        sub.LookAheadCoverage = [any_glyph] if right else []
        sub.SubstLookupRecord = records
        return sub

    substitutions, by_length = {}, defaultdict(list)
    for before, after in sorted(rules.items()):
        records = []
        for position, (source, target) in enumerate(zip(before, after, strict=True)):
            if source == target:
                continue
            record = ot.SubstLookupRecord()
            record.SequenceIndex = position
            record.LookupListIndex = original_count + substitutions.setdefault((source, target), len(substitutions))
            records.append(record)
        by_length[len(before)].append((before, records))

    lookups = [buildLookup([buildSingleSubstSubtable({source: target})], table="GSUB")
               for source, target in substitutions]
    roots = []
    for _, rules_of_length in sorted(by_length.items(), reverse=True):
        subtables = [context(before, [], **{side: True}) for before, _ in rules_of_length
                     for side in ("left", "right")]
        subtables.extend(context(before, records) for before, records in rules_of_length)
        roots.append(original_count + len(lookups))
        lookups.append(buildLookup(subtables, table="GSUB", extension=True))
    _append_lookups(table, "calt", lookups, roots)


def _install_gpos(font, positioning):
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue

    values = {name: buildValue({"XPlacement": offset, "XAdvance": advance})
              for name, (offset, advance) in positioning.items()}
    table = font["GPOS"].table
    lookup = buildLookup(buildSinglePos(values, font.getReverseGlyphMap()), table="GPOS")
    _append_lookups(table, "kern", [lookup], [len(table.LookupList.Lookup)])


def compile_plans(state: Expanded, plans: Mapping[str, Plan]) -> bytes:
    """Apply one candidate to the shared outlines using native GSUB/GPOS only."""
    rules = {}
    for text, plan in plans.items():
        _require((text, plan) in state.rules, f"Title plan was not expanded: {text!r}")
        before, after = state.rules[text, plan]
        _require(before not in rules or rules[before] == after, f"Identical cmap sequences: {text!r}")
        rules[before] = after
    active = {before: after for before, after in rules.items() if before != after}
    if not active:
        return state.control
    used = {glyph for after in active.values() for glyph in after}
    positioning = {name: value for name, value in state.positioning.items() if name in used}
    with _open(state.outlines) as font:
        # Preload the known order without decoding and recompiling the CFF.
        font.setGlyphOrder(list(state.glyph_order))
        _install_gsub(font, active)
        if positioning:
            _install_gpos(font, positioning)
        blob = _save(font)
    with _open(state.outlines) as expanded, _open(blob) as saved:
        for name in ("CFF ", "cmap", "hmtx", "vmtx", "VORG"):
            _require(expanded.reader[name] == saved.reader[name], f"Layout compilation changed {name}")
    return blob


def build(control: bytes, plans: Mapping[str, Plan]) -> bytes:
    """Build a candidate when its outline variants are not shared with other plans."""
    return compile_plans(expand(control, [plans]), plans)
