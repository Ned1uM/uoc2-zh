"""Name and audit Alpha 3 faces without altering Alpha 1 or Alpha 2 verifiers."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

PARENT = Path(__file__).resolve().parents[1]
if str(PARENT) not in sys.path:
    sys.path.insert(0, str(PARENT))

import d2_font as d2
import d2_identity as a1
from a2.a2_suffix import TURN


INFO = "UoC2D2Info3"
BOLD = {"UoC2D2Obj3", "UoC2D2Bonus3", "UoC2D2Score3"}
SHARED = {"UoC2D2Obj3", INFO}
MODIFICATIONS = d2.MODIFICATIONS.replace("Alpha 1", "Alpha 3")


def _names(family):
    if family not in BOLD and family != INFO:
        raise ValueError(f"Unexpected D2 Alpha 3 family {family!r}")
    weight = "Regular" if family == INFO else "Bold"
    ps, full = f"{family}-{weight}", f"{family} {weight}"
    return {1: family, 3: ps + "-Alpha3", 4: full, 5: "Version 0.3", 6: ps,
            16: family, 18: full, 20: ps, 21: family, 25: ps}


def _notice(family):
    return MODIFICATIONS + (" Adjusted spacing for whole turn labels." if family in SHARED else "")


def rename(face, family):
    """Rename an in-memory Alpha 1 control or finished description, exactly once."""
    ids = _names(family)
    cff = face["CFF "].cff
    top, previous = cff.topDictIndex[0], cff.fontNames[0]
    if previous not in {f"{name}-{top.Weight}" for name in d2.FAMILIES} or ids[6] != f"{family}-{top.Weight}":
        raise ValueError(f"{family}: expected a matching Alpha 1 source")
    for record in face["name"].names:
        if record.nameID in ids:
            record.string = ids[record.nameID]
        elif record.nameID == 10:
            text = record.toUnicode()
            if not text.endswith(d2.MODIFICATIONS):
                raise ValueError("Missing Alpha 1 derivative notice")
            record.string = text.removesuffix(d2.MODIFICATIONS) + _notice(family)
    cff.fontNames[0] = ids[6]
    top.FamilyName, top.FullName, top.version = family, ids[4], "0.3"
    for fd in top.FDArray:
        fd.FontName = fd.FontName.replace(previous, ids[6], 1)
    face["head"].fontRevision = 0.3
    return face


def _identity(old, new, family, weight):
    names = _names(family)
    expected = [(key, *locale, names.get(key, text) + (_notice(family) if key == 10 else ""))
                for key, *locale, text in a1._names(old)]
    cff = new["CFF "].cff
    top = cff.topDictIndex[0]
    if (a1._names(new) != sorted(expected) or cff.fontNames != [names[6]]
            or (top.FamilyName, top.FullName, top.Weight) != (family, names[4], weight)
            or top.Notice != old["CFF "].cff.topDictIndex[0].Notice
            or top.version != "0.3" or new["head"].fontRevision != round(0.3 * 65536) / 65536
            or any(not fd.FontName.startswith(names[6] + "-") for fd in top.FDArray)):
        raise ValueError(f"{family}: name, CFF revision, attribution or license mismatch")
    return names[6]


def _adapter():
    # Use the Alpha 2 metrics, cmap/UVS and inventory audit with a private identity policy.
    spec = spec_from_file_location("_a3_font_audit", PARENT / "a2/a2_identity.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    module.BOLD, module.TIME, module._identity = BOLD, INFO, _identity
    return module


_audit = _adapter()


def _contexts(table, feature, lookup_type):
    # The source has ordinary calt/kern rules too. Only count added contextual
    # extension lookups that are referenced by the corresponding feature.
    for index in d2.serif._feature_indexes(table, feature):
        for sub in table.LookupList.Lookup[index].SubTable:
            if getattr(sub, "ExtensionLookupType", None) == lookup_type:
                yield sub.ExtSubTable


def _substitutions(face, kept):
    table = face["GSUB"].table
    moves = set()
    for sub in _contexts(table, "calt", 6):
        # Alpha 1 counter compaction uses format 3. Whole names use format 2.
        rules = ([sub] if sub.Format == 3 else
                 [r for group in sub.ChainSubClassSet if group for r in group.ChainSubClassRule])
        for rule in rules:
            moves.update(rec.LookupListIndex for rec in rule.SubstLookupRecord)
    outputs = {g for i in moves for sub in table.LookupList.Lookup[i].SubTable
               for g in getattr(sub, "ExtSubTable", sub).mapping.values()}
    if not outputs or outputs != set(face.getGlyphOrder()[kept:]):
        raise ValueError("Missing or disconnected contextual Alpha 3 substitutions")
    return len(moves)


def _turns(face):
    table = face["GPOS"].table
    cmap = face.getBestCmap()
    chars = {cmap[ord(c)]: c for c in " （第0123456789回合）"}
    labels = set()
    for sub in _contexts(table, "kern", 8):
        classes = {i: chars[g] for g, i in sub.InputClassDef.classDefs.items()}
        for i, group in enumerate(sub.ChainPosClassSet):
            if not group:
                continue
            for rule in group.ChainPosClassRule:
                if not rule.PosLookupRecord:
                    continue
                label = "".join(classes[c] for c in (i, *rule.Input))
                positions = [j for j, ch in enumerate(label) if ch in " （）"]
                if (not TURN.fullmatch(label) or label in labels
                        or [r.SequenceIndex for r in rule.PosLookupRecord] != positions):
                    raise ValueError(f"Unexpected deadline positioning on {label!r}")
                for rec in rule.PosLookupRecord:
                    move = table.LookupList.Lookup[rec.LookupListIndex]
                    glyph = cmap[ord(label[rec.SequenceIndex])]
                    if (move.LookupType != 1 or len(move.SubTable) != 1
                            or move.SubTable[0].Coverage.glyphs != [glyph]
                            or move.SubTable[0].Format != 1 or move.SubTable[0].Value.XAdvance >= 0):
                        raise ValueError(f"Inactive deadline spacing on {label!r}")
                labels.add(label)
    return len(labels)


def validate(source: Path, binary: bytes, family: str) -> dict:
    _names(family)
    result = _audit.validate(source, binary, family)
    with d2.serif._open(binary) as face:
        result["contextual_substitutions"] = _substitutions(face, result["retained_metrics"])
        result["deadline_labels"] = _turns(face)
        if bool(result["deadline_labels"]) != (family in SHARED):
            raise ValueError(f"{family}: deadline rules must be present only on the two shared faces")
    return result
