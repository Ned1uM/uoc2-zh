"""Build and verify the independent D1 Alpha 1 user-package ZIP offline."""

from copy import deepcopy
import hashlib
from io import BytesIO
from pathlib import Path
import stat
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
PACKAGE = "UoC2-ZH-D1-Alpha1"
BASE_PACKAGE = "UoC2_ZH_Proofread"
FAMILY = "UoC2D1Alpha"
PATCH = "config/ui/sheets/unit.patch.yml"
FONT = f"assets/fonts/{FAMILY}-Bold.ttf"
LICENSE = "OFL.txt"
INSTRUCTIONS = "README.txt"
PATCH_BYTES = f"unit_font:\n  font_family: {FAMILY}\nunit_h: 18\n".encode()
FILES = (FONT, PATCH, LICENSE, INSTRUCTIONS)
SHEETS = ("unit", "combat", "objective", "score")
TITLE = "unit.unit_font"
OPEN_FIELDS = (TITLE, "unit.unit_type_font", "unit.value_font")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def make_zip(font: bytes, license_bytes: bytes, instructions: bytes) -> bytes:
    """Write fixed paths, order, permissions and timestamps without local state."""
    if not all(isinstance(data, bytes) and data for data in (font, license_bytes, instructions)):
        raise ValueError("A font, license and instructions must all be supplied as bytes")
    if not font.startswith(b"\x00\x01\x00\x00"):
        raise ValueError("Alpha 1 requires a TrueType font")
    entries = dict(zip(FILES, (font, PATCH_BYTES, license_bytes, instructions), strict=True))
    result = BytesIO()
    with ZipFile(result, "w", compression=ZIP_STORED) as archive:
        for filename, data in sorted(entries.items()):
            entry = ZipInfo(f"{PACKAGE}/{filename}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, data, compress_type=ZIP_STORED)
    return result.getvalue()


def read_zip(blob):
    """Validate every central-directory entry before using fixed output paths."""
    expected = {f"{PACKAGE}/{name}": name for name in FILES}
    try:
        with ZipFile(BytesIO(blob)) as archive:
            entries = archive.infolist()
            if len(entries) != len(expected) or {row.orig_filename for row in entries} != set(expected):
                raise ValueError("Unexpected or duplicate Alpha ZIP entries")
            for row in entries:
                mode = stat.S_IFMT(row.external_attr >> 16)
                if (row.filename != row.orig_filename or mode != stat.S_IFREG or row.is_dir()
                        or row.compress_type != ZIP_STORED or row.flag_bits & 1
                        or not 0 < row.file_size == row.compress_size <= len(blob)):
                    raise ValueError("Unsupported or unsafe Alpha ZIP entry")
            content = {expected[row.filename]: archive.read(row) for row in entries}
    except (BadZipFile, NotImplementedError, RuntimeError) as error:
        raise ValueError("Invalid Alpha ZIP") from error
    if content[PATCH] != PATCH_BYTES or not content[FONT].startswith(b"\x00\x01\x00\x00"):
        raise ValueError("Unexpected unit patch or font bytes")
    return content


def check_work(work):
    work = Path(work)
    if (work != work.resolve() or work.parent != HERE
            or not work.name.startswith(".alpha-pkg-") or not work.is_dir() or work.is_symlink()):
        raise ValueError("Expected an exclusive stage2/.alpha-pkg-* directory")
    return work


def safe_child(work, *parts):
    path = work.joinpath(*parts)
    if path != path.resolve() or not path.is_relative_to(work):
        raise ValueError("Unsafe isolated package path")
    if any(parent.is_symlink() for parent in (path, *path.parents) if parent.is_relative_to(work)):
        raise ValueError("Unexpected isolated symlink")
    return path


def mount(work, enabled):
    exposed = safe_child(work, "user", PACKAGE)
    parked = safe_child(work, "staging", PACKAGE)
    source, destination = (parked, exposed) if enabled else (exposed, parked)
    if source.is_dir() and not destination.exists():
        source.rename(destination)
    elif source.exists() or not destination.is_dir():
        raise ValueError("Unexpected isolated archive state")
    return exposed


def base_dictionary(rt):
    _, manifest = rt.iso.check_baseline()
    release = rt.p.ROOT / "UoC2-ZH/release/v1.5.1"
    blob = (release / manifest["archive"]).read_bytes()
    if sha(blob) != manifest["zip_sha256"]:
        raise ValueError("Stable archive differs from baseline")
    entry = f"{BASE_PACKAGE}/{rt.iso.LANGUAGE_FILE}"
    with ZipFile(BytesIO(blob)) as archive:
        if archive.namelist() != [entry]:
            raise ValueError("Stable package inventory differs")
        content = archive.read(entry)
    if sha(content) != manifest["yaml_sha256"]:
        raise ValueError("Stable translation differs from baseline")
    return content


def new_context(rt, work, enabled):
    mount(work, enabled)
    user = safe_child(work, "user")
    paths = rt.iso.isolated_paths(safe_child(work, "mods"), user)
    paths._build_package_list(False)
    active = sorted(Path(path).name for path in paths._packages if Path(path).parent == user)
    expected = sorted([BASE_PACKAGE, PACKAGE] if enabled else [BASE_PACKAGE])
    if active != expected or paths._disabled_packages:
        raise RuntimeError("Native user-package enumeration differs")
    configs, unit_inputs = {}, None
    for sheet in SHEETS:
        files, configs[sheet] = rt.iso.load_style(paths, f"{sheet}.yml")
        if sheet == "unit":
            unit_inputs = files
    return paths, configs, unit_inputs, active


def open_enabled(rt, work):
    """Re-enable the already verified ZIP only inside the same scratch root."""
    paths, configs, files, _ = new_context(rt, check_work(work), True)
    unit = configs["unit"]
    if (files[-1] != Path(work) / "user" / PACKAGE / PATCH or unit["unit_h"] != 18
            or unit["unit_font"]["font_family"] != FAMILY):
        raise RuntimeError("Unexpected enabled Alpha title configuration")
    return paths, unit


def label_path(rt, work, value):
    path = Path(value).resolve()
    for root, label in ((work / "user", "$USER_PACKAGES"), (rt.p.GAME, "$GAME")):
        if path.is_relative_to(root):
            return f"{label}/{path.relative_to(root).as_posix()}"
    raise RuntimeError("Native lookup returned an unapproved root")


def observe(rt, work, context, languages, dictionary_sha):
    """Keep one native font cache across simulated language changes."""
    paths, configs, inputs, active = context
    tracker = rt.iso.TrackingTTF(rt.ttf)
    app, scratch_type, _ = rt.iso.native_scratch(paths, tracker)
    scratch = scratch_type()
    scratch._fonts = {}
    results = {}
    try:
        for language in dict.fromkeys(languages):
            app.settings.language = language
            fonts = {}
            for sheet, config in configs.items():
                for field, style in config.items():
                    if not isinstance(style, dict) or "font_family" not in style:
                        continue
                    key = f"{sheet}.{field}"
                    css = scratch._fake_css_node(**style)
                    filename = scratch._ttf_font_filename(css, None)
                    resolved = paths.font_dir_abs(filename)
                    item = dict(path=label_path(rt, work, resolved), sha256=rt.p.sha(Path(resolved)))
                    if key in OPEN_FIELDS:
                        handle = scratch._ttf_font(css, None)
                        opened, size = tracker.opens[handle]
                        if label_path(rt, work, opened) != item["path"]:
                            raise RuntimeError(f"Unexpected SDL_ttf-opened font: {key}")
                        item.update(opened=True, size=int(size))
                    fonts[key] = item
            dictionary = paths.join_abs(*rt.iso.LANGUAGE_FILE.split("/"), package=None)
            expected_dictionary = f"$USER_PACKAGES/{BASE_PACKAGE}/{rt.iso.LANGUAGE_FILE}"
            if label_path(rt, work, dictionary) != expected_dictionary or rt.p.sha(Path(dictionary)) != dictionary_sha:
                raise RuntimeError("The verified base dictionary was not selected")
            if len(fonts) != 31 or not all(fonts[field]["opened"] for field in OPEN_FIELDS):
                raise RuntimeError("Unexpected native control inventory")
            controls = {key: value for key, value in fonts.items() if key != TITLE}
            results[language] = dict(packages=active, unit_inputs=[label_path(rt, work, f) for f in inputs],
                                     unit_h=configs["unit"]["unit_h"], title=fonts[TITLE],
                                     other_fonts_sha256=rt.iso.digest(controls),
                                     base_dictionary_path=expected_dictionary, base_dictionary_sha256=dictionary_sha)
    finally:
        for handle in tracker.opens:
            rt.ttf.TTF_CloseFont(handle)
    return results


def verify_zip(rt, work: Path, blob: bytes) -> dict:
    """Safely materialize exactly this ZIP and exercise native A/B/A package lookup."""
    import d1_language_scope as language_scope

    content = read_zip(blob)
    work = check_work(work)
    if any(work.iterdir()):
        raise ValueError("Alpha verification requires an empty scratch directory")
    dictionary = base_dictionary(rt)
    for name in ("mods", "user", "staging"):
        safe_child(work, name).mkdir()
    dictionary_path = safe_child(work, "user", BASE_PACKAGE, *rt.iso.LANGUAGE_FILE.split("/"))
    dictionary_path.parent.mkdir(parents=True)
    dictionary_path.write_bytes(dictionary)
    for filename, data in content.items():
        target = safe_child(work, "staging", PACKAGE, *filename.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)

    rt.iso.policy_check((PATCH, FONT))
    language_scope.inspect_condition_entry()
    languages = (*rt.iso.LANGUAGES, "ger")
    dictionary_sha = sha(dictionary)
    font_sha = sha(content[FONT])
    baseline_context = new_context(rt, work, False)
    baseline = observe(rt, work, baseline_context, languages, dictionary_sha)
    original = baseline_context[1]
    expected_alpha = deepcopy(original)
    expected_alpha["unit"]["unit_font"]["font_family"] = FAMILY
    expected_alpha["unit"]["unit_h"] = 18
    active_path = f"$USER_PACKAGES/{PACKAGE}/{FONT}"
    active_patch = f"$USER_PACKAGES/{PACKAGE}/{PATCH}"

    def compare(observed, current_language, enabled):
        row, prior = observed[current_language], baseline[current_language]
        if not enabled and row != prior:
            raise RuntimeError(f"Disabled selection did not restore baseline: {current_language}")
        if enabled and (row["title"]["path"] != active_path or row["title"]["sha256"] != font_sha
                        or row["unit_inputs"] != [*prior["unit_inputs"], active_patch]
                        or row["unit_h"] != 18 or row["other_fonts_sha256"] != prior["other_fonts_sha256"]):
            raise RuntimeError(f"Enabled selection differs from intended title-only lookup: {current_language}")
        return row

    def fresh(requested, confirmed, effective):
        enabled = language_scope.enable_for_startup(requested, confirmed)
        context = new_context(rt, work, enabled)
        if context[1] != (expected_alpha if enabled else original):
            raise RuntimeError("Unexpected sheet field changes")
        row = compare(observe(rt, work, context, (effective,), dictionary_sha), effective, enabled)
        return dict(requested=requested, confirmed=confirmed, effective=effective, exposed=enabled, **row)

    try:
        gated = [fresh(language, language, language) for language in languages]
        uncertain = [fresh(None, "chi", "chi"), fresh("chi", None, "chi"), fresh("chi", "jpn", "jpn")]
        enabled = new_context(rt, work, True)
        if enabled[1] != expected_alpha:
            raise RuntimeError("Unexpected persistent sheet field changes")
        resident = observe(rt, work, enabled, languages, dictionary_sha)
        for lang in languages:
            compare(resident, lang, True)
        parked = new_context(rt, work, False)
        still_parked = observe(rt, work, parked, ("eng", "chi"), dictionary_sha)
        compare(still_parked, "chi", False)
    finally:
        withdrawn = new_context(rt, work, False)

    restored = compare(observe(rt, work, withdrawn, ("chi",), dictionary_sha), "chi", False)
    if withdrawn[1] != original or rt.p.sha(dictionary_path) != dictionary_sha:
        raise RuntimeError("Alpha withdrawal changed the base package")
    for filename, data in content.items():
        path = safe_child(work, "staging", PACKAGE, *filename.split("/"))
        if rt.p.sha(path) != sha(data):
            raise RuntimeError("Withdrawn ZIP bytes changed")
    return dict(build=25892462, live_game_tested=False, package=PACKAGE, zip_sha256=sha(blob),
                files_sha256={name: sha(data) for name, data in content.items()}, styles_checked=31,
                font_styles_opened=list(OPEN_FIELDS), sheet_changes=["unit.unit_font.font_family", "unit.unit_h"],
                prestart=gated, uncertain_prestart=uncertain, withdrawn=restored,
                resident_cross_language={"automatic_isolation": False, "active_languages": list(resident),
                                         "active_title": resident["eng"]["title"],
                                         "startup_disabled_stays_disabled": still_parked["chi"]["title"]})
