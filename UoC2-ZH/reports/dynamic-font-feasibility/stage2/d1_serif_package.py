"""Build and verify the independent D1 Alpha 2 user-package ZIP offline."""

from copy import deepcopy
from io import BytesIO
from pathlib import Path
import stat
import struct
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from d1_alpha_package import BASE_PACKAGE, OPEN_FIELDS, PATCH, SHEETS, base_dictionary, observe, safe_child, sha
from d1_serif_font import FAMILY, POSTSCRIPT


HERE = Path(__file__).resolve().parent
RELEASE = HERE.parents[2] / "release/d1-alpha2"
PACKAGE = "UoC2-ZH-D1-Alpha2"
FONT = f"assets/fonts/{POSTSCRIPT}.ttf"
LICENSE = "OFL.txt"
INSTRUCTIONS = "README.txt"
UNIT_H = 14
PATCH_BYTES = f"unit_font:\n  font_family: {FAMILY}\nunit_h: {UNIT_H}\n".encode()
FILES = (FONT, PATCH, LICENSE, INSTRUCTIONS)


def check_sfnt(font):
    """Check the OpenType directory without a font parser or game dependencies."""
    if not isinstance(font, bytes) or len(font) < 12 or font[:4] != b"OTTO":
        raise ValueError("Alpha 2 requires OpenType CFF bytes")
    count = struct.unpack_from(">H", font, 4)[0]
    end = 12 + count * 16
    if end > len(font):
        raise ValueError("Truncated OpenType directory")
    tables = {}
    for tag, _, offset, length in struct.iter_unpack(">4sIII", font[12:end]):
        if tag in tables or offset < end or offset + length > len(font):
            raise ValueError("Invalid OpenType table directory")
        tables[tag] = (offset, length)
    if b"CFF " not in tables or b"glyf" in tables or b"CFF2" in tables:
        raise ValueError("Alpha 2 requires a CFF 1 font")
    offset, length = tables[b"CFF "]
    if length < 4 or font[offset:offset+2] != b"\x01\x00":
        raise ValueError("Invalid CFF 1 header")


def check_font_identity(font):
    """Read CID and name metadata during native verification."""
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(font), lazy=True) as face:
        cff = face["CFF "].cff
        top = cff.topDictIndex[0]
        names = face["name"].names
        names_by_id = {
            name_id: {record.toUnicode() for record in names if record.nameID == name_id}
            for name_id in (0, 1, 6)
        }
        if (cff.fontNames != [POSTSCRIPT] or not getattr(top, "ROS", None)
                or top.FamilyName != FAMILY or names_by_id[1] != {FAMILY}
                or names_by_id[6] != {POSTSCRIPT}
                or not any("Adobe Systems Incorporated" in name for name in names_by_id[0])):
            raise ValueError("Unexpected CID CFF identity or copyright")


def make_zip(font_bytes: bytes) -> bytes:
    """Write only the four fixed members with deterministic metadata."""
    check_sfnt(font_bytes)
    entries = {FONT: font_bytes, PATCH: PATCH_BYTES,
               LICENSE: (RELEASE / LICENSE).read_bytes(),
               INSTRUCTIONS: (RELEASE / INSTRUCTIONS).read_bytes()}
    result = BytesIO()
    with ZipFile(result, "w", compression=ZIP_STORED) as archive:
        for filename, data in sorted(entries.items()):
            if not data:
                raise ValueError(f"Empty Alpha 2 member: {filename}")
            entry = ZipInfo(f"{PACKAGE}/{filename}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, data)
    return result.getvalue()


def read_zip(blob) -> dict:
    """Validate the exact regular-file inventory before reading any member."""
    expected = {f"{PACKAGE}/{name}": name for name in FILES}
    try:
        with ZipFile(BytesIO(blob)) as archive:
            entries = archive.infolist()
            if len(entries) != len(expected) or {row.orig_filename for row in entries} != set(expected):
                raise ValueError("Unexpected or duplicate Alpha 2 ZIP entries")
            for row in entries:
                mode = stat.S_IFMT(row.external_attr >> 16)
                if (row.filename != row.orig_filename or mode != stat.S_IFREG or row.is_dir()
                        or row.compress_type != ZIP_STORED or row.flag_bits & 1
                        or not 0 < row.file_size == row.compress_size <= len(blob)):
                    raise ValueError("Unsupported or unsafe Alpha 2 ZIP entry")
            content = {expected[row.filename]: archive.read(row) for row in entries}
    except (BadZipFile, NotImplementedError, RuntimeError) as error:
        raise ValueError("Invalid Alpha 2 ZIP") from error
    if content[PATCH] != PATCH_BYTES:
        raise ValueError("Unexpected Alpha 2 unit patch")
    check_sfnt(content[FONT])
    return content


def check_work(work):
    work = Path(work)
    if (work != work.resolve() or work.parent != HERE or not work.name.startswith(".serif-pkg-")
            or not work.is_dir() or work.is_symlink()):
        raise ValueError("Expected an exclusive stage2/.serif-pkg-* directory")
    return work


def new_context(rt, work, enabled):
    """Park or expose the package, then rebuild native paths and four sheets."""
    work = check_work(work)
    user = safe_child(work, "user")
    exposed = safe_child(work, "user", PACKAGE)
    parked = safe_child(work, "staging", PACKAGE)
    source, destination = (parked, exposed) if enabled else (exposed, parked)
    if source.is_dir() and not destination.exists():
        source.rename(destination)
    elif source.exists() or not destination.is_dir():
        raise ValueError("Unexpected isolated Alpha 2 package state")

    paths = rt.iso.isolated_paths(safe_child(work, "mods"), user)
    paths._build_package_list(False)
    active = sorted(Path(path).name for path in paths._packages if Path(path).parent == user)
    expected = sorted([BASE_PACKAGE, PACKAGE] if enabled else [BASE_PACKAGE])
    if active != expected or paths._disabled_packages:
        raise RuntimeError("Unexpected package in native isolation context")
    configs, unit_inputs = {}, None
    for sheet in SHEETS:
        files, configs[sheet] = rt.iso.load_style(paths, f"{sheet}.yml")
        if sheet == "unit":
            unit_inputs = files
    return paths, configs, unit_inputs, active


def open_enabled(rt, work):
    """Re-enable the staged Alpha 2 package only inside its scratch root."""
    paths, configs, files, _ = new_context(rt, work, True)
    unit = configs["unit"]
    if (files[-1] != Path(work) / "user" / PACKAGE / PATCH or unit["unit_h"] != UNIT_H
            or unit["unit_font"]["font_family"] != FAMILY):
        raise RuntimeError("Unexpected enabled Alpha 2 title configuration")
    return paths, unit


def verify_zip(rt, work, blob: bytes) -> dict:
    """Verify font identity and native selection, ending with the ZIP parked."""
    import d1_language_scope as language_scope

    work = check_work(work)
    if any(work.iterdir()):
        raise ValueError("Alpha 2 verification requires an empty scratch directory")
    content = read_zip(blob)
    check_font_identity(content[FONT])
    for filename in (LICENSE, INSTRUCTIONS):
        if content[filename] != (RELEASE / filename).read_bytes():
            raise ValueError(f"Alpha 2 ZIP differs from the release {filename}")
    rt.iso.policy_check((PATCH, FONT))
    language_scope.inspect_condition_entry()
    dictionary = base_dictionary(rt)
    for name in ("mods", "user", "staging"):
        safe_child(work, name).mkdir()
    dictionary_path = safe_child(work, "user", BASE_PACKAGE, *rt.iso.LANGUAGE_FILE.split("/"))
    dictionary_path.parent.mkdir(parents=True)
    dictionary_path.write_bytes(dictionary)
    for filename, data in content.items():
        path = safe_child(work, "staging", PACKAGE, *filename.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    languages = (*rt.iso.LANGUAGES, "ger")
    dictionary_sha = sha(dictionary)
    fingerprints = {name: sha(data) for name, data in content.items()}
    context = new_context(rt, work, False)
    original = context[1]
    baseline = observe(rt, work, context, languages, dictionary_sha)
    expected = deepcopy(original)
    expected["unit"]["unit_font"]["font_family"] = FAMILY
    expected["unit"]["unit_h"] = UNIT_H
    active_path = f"$USER_PACKAGES/{PACKAGE}/{FONT}"
    active_patch = f"$USER_PACKAGES/{PACKAGE}/{PATCH}"

    def load(enabled, languages):
        context = new_context(rt, work, enabled)
        if context[1] != (expected if enabled else original):
            raise RuntimeError("Unexpected Alpha 2 sheet field changes")
        rows = observe(rt, work, context, languages, dictionary_sha)
        for language, row in rows.items():
            prior = baseline[language]
            if not enabled and row != prior:
                raise RuntimeError(f"Alpha 2 withdrawal did not restore baseline: {language}")
            if enabled and (row["title"]["path"] != active_path or row["title"]["sha256"] != fingerprints[FONT]
                            or row["unit_inputs"] != [*prior["unit_inputs"], active_patch]
                            or row["unit_h"] != UNIT_H or row["other_fonts_sha256"] != prior["other_fonts_sha256"]):
                raise RuntimeError(f"Unexpected Alpha 2 font selection: {language}")
        return rows

    def fresh(requested, confirmed, effective):
        enabled = language_scope.enable_for_startup(requested, confirmed)
        row = load(enabled, (effective,))[effective]
        return dict(requested=requested, confirmed=confirmed, effective=effective, exposed=enabled, **row)

    try:
        gated = [fresh(language, language, language) for language in languages]
        uncertain = [fresh(None, "chi", "chi"), fresh("chi", None, "chi"), fresh("chi", "jpn", "jpn")]
        resident = load(True, languages)
        parked = load(False, ("eng", "chi"))
    finally:
        new_context(rt, work, False)

    withdrawn = load(False, ("chi",))["chi"]
    if rt.p.sha(dictionary_path) != dictionary_sha:
        raise RuntimeError("Alpha 2 withdrawal changed the base dictionary")
    for filename, digest in fingerprints.items():
        path = safe_child(work, "staging", PACKAGE, *filename.split("/"))
        if rt.p.sha(path) != digest:
            raise RuntimeError("Withdrawn Alpha 2 ZIP bytes changed")
    return dict(
        build=25892462, live_game_tested=False, package=PACKAGE, zip_sha256=sha(blob),
        files_sha256=fingerprints, styles_checked=31, font_styles_opened=list(OPEN_FIELDS),
        sheet_changes=["unit.unit_font.font_family", "unit.unit_h"],
        prestart=gated, uncertain_prestart=uncertain, withdrawn=withdrawn,
        resident_cross_language={"automatic_isolation": False, "active_languages": list(resident),
                                 "active_title": resident["eng"]["title"],
                                 "startup_disabled_stays_disabled": parked["chi"]["title"]},
    )
