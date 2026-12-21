"""D1-A/C controlled font-lookup experiment, Windows Build 25892462.

No game process, installed-package writes, or game-module imports. A temporary
isolated package tree is created beside this script and removed on exit. stdout
is a JSON report with root-relative paths. The generated font is a geometric
identity marker and has no release or readability value.
"""
from __future__ import annotations

import argparse
import copy
import dis
import fnmatch
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import sys
import types
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import probe

FAMILY = "UoC2D1Isolation"
PACKAGE = "UoC2_D1_IsolationProbe"
FONT_FILE = FAMILY + "-Bold.ttf"
PATCH = "config/ui/sheets/unit.patch.yml"
FONT = "assets/fonts/" + FONT_FILE
LANGUAGE_FILE = "localization/chi/strings.yml"
LANGUAGES = ("chi", "eng", "jpn", "kor", "rus")
SAMPLE = "甲乙丙丁戊己AB29（缺编）"


def require(condition, description):
    if not condition:
        raise RuntimeError(description)


def instructions(path, qualname="<module>"):
    return [i for i in dis.get_instructions(probe.code(path, qualname))
            if i.opname != "EXTENDED_ARG"]


def native_constant(path, name):
    ops = instructions(path)
    end = next(i for i, op in enumerate(ops)
               if op.opname == "STORE_NAME" and op.argval == name)
    last = ops[end - 1]
    if last.opname == "LOAD_CONST":
        return last.argval
    if last.opname == "BUILD_SET":
        count = last.arg
        values = ops[end - 1 - count:end - 1]
        require(all(op.opname == "LOAD_CONST" for op in values), name)
        return {op.argval for op in values}
    require(last.opname == "BUILD_MAP", name)
    values = ops[end - 1 - last.arg * 2:end - 1]
    require(all(op.opname == "LOAD_CONST" for op in values), name)
    return dict(zip((op.argval for op in values[::2]),
                    (op.argval for op in values[1::2])))


def verify_static_contract():
    schema = instructions("uoc2/constants.pyc")
    end = next(i for i, op in enumerate(schema)
               if op.opname == "STORE_NAME" and op.argval == "font_schema")
    family = max(i for i, op in enumerate(schema[:end])
                 if op.opname == "LOAD_CONST" and op.argval == "font_family")
    tail = [(op.opname, op.argval) for op in schema[family:family + 5]]
    require(tail == [("LOAD_CONST", "font_family"), ("LOAD_CONST", "LiberationSans"),
                     ("LOAD_CONST", ("default",)), ("CALL_KW", 2), ("LOAD_NAME", "str")],
            "Unexpected font_family schema")
    paths = instructions("uoc2/paths.pyc", "_Paths.__init__")
    for key, expected in (("font_dir", ("assets", "fonts")),
                          ("ui_sheets_dir", ("config", "ui", "sheets"))):
        idx = next(i for i, op in enumerate(paths)
                   if op.opname == "LOAD_CONST" and op.argval == key)
        actual = tuple(op.argval for op in paths[idx + 1:idx + 8]
                       if op.opname == "LOAD_CONST")
        require(actual[:len(expected)] == expected, f"Unexpected directory for {key}")
    usage = []
    for directory in ("uoc2", "engine", "tools"):
        for path in sorted((probe.LIB / directory).rglob("*.pyc")):
            module = path.relative_to(probe.LIB).as_posix()
            for code in probe.walk(probe.load_code(module)):
                if "unit_font" in code.co_names or "unit_font" in code.co_consts:
                    usage.append({"module": module, "function": code.co_qualname,
                                  "first_line": code.co_firstlineno})
    return {"font_family_rule": "str", "default_family": "LiberationSans",
            "font_directory": "assets/fonts", "sheets_directory": "config/ui/sheets",
            "unit_font_static_usages": usage}


def check_baseline():
    archived = json.loads((HERE.parent / "probe-evidence.json").read_text("utf8"))
    manifest = json.loads((probe.ROOT / "UoC2-ZH/release/v1.5.1/manifest.json").read_text("utf8"))
    hashes = probe.hashes()
    require(hashes == archived["before_hashes"] == archived["after_hashes"],
            "Installation differs from archived probe baseline")
    acf = (probe.GAME.parent.parent / "appmanifest_809230.acf").read_text("utf8")
    require(re.search(r'"buildid"\s+"25892462"', acf), "Steam Build differs")
    require(hashes["installed_localization_sha256"] == manifest["yaml_sha256"],
            "Installed language differs from v1.5.1")
    require(probe.sha(probe.ROOT / "UoC2-ZH/release/v1.5.1" / manifest["archive"])
            == manifest["zip_sha256"], "Stable archive differs")
    return hashes, manifest


def make_test_font(path):
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    fb = FontBuilder(1000, isTTF=True)
    names = [".notdef", "marker", "space"]
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({ord(ch): "marker" for ch in SAMPLE + "0123456789ABC"} | {32: "space"})
    glyphs, metrics = {}, {}
    for name, width in zip(names, (1000, 500, 250)):
        pen = TTGlyphPen(None)
        if name != "space":
            pen.moveTo((50, 0))
            pen.lineTo((50, 650))
            pen.lineTo((width - 50, 650))
            pen.lineTo((width - 50, 0))
            pen.closePath()
        glyphs[name] = pen.glyph()
        metrics[name] = (width, 50 if name != "space" else 0)
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": FAMILY, "styleName": "Bold"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
    fb.setupPost()
    # Fix timestamps so reproducible runs yield the same fingerprint.
    fb.font["head"].created = fb.font["head"].modified = 2082844800
    fb.font.recalcTimestamp = False
    path.parent.mkdir(parents=True, exist_ok=True)
    fb.save(path)


def isolated_paths(mod_root, user_root):
    class InvalidPathException(ValueError):
        pass

    class Paths:
        pass

    filelist = probe.native("uoc2/common/compatibility.pyc", "listdir", {
        "os": os, "IGNORED_FILES": native_constant("uoc2/common/compatibility.pyc", "IGNORED_FILES")})
    globals_ = {"os": os, "exists": os.path.exists, "InvalidPathException": InvalidPathException,
                "_Paths": Paths, "STEAM_OWN": {}, "STEAM_IDS": {}, "listdir": filelist,
                "re": re, "logger": logging.getLogger(__name__)}
    for name in ("all_non_game_package_dirs", "_build_package_list", "in_game_package",
                 "check_path", "get_yml", "join_abs"):
        setattr(Paths, name, probe.native("uoc2/paths.pyc", f"_Paths.{name}", globals_))
    for decorator, name, value in (("_path_decorator_abs", "font_dir_abs", "assets/fonts"),
                                  ("_path_decorator_yml", "ui_sheets_dir_yml", "config/ui/sheets")):
        install = probe.native("uoc2/paths.pyc", f"_Paths.{decorator}", globals_)
        install(name, os.path.normpath(value))
    state = Paths()
    state._mod_packages_dirs = [str(mod_root)]
    state._user_packages_dir = str(user_root)
    state._game_package_dir = str(probe.GAME / "_packages")
    state._game_packages = [f"dlc{i}" for i in range(10, 0, -1)] + ["base"]
    state._packages = []
    state._disabled_packages = set()
    state._addable_paths = set()
    state.disable_check = False
    return state


def policy_check(paths):
    policy = probe.yaml.safe_load((probe.GAME / "packages.yml").read_text("utf8"))
    for relpath in paths:
        elements = [PACKAGE, *relpath.split("/")]
        for group in ("not_moddable", "addable"):
            for pattern in policy[group]:
                require(not (len(pattern) <= len(elements)
                             and all(fnmatch.fnmatchcase(actual, part)
                                     for actual, part in zip(elements, pattern))),
                        f"Package policy {group}: {relpath}")
    return True


def load_style(paths, f):
    merge_globals = {}
    patch = probe.native("tools/yaml_.pyc", "_patch_obj", merge_globals)
    merge_globals["_patch_obj"] = patch
    candidates = [Path(p) for p in paths.ui_sheets_dir_yml(f)]
    obj = probe.yaml.safe_load(candidates[0].read_text("utf8"))
    for file in candidates[1:]:
        obj = patch(obj, probe.yaml.safe_load(file.read_text("utf8")))
    return candidates, obj


def digest(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=False).encode("utf8")).hexdigest()


class TrackingTTF:
    def __init__(self, ttf):
        self.ttf = ttf
        self.opens = {}

    def __getattr__(self, name):
        return getattr(self.ttf, name)

    def TTF_OpenFont(self, filename, size):
        handle = self.ttf.TTF_OpenFont(filename, size)
        require(handle, "SDL_ttf could not load resolved font")
        self.opens[handle] = (Path(os.fsdecode(filename)), size)
        return handle


def native_scratch(paths, ttf):
    module = "engine/gl/scratch.pyc"
    app = types.SimpleNamespace(paths=paths, settings=types.SimpleNamespace(language="chi"))
    globals_ = {"app": app, "sdlttf": ttf, "ctypes": probe.ctypes,
                "SimpleNamespace": types.SimpleNamespace}
    for name in ("SUFFIXES", "_CJK_LANGUAGES", "_CJK_SUBSTITUTION",
                 "_CYRILLIC_LANGUAGES", "_CYRILLIC_SUBSTITUTION"):
        globals_[name] = native_constant(module, name)
    globals_["_FakeCSSNode"] = type("FakeCSSNode", (), {
        "__init__": probe.native(module, "_FakeCSSNode.__init__", globals_),
        "get_property": probe.native(module, "_FakeCSSNode.get_property", globals_, (None, None)),
    })
    scratch = type("Scratch", (), {
        "_fake_css_node": staticmethod(probe.native(module, "Scratch._fake_css_node", globals_)),
        "_ttf_font_filename": staticmethod(probe.native(module, "Scratch._ttf_font_filename", globals_)),
        "_ttf_font": probe.native(module, "Scratch._ttf_font", globals_),
        "clear_surface_cache": probe.native(module, "Scratch.clear_surface_cache", globals_),
    })
    return app, scratch, globals_


def run_experiment(work, manifest):
    enhancement = work / "mods" / PACKAGE
    language = work / "user" / "UoC2_ZH_Proofread"
    patch = enhancement / PATCH
    patch.parent.mkdir(parents=True)
    patch.write_text(f"unit_font:\n  font_family: {FAMILY}\n", encoding="utf8", newline="\n")
    font = enhancement / FONT
    make_test_font(font)
    localization = language / LANGUAGE_FILE
    localization.parent.mkdir(parents=True)
    shutil.copyfile(probe.INSTALLED / LANGUAGE_FILE, localization)
    require(probe.sha(localization) == manifest["yaml_sha256"], "Isolated base copy differs")
    require(policy_check((PATCH, FONT)), "Package policy failed")
    paths = isolated_paths(enhancement.parent, language.parent)

    def relative(path):
        if path is None:
            return None
        path = Path(path).resolve()
        for root, label in ((work, "$ISOLATED"), (probe.GAME, "$GAME")):
            if path.is_relative_to(root.resolve()):
                return label + "/" + path.relative_to(root.resolve()).as_posix()
        raise RuntimeError("Resolver returned a path outside isolated/game roots")

    results = []
    font_hashes = {}
    with os.add_dll_directory(str(probe.BIN)):
        _sdl, library = probe.bind_ttf()
        require(library.TTF_Init() == 0, "SDL_ttf initialization failed")
        ttf = TrackingTTF(library)
        app, Scratch, native_globals = native_scratch(paths, ttf)
        scratch = Scratch()
        scratch._fonts, scratch._surfaces = {}, {}

        def resolve(style):
            css = scratch._fake_css_node(**style)
            filename = scratch._ttf_font_filename(css, None)
            path = paths.font_dir_abs(filename)
            if path and path not in font_hashes:
                font_hashes[path] = probe.sha(Path(path))
            return {"filename": filename, "path": relative(path),
                    "sha256": font_hashes[path] if path else None}

        def measured(style):
            css = scratch._fake_css_node(**style)
            opened = scratch._ttf_font(css, None)
            actual, size = ttf.opens[opened]
            width, height = probe.ctypes.c_int(), probe.ctypes.c_int()
            require(library.TTF_SizeUTF8(opened, SAMPLE.encode("utf8"),
                                         probe.ctypes.byref(width), probe.ctypes.byref(height)) == 0,
                    "SDL_ttf size failed")
            return {"path": relative(actual), "sha256": probe.sha(actual), "size": size,
                    "width": width.value, "height": height.value}, opened

        try:
            prior_style = None
            prior_controls = None
            handles = {}
            for phase, enable in (("A", False), ("B", True), ("A2", False)):
                paths._disabled_packages = set() if enable else {str(enhancement)}
                # Entitlement probing is deliberately disabled in this controlled offline list.
                paths._build_package_list(False)
                require((str(enhancement) in paths._packages) == enable, "Unexpected package list")
                candidates, unit = load_style(paths, "unit.yml")
                controls = {}
                for sheet in ("combat", "objective", "score"):
                    _paths, conf = load_style(paths, sheet + ".yml")
                    controls[sheet] = conf
                language_path = paths.join_abs(*LANGUAGE_FILE.split("/"), package=None)
                require(probe.sha(Path(language_path)) == manifest["yaml_sha256"], "Language selection changed")
                require(paths.font_dir_abs(FONT_FILE) is not None if enable
                        else paths.font_dir_abs(FONT_FILE) is None, "Unique font visibility disagrees with phase")
                if phase == "A":
                    prior_style = copy.deepcopy(unit)
                    prior_controls = copy.deepcopy(controls)
                expected_style = copy.deepcopy(prior_style)
                if enable:
                    expected_style["unit_font"]["font_family"] = FAMILY
                require(unit == expected_style, "Unexpected sheet changes")
                require(controls == prior_controls, "Other sheet configurations changed")
                styles = {f"unit.{name}": style for name, style in unit.items()
                          if isinstance(style, dict) and "font_family" in style}
                for sheet, conf in controls.items():
                    styles.update({f"{sheet}.{name}": style for name, style in conf.items()
                                   if isinstance(style, dict) and "font_family" in style})
                localized = {}
                for lang in LANGUAGES:
                    app.settings.language = lang
                    files = {field: resolve(style) for field, style in styles.items()}
                    measurements = {}
                    for field in ("unit.unit_font", "unit.unit_type_font", "unit.value_font"):
                        measurement, handle = measured(styles[field])
                        handles[(phase, lang, field)] = handle
                        require(measurement["path"] == files[field]["path"], "Resolver/open disagreement")
                        measurements[field] = measurement
                    localized[lang] = {"files": files, "measured": measurements}
                results.append({"phase": phase, "packages": [relative(p) for p in paths._packages],
                                "unit_yml": [relative(p) for p in candidates],
                                "unit_font": unit["unit_font"], "language_path": relative(language_path),
                                "language_sha256": probe.sha(Path(language_path)), "languages": localized})

            a, b, a2 = results
            title = "unit.unit_font"
            per_language = {}
            for lang in LANGUAGES:
                af, bf, a2f = (p["languages"][lang]["files"] for p in results)
                require(af == a2f, "Font selection did not restore")
                changed = sorted(key for key in af if af[key] != bf[key])
                require(changed == [title], f"Unintended font change in {lang}")
                require(bf[title]["sha256"] == probe.sha(font), "Unique file was not chosen")
                baseline, enhanced, restored = (p["languages"][lang]["measured"] for p in results)
                for control in ("unit.unit_type_font", "unit.value_font"):
                    require(baseline[control] == enhanced[control] == restored[control],
                            f"Control font metrics changed in {lang}: {control}")
                per_language[lang] = {"changed_styles": changed, "styles_checked": len(af),
                                      "baseline_handle_reused_on_restore": handles[("A", lang, title)]
                                      == handles[("A2", lang, title)],
                                      "custom_handle_distinct": handles[("A", lang, title)]
                                      != handles[("B", lang, title)]}
                require(all(v for k, v in per_language[lang].items() if k.endswith(("restore", "distinct"))),
                        "Unexpected cache behaviour")

            # If stale B style survives removal, cached handle bypasses the path resolver.
            app.settings.language = "chi"
            old_style = b["unit_font"]
            css = scratch._fake_css_node(**old_style)
            require(paths.font_dir_abs(FONT_FILE) is None, "Probe still visible after removal")
            old_handle = scratch._ttf_font(css, None)
            require(old_handle == handles[("B", "chi", title)], "Unexpected stale-style cache result")
            scratch._surfaces["marker"] = object()
            scratch.clear_surface_cache()
            require(not scratch._surfaces and scratch._ttf_font(css, None) == old_handle,
                    "Unexpected surface-cache clearing behavior")
            fresh = Scratch()
            fresh._fonts, fresh._surfaces = {}, {}
            missing_error = None
            try:
                fresh._ttf_font(css, None)
            except AttributeError as error:
                missing_error = type(error).__name__ + ": " + str(error)
            require(missing_error and "encode" in missing_error, "Missing custom font fallback changed")
            fresh_normal = fresh._ttf_font(fresh._fake_css_node(**a2["unit_font"]), None)
            require(fresh_normal and ttf.opens[fresh_normal][0] == ttf.opens[handles[("A", "chi", title)]][0],
                    "Fresh scratch does not restore baseline")

            checked_styles = sorted(a["languages"]["chi"]["files"])
            for phase in results:
                for lang in LANGUAGES:
                    row = phase["languages"][lang]
                    files = row.pop("files")
                    row["title_resolution"] = files[title]
                    row["control_resolutions_sha256"] = digest({k: v for k, v in files.items() if k != title})
            require(all(probe.sha(Path(path)) == fingerprint for path, fingerprint in font_hashes.items()),
                    "Inspected font changed during test")

            return {"font_sha256": probe.sha(font), "scope": "isolated package list, native resolver and SDL_ttf",
                    "policy_allows_both_paths_static": True, "schema_checked_statically": True,
                    "cjk_substitution": native_globals["_CJK_SUBSTITUTION"],
                    "sample": SAMPLE, "checked_styles": checked_styles,
                    "all_other_sheet_configurations_equal": True,
                    "all_other_unit_styles_equal": True,
                    "phases": results, "comparison": per_language,
                    "all_non_Chinese_title_styles_also_changed": all(
                        title in per_language[l]["changed_styles"] for l in LANGUAGES if l != "chi"),
                    "cache": {"custom_handle_shared_across_languages": len({handles[("B", l, title)] for l in LANGUAGES}) == 1,
                              "stale_style_returns_cached_handle_after_remove": True,
                              "clear_surface_cache_also_leaves_ttf_handle": True,
                              "fresh_scratch_removed_custom_error": missing_error,
                              "fresh_scratch_restored_original_style": True},
                    "game_running_or_ui_tested": False}
        finally:
            for handle in ttf.opens:
                library.TTF_CloseFont(handle)
            library.TTF_Quit()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=probe.GAME)
    parser.add_argument("--installed", type=Path, default=probe.INSTALLED)
    parser.add_argument("--wheel", type=Path, help="Trusted local FontTools wheel, if needed")
    parser.add_argument("--output", type=Path, help="Optional JSON output file directly inside stage2")
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    probe.GAME, probe.INSTALLED = args.game.resolve(), args.installed.resolve()
    probe.LIB, probe.BASE = probe.GAME / "lib", probe.GAME / "_packages/base"
    probe.BIN = probe.GAME / "bin/win64"
    require(__debug__, "Do not use optimized Python")
    before, manifest = check_baseline()
    extra_paths = ["lib/uoc2/common/compatibility.pyc"]
    extra_before = {p: probe.sha(probe.GAME / p) for p in extra_paths}
    static = verify_static_contract()
    # Python 3.14's secure tempfile ACL can block a restricted Windows process
    # from accessing its own directory. Use a fresh workspace-local directory.
    work = HERE / ("d1-offline-" + uuid.uuid4().hex[:12])
    work.mkdir()
    try:
        experiment = run_experiment(work, manifest)
    finally:
        require(work.resolve().parent == HERE and not work.is_symlink(), "Unsafe cleanup path")
        shutil.rmtree(work)
    require(probe.hashes() == before, "Game/installed baseline changed")
    require({p: probe.sha(probe.GAME / p) for p in extra_paths} == extra_before,
            "Additional inspected files changed")
    result = {"build": 25892462, "localization": "v1.5.1", "fingerprints_checked": len(before),
              "baseline_matches_archive_and_unchanged": True, "extra_hashes": extra_before,
              "installed_yaml_sha256": manifest["yaml_sha256"], "static": static, **experiment}
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        output = args.output.resolve()
        require(output.parent == HERE and output.suffix == ".json", "Output must be a stage2 JSON file")
        output.write_text(serialized, encoding="utf8", newline="\n")
        print(f"D1 A/B/A verified. Report: {output.name}")
    else:
        print(serialized, end="")


if __name__ == "__main__":
    main()
