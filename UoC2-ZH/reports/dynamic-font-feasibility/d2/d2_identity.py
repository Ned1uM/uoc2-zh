"""Audit each final D2 font against its pinned source, without rebuilding it."""
from hashlib import sha256
from pathlib import Path

import d2_font as d2


def _names(font, replacements=None):
    """Include every language and platform record, including copyright and OFL."""
    rows = []
    for record in font["name"].names:
        text = record.toUnicode()
        if replacements:
            text = replacements.get(record.nameID, text)
            if record.nameID == 10:
                text += d2.MODIFICATIONS
        rows.append((record.nameID, record.platformID, record.platEncID, record.langID, text))
    return sorted(rows)


def validate(source: Path, binary: bytes, family: str) -> dict:
    if family not in d2.FAMILIES:
        raise ValueError(f"Unexpected D2 family {family!r}")
    regular = family == d2.DESCRIPTION
    weight = "Regular" if regular else "Bold"
    expected = d2.REGULAR_SHA256 if regular else d2.serif.SOURCE_SHA256
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"{family}: incorrect source for {weight}")
    ps = f"{family}-{weight}"
    full = f"{family} {weight}"
    renamed = {1: family, 3: ps + "-Alpha1", 4: full, 5: "Version 0.1", 6: ps}
    with d2.serif._open(raw) as old, d2.serif._open(binary) as new:
        if _names(new) != _names(old, renamed):
            raise ValueError(f"{family}: unexpected name, attribution or license record")
        cff = new["CFF "].cff
        top, original = cff.topDictIndex[0], old["CFF "].cff.topDictIndex[0]
        if (cff.fontNames != [ps] or top.FamilyName != family or top.FullName != full
                or top.version != "0.1" or top.Weight != weight or top.Notice != original.Notice
                or any(not fd.FontName.startswith(ps + "-") for fd in top.FDArray)):
            raise ValueError(f"{family}: CFF identity or notice differs")

        signature = d2.serif._cmap_signature(old)
        if signature != d2.serif._cmap_signature(new):
            raise ValueError(f"{family}: code point or variation mapping changed")
        uvs = [glyph for _, _, fmt, _, table in signature if fmt == 14
               for entries in table.values() for _, glyph in entries]
        # The builder appends new outlines after the retained original CIDs.
        kept = d2.serif.MAX_GLYPHS - d2.subset.CAPACITY
        order = new.getGlyphOrder()
        retained = set(order[:kept])
        if (not kept <= len(order) == new["maxp"].numGlyphs <= d2.serif.MAX_GLYPHS
                or len(set(order)) != len(order) or not retained.issuperset(old.getBestCmap().values())
                or not retained.issuperset(g for g in uvs if g is not None)):
            raise ValueError(f"{family}: unexpected glyph inventory")

        # Only the last two bytes of hhea and vhea encode metric record counts.
        if (new.getTableData("OS/2") != old.getTableData("OS/2")
                or any(new.getTableData(tag)[:-2] != old.getTableData(tag)[:-2] for tag in ("hhea", "vhea"))
                or new["head"].unitsPerEm != old["head"].unitsPerEm
                or new["head"].macStyle != old["head"].macStyle
                or new["VORG"].defaultVertOriginY != old["VORG"].defaultVertOriginY):
            raise ValueError(f"{family}: face weight or line metrics changed")
        for tag in ("hmtx", "vmtx", "VORG"):
            a, b = old[tag], new[tag]
            if any(a[g] != b[g] for g in retained):
                raise ValueError(f"{family}: {tag} changed on a retained source glyph")
        return dict(postscript=ps, source_sha256=expected, sha256=sha256(binary).hexdigest(),
                    weight=new["OS/2"].usWeightClass, codepoints=len(new.getBestCmap()),
                    uvs_entries=len(uvs), retained_metrics=kept, variants=len(order)-kept,
                    license_preserved=True, line_metrics_preserved=True)
