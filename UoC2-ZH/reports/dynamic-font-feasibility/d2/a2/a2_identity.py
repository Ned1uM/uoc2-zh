"""Check Alpha 2 identities on the final binaries, including GPOS-only faces."""
from hashlib import sha256
from pathlib import Path
import sys

PARENT = Path(__file__).resolve().parents[1]
if str(PARENT) not in sys.path:
    sys.path.insert(0, str(PARENT))

import d2_font as d2
import d2_identity as a1


BOLD = {"UoC2D2Obj2", "UoC2D2Bonus2", "UoC2D2Score2", "UoC2D2Turn2"}
TIME = "UoC2D2Time2"
MODIFICATIONS = d2.MODIFICATIONS.replace("Alpha 1", "Alpha 2")
DESC_SHA256 = "2292005ce66f640ea43281b079364ead05e874972d24f72eeac149b485dcb244"


def _identity(old, new, family, weight):
    ps, full = f"{family}-{weight}", f"{family} {weight}"
    changes = {1: family, 3: ps + "-Alpha2", 4: full, 5: "Version 0.2", 6: ps}
    expected = [(key, *locale, changes.get(key, text) + (MODIFICATIONS if key == 10 else ""))
                for key, *locale, text in a1._names(old)]
    if a1._names(new) != sorted(expected):
        raise ValueError(f"{family}: name, modification notice or license mismatch")
    cff = new["CFF "].cff
    top = cff.topDictIndex[0]
    if (cff.fontNames != [ps] or (top.FamilyName, top.FullName, top.Weight) != (family, full, weight)
            or top.Notice != old["CFF "].cff.topDictIndex[0].Notice
            or top.version != "0.2" or new["head"].fontRevision != round(0.2 * 65536) / 65536
            or any(not fd.FontName.startswith(ps + "-") for fd in top.FDArray)):
        raise ValueError(f"{family}: CFF naming, revision or notice mismatch")
    return ps


def _line_metrics(font):
    # The last two bytes of each header count metric records after subsetting.
    return (font.getTableData("OS/2"), font.getTableData("hhea")[:-2], font.getTableData("vhea")[:-2],
            font["head"].unitsPerEm, font["head"].macStyle, font["VORG"].defaultVertOriginY)


def validate(source: Path, binary: bytes, family: str) -> dict:
    if family == d2.DESCRIPTION:
        result = a1.validate(source, binary, family)
        if result["sha256"] != DESC_SHA256:
            raise ValueError("The archived Alpha 1 description font must be reused byte for byte")
        return result
    if family not in BOLD and family != TIME:
        raise ValueError(f"Unknown Alpha 2 family {family!r}")
    weight, digest = ("Regular", d2.REGULAR_SHA256) if family == TIME else ("Bold", d2.serif.SOURCE_SHA256)
    raw = source.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"{family}: wrong {weight} source")
    with d2.serif._open(raw) as old, d2.serif._open(binary) as new:
        ps = _identity(old, new, family, weight)
        maps = d2.serif._cmap_signature(old)
        if maps != d2.serif._cmap_signature(new) or _line_metrics(new) != _line_metrics(old):
            raise ValueError(f"{family}: mapping, variation sequence or line metrics changed")
        kept = d2.serif.MAX_GLYPHS - d2.subset.CAPACITY
        order = new.getGlyphOrder()
        retained = set(order[:kept])
        uvs = [g for _, _, fmt, _, m in maps if fmt == 14 for rows in m.values() for _, g in rows]
        if (not kept <= len(order) == new["maxp"].numGlyphs <= d2.serif.MAX_GLYPHS
                or len(set(order)) != len(order) or not retained.issuperset(g for g in uvs if g is not None)
                or any(not retained.issuperset(m.values()) for _, _, fmt, _, m in maps if fmt != 14)):
            raise ValueError(f"{family}: source glyph coverage changed")
        for tag in ("hmtx", "vmtx", "VORG"):
            before, after = old[tag], new[tag]
            if any(before[g] != after[g] for g in retained):
                raise ValueError(f"{family}: {tag} changed on a retained source glyph")
        return dict(postscript=ps, source_sha256=digest, sha256=sha256(binary).hexdigest(),
                    weight=new["OS/2"].usWeightClass, codepoints=len(new.getBestCmap()),
                    uvs_entries=len(uvs), retained_metrics=kept, variants=len(order) - kept,
                    license_preserved=True, line_metrics_preserved=True)
