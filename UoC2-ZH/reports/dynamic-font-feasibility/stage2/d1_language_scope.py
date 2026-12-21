"""Offline G7-T01/T08 language gating experiment for Build 25892462.

Reuses the D1 native package and font probes. The caller's language is an
explicit scenario input. No launcher, game process, or settings write is used.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_isolation as d1

probe = d1.probe
TITLE = "unit.unit_font"
CONTROLS = ("unit.unit_type_font", "unit.value_font")


def source_lines(module, function, names):
    ops = d1.instructions(module, function)
    return {name: sorted({op.positions.lineno for op in ops if op.argval == name
                          and op.positions.lineno is not None}) for name in names}


def inspect_condition_entry():
    paths_module = "uoc2/paths.pyc"
    resolver_functions = ("_Paths.init_packages", "_Paths._build_package_list",
                          "_Paths.get_yml", "_Paths.join_abs",
                          "_Paths._path_decorator_abs.<locals>._f",
                          "_Paths._path_decorator_yml.<locals>._f")
    resolver_reads = {}
    for function in resolver_functions:
        code = probe.code(paths_module, function)
        mentions_language = any("lang" in name.lower() for name in (*code.co_names, *code.co_varnames)
                                + tuple(value for value in code.co_consts if isinstance(value, str)))
        d1.require(not mentions_language, f"Language reference needs review in {function}")
        resolver_reads[function] = code.co_firstlineno

    main_module = "uoc2/main.pyc"
    startup = source_lines(main_module, "<module>", ("init_packages", "--no-steam-mods"))
    main = source_lines(main_module, "main", ("init_settings", "init_constants", "LocalizationManager"))
    d1.require(max(startup["init_packages"]) < min(main["init_settings"]), "Startup order differs")
    settings = source_lines("uoc2/settings.pyc", "init_settings",
                            ("settings.yml", "get_steam_ui_language", "chi", "eng"))
    switches = source_lines("uoc2/main_screen/debug_ctrl.pyc", "DebugCtrl.reload_css",
                           ("set_language", "clear_surface_cache", "init_packages", "init_constants"))
    d1.require(switches["set_language"] and not switches["init_packages"]
               and not switches["init_constants"], "Reload path differs")
    return {
        "paths_functions_without_language_names_or_arguments": resolver_reads,
        "startup_module_calls": startup,
        "main_calls": main,
        "constants_sheet_load": source_lines("uoc2/constants.pyc", "init_constants", ("unit.yml", "unit_sheet_schema")),
        "settings_reads": settings,
        "locale_lookup": source_lines("tools/localization.pyc", "LocalizationManager.load_locale",
                                      ("get_yml", "locale_dir_rel", "set_language")),
        "debug_reload": switches,
        "build_scoped_result": "No language conditional entry found in the checked package/style paths",
    }


def enable_for_startup(requested, confirmed):
    """Treat the game-screen language as unknown unless confirmed by the caller."""
    return requested == confirmed == "chi"


def run_matrix(work, manifest, library):
    # The isolated copy mirrors the game root, scanned user packages and a
    # sibling staging directory excluded from the native package enumeration.
    mod_root, user_root, staged_root = (work / name for name in ("mods", "user", "staging"))
    for folder in (mod_root, user_root, staged_root):
        folder.mkdir()
    live, parked = (folder / d1.PACKAGE for folder in (user_root, staged_root))
    patch = parked / d1.PATCH
    patch.parent.mkdir(parents=True)
    patch.write_text(f"unit_font:\n  font_family: {d1.FAMILY}\n", encoding="utf8", newline="\n")
    d1.make_test_font(parked / d1.FONT)
    font_sha = probe.sha(parked / d1.FONT)
    lang_path = user_root / "UoC2_ZH_Proofread" / d1.LANGUAGE_FILE
    lang_path.parent.mkdir(parents=True)
    shutil.copyfile(probe.INSTALLED / d1.LANGUAGE_FILE, lang_path)
    d1.require(d1.policy_check((d1.PATCH, d1.FONT)), "Package policy differs")

    def set_visible(visible):
        if visible == live.is_dir():
            return
        source, dest = (parked, live) if visible else (live, parked)
        d1.require(source.is_dir() and not source.is_symlink() and not dest.exists()
                   and source.resolve().parent == source.parent.resolve()
                   and source.parent.resolve().parent == work.resolve()
                   and dest.parent.resolve().parent == work.resolve(), "Unsafe staging path")
        source.rename(dest)

    def relative(path):
        if path is None:
            return None
        path = Path(path).resolve()
        for root, label in ((work, "$ISOLATED"), (probe.GAME, "$GAME")):
            if path.is_relative_to(root):
                return label + "/" + path.relative_to(root).as_posix()
        raise RuntimeError("Resolver returned a path outside experiment roots")

    font_hashes = {}

    def fingerprint(path):
        if path is None:
            return None
        if path not in font_hashes:
            font_hashes[path] = probe.sha(Path(path))
        return font_hashes[path]

    def extend_case(case, context, language):
        paths, configs, candidates = context
        ttf = d1.TrackingTTF(library)
        app, Scratch, _scratch_globals = d1.native_scratch(paths, ttf)
        app.settings.language = language
        scratch = Scratch()
        scratch._fonts = {}
        try:
            style_files = {}
            for sheet, config in configs.items():
                for field, style in config.items():
                    if not isinstance(style, dict) or "font_family" not in style:
                        continue
                    css = scratch._fake_css_node(**style)
                    filename = scratch._ttf_font_filename(css, None)
                    resolved = paths.font_dir_abs(filename)
                    result = {"path": relative(resolved), "sha256": fingerprint(resolved)}
                    key = f"{sheet}.{field}"
                    if key in (TITLE, *CONTROLS):
                        handle = scratch._ttf_font(css, None)
                        actual, size = ttf.opens[handle]
                        d1.require(relative(actual) == result["path"], f"Unexpected actual open: {key}")
                        result["opened"] = relative(actual)
                        result["size"] = size
                    style_files[key] = result
            lang = paths.join_abs(*d1.LANGUAGE_FILE.split("/"), package=None)
            d1.require(probe.sha(Path(lang)) == manifest["yaml_sha256"], "Chinese base language changed")
            return {
                "case": case, "effective_language": language, "enhancement_in_package_list": str(live) in paths._packages,
                "unit_config_inputs": [relative(path) for path in candidates],
                "title_family": configs["unit"]["unit_font"]["font_family"],
                "title": style_files[TITLE], "control_resolutions_sha256": d1.digest({
                    field: record for field, record in style_files.items() if field != TITLE}),
                "configs_sha256": d1.digest(configs), "base_language_path": relative(lang),
                "base_language_sha256": manifest["yaml_sha256"],
            }, style_files
        finally:
            for handle in ttf.opens:
                library.TTF_CloseFont(handle)

    def new_context(visible):
        set_visible(visible)
        paths = d1.isolated_paths(mod_root, user_root)
        paths._build_package_list(False)
        d1.require((str(live) in paths._packages) == visible and not paths._disabled_packages,
                   "Unexpected discovered package list")
        d1.require(str(parked) not in paths._packages, "Staging directory is visible")
        candidates, unit = d1.load_style(paths, "unit.yml")
        configs = {"unit": unit}
        for sheet in ("combat", "objective", "score"):
            _sources, configs[sheet] = d1.load_style(paths, sheet + ".yml")
        return paths, configs, candidates

    def compare(case, context, language, custom):
        row, observed = extend_case(case, context, language)
        expected_config = copy.deepcopy(baseline_context[1])
        if custom:
            expected_config["unit"]["unit_font"]["font_family"] = d1.FAMILY
            d1.require(row["title"]["path"] == relative(live / d1.FONT)
                       and row["title"]["sha256"] == font_sha, "Custom font not selected")
        d1.require(context[1] == expected_config, f"Unexpected sheet values: {case} {language}")
        changed = sorted(key for key, value in observed.items() if baseline_fonts[language][key] != value)
        d1.require(changed == ([TITLE] if custom else []), f"Unexpected fonts changed: {case} {language}")
        row["changed_styles_vs_same_language_baseline"] = changed
        return row

    baseline_context = new_context(False)
    languages = (*d1.LANGUAGES, "ger")
    baseline_rows, baseline_fonts = {}, {}
    for language in languages:
        baseline_rows[language], baseline_fonts[language] = extend_case("baseline", baseline_context, language)

    always = new_context(True)
    always_rows = [compare("always_visible", always, lang, True) for lang in languages]

    # In the already exposed session, a new font cache still observes the
    # prior package selection. The controlled experiment varies language alone.
    switched_out = compare("language_change_without_package_reload", always, "eng", True)
    original = new_context(False)
    switched_in = compare("language_change_without_package_reload", original, "chi", False)

    # If a package stores the file under localization/chi instead, the native
    # sheet resolver still looks only under config/ui/sheets.
    canonical_patch = parked / d1.PATCH
    scoped_patch = parked / "localization/chi" / d1.PATCH
    scoped_patch.parent.mkdir(parents=True)
    canonical_patch.rename(scoped_patch)
    localized_variant = new_context(True)
    scoped_rows = [compare("patch_under_localization_chi", localized_variant, lang, False)
                   for lang in ("chi", "eng")]
    set_visible(False)
    scoped_patch.rename(canonical_patch)

    def gated_case(case, requested, confirmed, effective, expected):
        visible = enable_for_startup(requested, confirmed)
        d1.require(visible == expected, f"Unexpected startup gate: {case}")
        row = compare(case, new_context(visible), effective, expected)
        return {"requested_language": requested, "confirmed_language": confirmed, **row}

    gated_rows = [gated_case("chosen_before_start", lang, lang, lang, lang == "chi")
                  for lang in ("eng", "chi", "eng", "jpn", "kor", "rus", "ger", "chi")]
    restored = compare("withdrawn_even_in_chinese", new_context(False), "chi", False)
    # Missing/invalid intent does not authorize enabling. The controlled fallback
    # uses Chinese as effective language to check that the default remains off.
    defaults_off = [gated_case("unknown_intent_defaults_off", None, "chi", "chi", False),
                    gated_case("unconfirmed_defaults_off", "chi", None, "chi", False),
                    gated_case("mismatch_defaults_off", "chi", "eng", "eng", False)]
    d1.require(all(len(fonts) == 31 for fonts in baseline_fonts.values()), "Style count differs")

    set_visible(True)
    d1.require(all(probe.sha(Path(path)) == digest for path, digest in font_hashes.items()),
               "Inspected font changed during test")
    set_visible(False)
    return {"styles_checked_per_session": 31, "generated_font_sha256": font_sha,
            "baseline": list(baseline_rows.values()), "auto_isolation_pass": False,
            "always_visible_control": always_rows, "localization_directory_control": scoped_rows,
            "external_prestart_isolation_pass_offline": True, "external_prestart_sequence": gated_rows,
            "withdrawn": restored, "uncertain_language_controls": defaults_off,
            "switch_without_rebuild": {"chi_to_eng": switched_out, "eng_to_chi": switched_in},
            "comparison_basis": "resolved path, SHA256 and actual SDL_ttf open of title plus two controls",
            "game_launch_or_live_ui_tested": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=probe.GAME)
    parser.add_argument("--installed", type=Path, default=probe.INSTALLED)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    probe.GAME, probe.INSTALLED = args.game.resolve(), args.installed.resolve()
    probe.LIB, probe.BASE = probe.GAME / "lib", probe.GAME / "_packages/base"
    probe.BIN = probe.GAME / "bin/win64"
    d1.require(__debug__, "Do not use optimized Python")
    baseline, manifest = d1.check_baseline()
    extra_files = ("lib/uoc2/settings.pyc", "lib/tools/localization.pyc", "lib/uoc2/main_screen/debug_ctrl.pyc",
                   "lib/uoc2/common/compatibility.pyc")
    extras = {file: probe.sha(probe.GAME / file) for file in extra_files}
    static = inspect_condition_entry()
    work = HERE / ("d1-language-" + uuid.uuid4().hex[:12])
    work.mkdir()
    try:
        with os.add_dll_directory(str(probe.BIN)):
            _sdl, library = probe.bind_ttf()
            d1.require(library.TTF_Init() == 0, "SDL_ttf initialization failed")
            try:
                matrix = run_matrix(work, manifest, library)
            finally:
                library.TTF_Quit()
    finally:
        d1.require(work.resolve().parent == HERE and not work.is_symlink(), "Unsafe cleanup path")
        shutil.rmtree(work)
    d1.require(probe.hashes() == baseline and {file: probe.sha(probe.GAME / file) for file in extra_files} == extras,
               "Inspected installation files changed")
    result = {"build": 25892462, "localization": "v1.5.1", "baseline_fingerprints_unchanged": len(baseline),
              "additional_fingerprints_unchanged": extras, "static": static, **matrix}
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        output = args.output.resolve()
        d1.require(output.parent == HERE and output.name.startswith("d1-language-scope-")
                   and output.suffix == ".json", "Output must be a D1 language-scope JSON in stage2")
        output.write_text(serialized, encoding="utf8", newline="\n")
        print(f"G7-T01/T08 offline matrix recorded: {output.name}")
    else:
        print(serialized, end="")


if __name__ == "__main__":
    main()
