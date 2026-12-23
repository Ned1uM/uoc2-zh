"""D1 Alpha 3 CID CFF control and whole-title variants from Noto Serif 1.001."""

from collections import defaultdict
from hashlib import sha256

import d1_serif_font as serif
import d1_serif_roster_font as roster


FAMILY = "UoC2D1Serif3"
POSTSCRIPT = FAMILY + "-Bold"
VERSION = "0.3"
CAPACITY = 2500
_REGIONAL = {37: ("JAN ", 493), 38: ("KOR ", 394)}
_require = serif._require


def _references(table, glyph_order):
    """Collect glyph and contextual lookup references in an OpenType table."""
    from fontTools.ttLib.tables.otBase import BaseTable
    from fontTools.ttLib.tables.otTables import SubstLookupRecord

    glyphs, lookups = set(), set()

    def visit(node):
        if isinstance(node, str):
            if node in glyph_order:
                glyphs.add(node)
        elif isinstance(node, BaseTable):
            node.ensureDecompiled()
            if isinstance(node, SubstLookupRecord):
                lookups.add(node.LookupListIndex)
            for child in vars(node).values():
                visit(child)
        elif isinstance(node, dict):
            for key, value in node.items():
                visit(key)
                visit(value)
        elif isinstance(node, (list, tuple)):
            for child in node:
                visit(child)

    visit(table)
    return glyphs, lookups


def _reachable_features(table):
    features = table.FeatureList.FeatureRecord
    users = defaultdict(set)
    for script in table.ScriptList.ScriptRecord:
        languages = [(r.LangSysTag, r.LangSys) for r in script.Script.LangSysRecord]
        if script.Script.DefaultLangSys is not None:
            languages.append(("dflt", script.Script.DefaultLangSys))
        for language, spec in languages:
            indices = set(spec.FeatureIndex)
            if spec.ReqFeatureIndex != 0xFFFF:
                indices.add(spec.ReqFeatureIndex)
            for index in indices:
                feature = features[index]
                for lookup in feature.Feature.LookupListIndex:
                    users[lookup].add((script.ScriptTag, language, feature.FeatureTag))
    return users


def _unmapped_regionals(font):
    """Find alternates seen only in one non-SC locale's Han substitution."""
    cmap = serif._cmap_signature(font)
    mapped = set()
    for _, _, fmt, _, values in cmap:
        if fmt == 14:
            mapped.update(g for rows in values.values() for _, g in rows if g is not None)
        else:
            mapped.update(values.values())
    han = {g for cp, g in font.getBestCmap().items()
           if 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF}
    all_glyphs = set(font.getGlyphOrder())
    gsub = font["GSUB"].table
    lookups = gsub.LookupList.Lookup
    users = _reachable_features(gsub)
    protected, replacements = mapped | {".notdef"}, defaultdict(list)
    for i, lookup in enumerate(lookups):
        glyphs, nested = _references(lookup, all_glyphs)
        _require(not nested.intersection(_REGIONAL), "Context unexpectedly reaches a regional lookup")
        if i not in _REGIONAL:
            protected.update(glyphs)
            continue
        language, _ = _REGIONAL[i]
        expected = {(script, language, "locl") for script in ("hang", "hani", "kana", "latn")}
        _require(lookup.LookupType == 7 and users[i] == expected, "Changed regional lookup scope")
        for extension in lookup.SubTable:
            _require(extension.ExtensionLookupType == 1, "Expected regional single substitution")
            for before, after in extension.ExtSubTable.mapping.items():
                replacements[after].append((i, before))
    for tag in ("GPOS", "GDEF", "BASE"):
        if tag in font:
            protected.update(_references(font[tag].table, all_glyphs)[0])
    result = {i: set() for i in _REGIONAL}
    for glyph, uses in replacements.items():
        regional = {i for i, _ in uses}
        if glyph not in protected and len(regional) == 1 and all(before in han for _, before in uses):
            result[uses[0][0]].add(glyph)
    for i, removed in result.items():
        _require(len(removed) == _REGIONAL[i][1], f"Unexpected count of independent alternates in {i}")
    return result


def _rename(font, *, family=FAMILY, version=VERSION, alpha=3):
    postscript = family + "-Bold"
    values = {1: family, 3: postscript + f"-Alpha{alpha}", 4: family + " Bold", 5: f"Version {version}",
              6: postscript, 16: family, 18: family + " Bold", 20: postscript, 21: family, 25: postscript}
    for rec in font["name"].names:
        if rec.nameID in values:
            rec.string = values[rec.nameID]
        elif rec.nameID == 10:
            rec.string = rec.toUnicode() + (
                f" Modified for UoC2 D1 Alpha {alpha} from the 1.001 source."
                " Removed 887 unencoded Japanese and Korean localized Han alternates."
            )
    cff = font["CFF "].cff
    top = cff.topDictIndex[0]
    source_ps = cff.fontNames[0]
    cff.fontNames[0] = postscript
    top.FamilyName, top.FullName, top.version = family, family + " Bold", version
    for fd in top.FDArray:
        fd.FontName = fd.FontName.replace(source_ps, postscript, 1)
    font["head"].fontRevision = float(version)


def subset(source: bytes, *, family=FAMILY, version=VERSION, alpha=3) -> bytes:
    """Keep every mapped character and preserve all shared and SC glyph forms."""
    from fontTools import subset as ft_subset

    _require(sha256(source).hexdigest() == serif.SOURCE_SHA256, "Expected the pinned 1.001 source font")
    with serif._open(source) as font:
        cmap = serif._cmap_signature(font)
        regional = _unmapped_regionals(font)
        for i, removed in regional.items():
            lookup = font["GSUB"].table.LookupList.Lookup[i]
            for extension in lookup.SubTable:
                sub = extension.ExtSubTable
                sub.mapping = {before: after for before, after in sub.mapping.items() if after not in removed}

        unicodes, empty = set(), []
        for table in font["cmap"].tables:
            if table.format == 14:
                unicodes.update(table.uvsDict)
                unicodes.update(cp for rows in table.uvsDict.values() for cp, _ in rows)
            elif table.cmap:
                unicodes.update(table.cmap)
            else:
                empty.append(table)
        options = ft_subset.Options(layout_features=["*"], name_IDs=["*"], name_languages=["*"],
                                    name_legacy=True, legacy_cmap=True, symbol_cmap=True,
                                    notdef_outline=True, prune_unicode_ranges=False,
                                    prune_codepage_ranges=False)
        subsetter = ft_subset.Subsetter(options=options)
        subsetter.populate(unicodes=unicodes)
        subsetter.subset(font)
        font["cmap"].tables.extend(t for t in empty if t not in font["cmap"].tables)
        _rename(font, family=family, version=version, alpha=alpha)
        blob = serif._save(font)
    with serif._open(blob) as built:
        _require(serif._cmap_signature(built) == cmap and len(built.getBestCmap()) == serif.CODEPOINTS,
                 "Alpha 3 subset changed a Unicode or UVS mapping")
        order = set(built.getGlyphOrder())
        _require(serif.MAX_GLYPHS - len(order) == CAPACITY and len(order) == built["maxp"].numGlyphs,
                 "Unexpected saved Alpha 3 capacity")
        _require(not any(order.intersection(removed) for removed in regional.values()),
                 "An independent regional alternate survived subsetting")
    return blob


def expand(control, candidates):
    return roster.expand(control, candidates, postscript=POSTSCRIPT)


def compile_plans(state, plans):
    return roster.compile_plans(state, plans)


def build(control, plans):
    return compile_plans(expand(control, [plans]), plans)
