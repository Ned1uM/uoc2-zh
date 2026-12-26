"""Cold-load D1 and D2 through the Build 25892462 package, sheet and font paths.

No installed Mod, game settings, startup, video or real user package directory is
used. The caller may replay D1 while the single combined enhancement is visible.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import ctypes
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent / "stage2"
RELEASE = HERE.parents[2] / "release"
BASE = "UoC2_ZH_Proofread"
ENHANCED = "UoC2-ZH-Enhanced"
STRINGS = "localization/chi/strings.yml"
D1 = {"unit.unit_font": "UoC2D1Serif7"}
D2 = {"objective.objective_font": "UoC2D2Obj1",
      "objective.bonus_name_font": "UoC2D2Bonus1",
      "objective.bonus_description_font": "UoC2D2Desc1",
      "score.objective_font": "UoC2D2Score1"}
FAMILIES = tuple(D2.values())
SHEETS = "config/ui/sheets/"
LANGUAGES = ("chi", "eng", "ger", "rus", "jpn", "kor")


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _sha(data):
    return sha256(data).hexdigest()


def _archive(path, digest, root, names):
    raw = Path(path).read_bytes()
    _require(_sha(raw) == digest, f"Wrong archive for {root}")
    with ZipFile(BytesIO(raw)) as source:
        expected = {root + "/" + k: k for k in names}
        _require(sorted(source.namelist()) == sorted(expected), f"Unexpected {root} files")
        return {key: source.read(name) for name, key in expected.items()}


def filename(family):
    suffix = "Regular" if family == "UoC2D2Desc1" else "Bold"
    return f"{family}-{suffix}.ttf"


def _extensions(fonts):
    _require(set(fonts) == set(FAMILIES) and all(isinstance(b, bytes) and b for b in fonts.values()),
             "Supply the four nonempty D2 font byte strings")
    result = {"assets/fonts/" + filename(name): fonts[name] for name in FAMILIES}
    for sheet in ("objective", "score"):
        name = sheet + ".patch.yml"
        raw = (HERE / name).read_bytes()
        expected = "".join(f"{key.split('.')[1]}:\n  font_family: {family}\n"
                           for key, family in D2.items() if key.startswith(sheet + "."))
        _require(raw.decode("utf8").replace("\r\n", "\n") == expected, f"Unexpected fields in {name}")
        result[SHEETS + name] = raw
    return result


def _write(root, content):
    for filename, raw in content.items():
        dest = root / filename
        _require(dest.resolve().is_relative_to(root), "Unexpected package path")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("xb") as stream:
            stream.write(raw)


@contextmanager
def _scratch():
    # As for D1, inherit the workspace ACL instead of Python 3.14's private
    # Windows tempfile ACL, which can exclude the sandbox that creates it.
    work = HERE / (".d2-isolation-" + uuid4().hex)
    work.mkdir()
    try:
        yield work
    finally:
        _require(work.resolve() == work and work.parent == HERE and not work.is_symlink()
                 and not work.is_junction(), "Unsafe isolation directory")
        shutil.rmtree(work)


def _runtime(game, work):
    """Borrow D1's trusted native adapters without replacing the caller's probe."""
    _require(sys.version_info[:2] == (3, 14) and __debug__ and sys.dont_write_bytecode,
             "Use Python 3.14 -B without optimization")
    # The historical probe checks v1.5.1. Give its private instance that archived
    # dictionary, while the user package search below sees only actual v1.5.3.
    history = RELEASE / "v1.5.1"
    old = json.loads((history / "manifest.json").read_bytes())
    reference = _archive(history / old["archive"], old["zip_sha256"], BASE, [STRINGS])
    _write(work / "reference", reference)
    with patch.object(sys, "path", [str(STAGE), str(HERE.parent), *sys.path]), patch.dict(sys.modules):
        for name in list(sys.modules):
            if name in ("probe", "d1_isolation", "d1_langguard", "voluptuous") or name.startswith("voluptuous."):
                del sys.modules[name]
        import d1_isolation as iso
        import d1_langguard as guard
        p = iso.probe
        p.GAME, p.LIB, p.BASE = game, game / "lib", game / "_packages/base"
        p.BIN, p.INSTALLED = game / "bin/win64", work / "reference"
        p.FONT_DIR = p.BASE / "assets/fonts"
        guard.d1, guard.probe, iso.PACKAGE = iso, p, ENHANCED
        _check_inputs(iso, guard)
        schemas = guard.isolated("uoc2/constants", {
            "tools.data_validation": guard.validation_module(),
            "tools.yaml_": NS(yaml_load=guard.unexpected), "os.path": NS(join=os.path.join)})
    return NS(p=p, iso=iso, guard=guard, schemas=schemas)


def _check_inputs(iso, guard):
    iso.check_baseline()
    guard.fingerprint()
    extra = json.loads((STAGE / "d1-isolation-result.json").read_bytes())["extra_hashes"]
    _require(extra and all(iso.probe.sha(iso.probe.GAME / k) == v for k, v in extra.items()),
             "Native path dependencies changed")


@contextmanager
def _ttf(p):
    with os.add_dll_directory(str(p.BIN)):
        _, ttf = p.bind_ttf()
        for accessor in (ttf.TTF_FontFaceFamilyName, ttf.TTF_FontFaceStyleName):
            accessor.argtypes = [ctypes.c_void_p]
            accessor.restype = ctypes.c_char_p
        _require(ttf.TTF_Init() == 0, "SDL_ttf initialization failed")
        try:
            yield ttf
        finally:
            ttf.TTF_Quit()


def _check_config(raw, original, fields):
    expected = deepcopy(original)
    if "unit.unit_font" in fields:
        expected["unit"]["unit_h"] = 16
    for name, family in fields.items():
        sheet, key = name.split(".")
        expected[sheet][key]["font_family"] = family
    _require(raw == expected, "Unexpected change outside the allowed sheet fields")


def _fonts(rt, ttf, paths, user, configs, fields):
    """Resolve every style in six language modes. Open all 31 in Chinese."""
    styles = {}
    for sheet, config in configs.items():
        parsed = getattr(rt.schemas, sheet + "_sheet_schema")(deepcopy(config))
        for key, style in vars(parsed).items():
            if isinstance(style, dict) and "font_family" in style:
                styles[sheet + "." + key] = style
    _require(len(styles) == 31 and all(styles[k]["font_weight"] == "normal"
             for k in ("objective.bonus_description_font", "score.objective_font_turns")),
             "Native sheet style inventory or regular defaults changed")
    tracker = rt.iso.TrackingTTF(ttf)
    app, scratch_type, _ = rt.iso.native_scratch(paths, tracker)
    scratch = scratch_type()
    scratch._fonts = {}
    matched, resolved, hashes = {}, {}, {}
    try:
        for language in LANGUAGES:
            app.settings.language = language
            for key, style in styles.items():
                css = scratch._fake_css_node(**style)
                selected_name = scratch._ttf_font_filename(css, None)
                actual = Path(paths.font_dir_abs(selected_name)).resolve()
                root = user if key in fields else rt.p.GAME / "_packages"
                _require(actual.is_relative_to(root), f"Unexpected font origin for {key}")
                if key in fields:
                    target = user / ENHANCED / "assets/fonts" / filename(fields[key])
                    _require(actual == target, f"Font selection mismatch for {language} {key}")
                if actual not in hashes:
                    hashes[actual] = rt.p.sha(actual)
                selected = {"path": actual.relative_to(root).as_posix(), "sha256": hashes[actual]}
                resolved[language + "/" + key] = selected
                if language == "chi":
                    handle = scratch._ttf_font(css, None)
                    opened, size = tracker.opens[handle]
                    _require(opened.resolve() == actual and size == style["font_size"],
                             f"SDL_ttf opened a different font or size for {key}")
                    if key in D1 or key in D2:
                        # File names alone cannot detect swapping the two bold
                        # faces or placing a stock font under the right name.
                        face = ttf.TTF_FontFaceFamilyName(handle)
                        weight = ttf.TTF_FontFaceStyleName(handle)
                        if key in fields:
                            expected_weight = {"bold": b"Bold", "normal": b"Regular"}[style["font_weight"]]
                            _require(face == fields[key].encode("ascii") and weight == expected_weight,
                                     f"Unexpected loaded face for {key}: {face!r} {weight!r}")
                        matched[key] = dict(selected, size=size, family=face.decode("utf8"),
                                            style=weight.decode("utf8"))
    finally:
        for handle in tracker.opens:
            ttf.TTF_CloseFont(handle)
    return matched, resolved


def _state(rt, ttf, work, fields, expected_files, original, baseline):
    user = work / "user"
    files = {p.relative_to(user).as_posix(): rt.p.sha(p) for p in user.rglob("*") if p.is_file()}
    _require(files == expected_files, "Staged bytes or file inventory changed")
    paths = rt.iso.isolated_paths(work / "mods", user)
    paths._build_package_list(False)
    active = sorted(Path(p).name for p in paths._packages if Path(p).parent == user)
    _require(active == sorted([BASE, ENHANCED] if fields else [BASE]) and not paths._disabled_packages,
             "Unexpected active packages")
    chosen = Path(paths.join_abs(*STRINGS.split("/"), package=None))
    _require(chosen == user / BASE / STRINGS, "Base dictionary not selected")
    for family in (*D1.values(), *FAMILIES):
        present = paths.font_dir_abs(filename(family)) is not None
        _require(present == (family in fields.values()), f"Unexpected visibility of {family}")
    configs, patches = {}, []
    for sheet in rt.guard.SHEETS:
        selected, configs[sheet] = rt.iso.load_style(paths, sheet + ".yml")
        sources = [rt.p.BASE / SHEETS / (sheet + ".yml")]
        if any(name.startswith(sheet + ".") for name in fields):
            patch_name = SHEETS + sheet + ".patch.yml"
            sources.append(user / ENHANCED / patch_name)
            patches.append(patch_name)
        _require(selected == sources, f"Unexpected {sheet} YAML load order")
    if original is not None:
        _check_config(configs, original, fields)
    opened, resolved = _fonts(rt, ttf, paths, user, configs, fields)
    controls = {k: v for k, v in resolved.items() if k.split("/")[1] not in fields}
    if baseline is not None:
        _require(all(baseline[k] == v for k, v in controls.items()), "Unrelated font changed")
    report = dict(packages=active, patches=patches, dictionary_sha256=files[BASE + "/" + STRINGS],
                  controls_sha256=rt.iso.digest(controls), sheet_sha256=rt.iso.digest(configs),
                  opened=opened, unchanged_styles=31 - len(fields))
    return report, paths, configs, resolved


def verify(game: Path, base_zip: Path, d1_zip: Path, fonts: dict[str, bytes], *, on_mounted=None) -> dict:
    """Inspect the paired archives plus four in-memory fonts. Never alter the ZIPs."""
    game = Path(game).resolve(strict=True)
    meta = json.loads((RELEASE / "enhanced-v1.0.0-rc.1/manifest.json").read_bytes())
    _require(meta["base_version"] == "v1.5.3" and meta["package"] == ENHANCED
             and meta["components"] == ["D1"] and meta["build"] == 25892462, "Wrong D1 pairing")
    base = _archive(base_zip, meta["base_zip_sha256"], BASE, [STRINGS])
    d1 = _archive(d1_zip, meta["zip_sha256"], ENHANCED, meta["files_sha256"])
    _require(_sha(base[STRINGS]) == meta["base_yaml_sha256"]
             and {key: _sha(raw) for key, raw in d1.items()} == meta["files_sha256"],
             "Unexpected archive contents")
    d2 = _extensions(fonts)
    _require(not d1.keys() & d2.keys(), "D2 replaces an existing file")
    added = {key: _sha(raw) for key, raw in d2.items()}
    with _scratch() as work:
        rt = _runtime(game, work)
        rt.iso.policy_check([k for k in (*d1, *d2) if k.startswith(("config/", "assets/"))])
        (work / "mods").mkdir()
        active, parked = work / "user" / ENHANCED, work / "parked" / ENHANCED
        extra = work / "d2"
        _write(work / "user" / BASE, base)
        _write(parked, d1)
        _write(extra, d2)
        states = {}
        original = baseline = None

        def load(phase, fields):
            expected = {BASE + "/" + STRINGS: meta["base_yaml_sha256"]}
            if fields:
                expected.update({ENHANCED + "/" + k: v for k, v in meta["files_sha256"].items()})
            if "score.objective_font" in fields:
                expected.update({ENHANCED + "/" + k: v for k, v in added.items()})
            states[phase], paths, raw, resolved = _state(rt, ttf, work, fields, expected, original, baseline)
            return paths, raw, resolved

        with _ttf(rt.p) as ttf:
            _, original, baseline = load("base", {})
            parked.rename(active)
            load("d1", D1)
            for key in added:
                (extra / key).rename(active / key)
            paths, merged, _ = load("d1_d2", D1 | D2)
            if on_mounted is not None:
                on_mounted(paths, merged["unit"])
            for key in added:
                (active / key).rename(extra / key)
                _require(rt.p.sha(extra / key) == added[key], "D2 bytes changed during replay")
            load("d1_restored", D1)
            active.rename(parked)
            load("base_restored", {})
        _require(states["base"] == states["base_restored"] and states["d1"] == states["d1_restored"],
                 "Removing the enhancement did not restore the prior state")
        _require(states["d1"]["opened"]["unit.unit_font"] == states["d1_d2"]["opened"]["unit.unit_font"],
                 "D2 changed D1 font selection")
        _check_inputs(rt.iso, rt.guard)
    _require(_sha(Path(base_zip).read_bytes()) == meta["base_zip_sha256"]
             and _sha(Path(d1_zip).read_bytes()) == meta["zip_sha256"],
             "Paired ZIP changed during replay")
    return dict(build=25892462, live_game_tested=False, styles_checked=31, states=states,
                base_zip_sha256=meta["base_zip_sha256"], d1_zip_sha256=meta["zip_sha256"],
                added_sha256=added, sheet_changes=[k + ".font_family" for k in D2],
                d1_unchanged=True, withdrawn=True, mounted_callback=on_mounted is not None,
                automatic_language_isolation=False, resident_languages=list(LANGUAGES))
