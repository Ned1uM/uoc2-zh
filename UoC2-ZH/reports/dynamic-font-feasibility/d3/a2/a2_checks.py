"""Bound inputs, native Builder routing, shared glyph checks and size accounting."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile, ZIP_DEFLATED
import zlib

HERE = Path(__file__).resolve().parent
STUDY = HERE.parents[1]
D2 = STUDY / "d2"
for folder in (HERE.parent, STUDY / "stage2", STUDY / "v110", STUDY / "rc11",
               D2, D2 / "a2", D2 / "a3", D2 / "a4"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import d3_carriers as carriers
import d3_css
import d3_metrics
import d3_roster
import d3_run
import verify_stable

GAME = d3_roster.DEFAULT_GAME
BASE = d3_roster.DEFAULT_ARCHIVE
WHEEL = d3_run.WHEEL
STABLE = verify_stable.ARCHIVE
SCALES = d3_metrics.SCALES
FAMILY = "UoC2D2Bonus4"
MEMBER = carriers.ROOT + carriers.BONUS
CSS_PATH = "UoC2-ZH-Enhanced/config/ui/css/hq_sheet_chi.css"
A1_SHA = "2acf3321f5c4615883ed30ee1531f225c9adbbab3748ccec81ffdef6965bc2c2"
POSITION = ("sprites", "visible", "ink_origins", "paint_text", "rects", "font_px")


def inputs(game, base, wheel):
    for name, digest in d3_run.INPUTS.items():
        d3_roster.pinned(game / name, digest)
    d3_roster.pinned(wheel, carriers.WHEEL_SHA256)
    sys.path.insert(0, str(wheel))
    import fontTools
    if fontTools.__version__ != "4.69.1" or not Path(fontTools.__file__).is_relative_to(wheel):
        raise ValueError("Load the pinned FontTools 4.69.1 wheel")
    # Audit the actual promoted archive and its source RC, not the historical dictionary here.
    meta = verify_stable.audit(base)
    ref = json.loads(d3_roster.pinned(HERE.parent / "d3.json", A1_SHA))
    with ZipFile(STABLE) as z:
        source = carriers._checked(z.read(MEMBER), carriers.MEMBERS[carriers.BONUS], MEMBER)
    return meta, ref, source


def check_rule(css):
    if not re.fullmatch(rb"\s*#hq_name\s*\{\s*font-family\s*:\s*UoC2D2Bonus4\s*;\s*\}\s*", css):
        raise ValueError("D3 only allows #hq_name to switch to the D2 bonus family")


def css_scope(game, css):
    check_rule(css)
    replay = d3_css._Replay(game)
    routes, no_dict = d3_css._routes(replay, game)
    expected = {k: ["font-family"] for k in ("hq_name", "hq_name/text")}
    scales = {}
    for scale in SCALES:
        for language in d3_css._LANGUAGES:
            before, _, original = replay.run(None, scale, language)
            after, sheet, requests = replay._cascade(css, scale, language)
            chi = language == "chi"
            files = ["hq_sheet.css"] + (["hq_sheet_chi.css"] if chi else [])
            states = [None] + sorted({s for node in before.values() for s in node._css_states})
            props = replay.props.ALLOWED_PROPERTIES
            changes = d3_css._diff(before, after, props, states)
            sizes = d3_css._title_sizes(after, 20, scale)
            if (requests != original or [f.name for f in sheet.filenames] != files
                    or changes != (expected if chi else {})
                    or sizes != d3_css._title_sizes(before, 20, scale)):
                raise ValueError(f"Unexpected CSS cascade {language} {scale} {changes}")
            if chi:
                selectors, declarations = sheet.rules[-1]
                hits = [item.identifier for s in selectors for item in s.select(after["hq_sheet"])]
                if hits != ["hq_name"] or declarations != {"font-family": FAMILY}:
                    raise ValueError("Unexpected selector match")
                for key in expected:
                    for state in states:
                        if (after[key].get_property("font-family", state) != FAMILY or
                                after[key].get_property("font-weight", state) != "bold"):
                            raise ValueError(f"Wrong face in {key} {state}")
                scales[str(scale)] = sizes
    return dict(routes=routes, languages=list(d3_css._LANGUAGES), without_dictionary=no_dict,
                nodes=len(before), properties=len(props), states=["default", *states[1:]],
                hits=hits, changed=expected, scales=scales, css_sha256=sha256(css).hexdigest())


def same_frame(old, old_mask, new, new_mask):
    """Equality includes the origin, transparent margins and edge antialiasing."""
    if old_mask != new_mask or any(old[k] != new[k] for k in POSITION):
        raise ValueError("A normal HQ title changed in its actual frame")


def controls(targets):
    cases = {*carriers.CONTROLS, "VII US", "3/3", "9/9", "0/-"}
    for name in targets:
        cases.update((" " + name, name + " ", "甲" + name, name + "乙",
                      "X" + name, name + "X", name[1:], name[:-1], name + "司令部",
                      re.sub(r"\d+", "9", name)))
        cases.update(name)
    return sorted(cases.difference(targets))


def collision_check(targets, bonus):
    if overlap := set(targets).intersection(bonus):
        raise ValueError(f"D2 and D3 require identical strings: {sorted(overlap)}")
    return sorted([hq, other] for hq in targets for other in bonus if hq in other)


def size_report(source, new, css):
    """Count a changed DEFLATE stream and the two headers of a new ASCII member.

    The source has no extra fields, ZIP64 or data descriptors. No install archive is written.
    """
    compress = carriers._deflate9_size
    with ZipFile(STABLE) as z:
        info = z.getinfo(MEMBER)
        if (info.compress_type != ZIP_DEFLATED or info.file_size != len(source)
                or info.compress_size != compress(source) or CSS_PATH in z.namelist()
                or any(i.extra or i.comment or i.flag_bits & 8 for i in z.infolist())):
            raise ValueError("Recheck archive structure or local DEFLATE library")
        packed = info.compress_size
    headers = 30 + 46 + 2 * len(CSS_PATH.encode("ascii"))
    delta = compress(new) - packed
    css_bytes = compress(css)
    change = delta + headers + css_bytes
    size = STABLE.stat().st_size
    return dict(source=len(source), derived=len(new), font_delta=len(new) - len(source),
                source_deflate9=packed, derived_deflate9=packed + delta, font_deflate9_delta=delta,
                css=len(css), css_deflate9=css_bytes, css_headers=headers, stable_zip=size,
                installed_files_delta=len(new)-len(source)+len(css),
                projected_zip_delta=change, projected_zip=size + change,
                zlib=zlib.ZLIB_RUNTIME_VERSION, archive_created=False)
