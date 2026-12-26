"""Keep the three approved A3 layouts and give all A4 derivatives their own identities."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

import a4_mount

ROOT = Path(__file__).resolve().parents[1]
for directory in (ROOT, ROOT / "a3", ROOT / "a2", ROOT.parent / "stage2"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import a3_identity as prior
import d2_font
import d2_identity

INFO = a4_mount.D2["score.objective_font_turns"]
BOLD = set(a4_mount.FAMILIES) - {INFO}
SCORE = a4_mount.D2["score.objective_font"]
TIMED = {a4_mount.D2["objective.subtitle_font"], INFO}


def names(family):
    if family not in a4_mount.FAMILIES:
        raise ValueError("Only the four Alpha 4 faces may be renamed")
    ps = a4_mount.filename(family).removesuffix(".ttf")
    full = ps.replace("-", " ")
    return {1: family, 3: ps+"-Alpha4", 4: full, 5: "Version 0.4", 6: ps,
            16: family, 18: full, 20: ps, 21: family, 25: ps}


def notice(family):
    text = d2_font.MODIFICATIONS.replace("Alpha 1", "Alpha 4")
    if family in TIMED:
        text += " Adjusted spacing for whole turn labels."
    if family == SCORE:
        text += " Added a whole-title rule for the shared scenario header."
    return text


def rename(face, family, weight):
    """A fresh score face starts with the A1 control. Others retain their A3 rules."""
    new = names(family)
    cff = face["CFF "].cff
    top, old = cff.topDictIndex[0], cff.fontNames[0]
    original = "UoC2D2Score1" if family == SCORE else family[:-1]+"3"
    if (top.Weight != weight or old != original+"-"+weight or
            new[6] != family+"-"+weight or top.FamilyName != original):
        raise ValueError(f"Unexpected input face for {family}: {old}")
    suffix = d2_font.MODIFICATIONS if family == SCORE else prior._notice(original)
    for rec in face["name"].names:
        if rec.nameID in new:
            rec.string = new[rec.nameID]
        elif rec.nameID == 10:
            value = rec.toUnicode()
            if not value.endswith(suffix):
                raise ValueError("Missing derivative notice on the input")
            rec.string = value.removesuffix(suffix) + notice(family)
    cff.fontNames[0] = new[6]
    top.FamilyName, top.FullName, top.version = family, new[4], "0.4"
    for font in top.FDArray:
        font.FontName = font.FontName.replace(old, new[6], 1)
    face["head"].fontRevision = 0.4


def _identity(old, new, family, weight):
    expected = names(family)
    labels = [(key, *locale, expected.get(key, value)+(notice(family) if key == 10 else ""))
              for key, *locale, value in d2_identity._names(old)]
    cff = new["CFF "].cff
    top = cff.topDictIndex[0]
    if (sorted(labels) != d2_identity._names(new) or cff.fontNames != [expected[6]]
            or top.Notice != old["CFF "].cff.topDictIndex[0].Notice
            or (top.FamilyName, top.FullName, top.Weight, top.version) != (family, expected[4], weight, "0.4")
            or new["head"].fontRevision != round(0.4*65536)/65536
            or any(not fd.FontName.startswith(expected[6]+"-") for fd in top.FDArray)):
        raise ValueError(f"{family}: unexpected identity, attribution or license")
    return expected[6]


def validate(source, binary, family):
    # Reject legacy faces before the older audit can dispatch to its A1 special case.
    names(family)
    # Bind the edition-specific naming policy to a private metrics/coverage validator.
    spec = spec_from_file_location("_a4_audit", ROOT / "a2/a2_identity.py")
    audit = module_from_spec(spec)
    spec.loader.exec_module(audit)
    audit.BOLD, audit.TIME, audit._identity = BOLD, INFO, _identity
    result = audit.validate(source, binary, family)
    with d2_font.serif._open(binary) as font:
        result["contextual_substitutions"] = prior._substitutions(font, result["retained_metrics"])
        result["deadline_labels"] = prior._turns(font)
        if bool(result["deadline_labels"]) != (family in TIMED):
            raise ValueError("Unexpected deadline rules in "+family)
    return dict(result, file_bytes=len(binary))
