"""G7-T02 and T08 using native Windows package and font functions offline."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_isolation as iso
from d1_language_scope import enable_for_startup

p = iso.probe
LANGUAGES = ("chi", "eng", "jpn", "kor", "rus", "ger")
TITLE = "unit.unit_font"
OPENED = (TITLE, "unit.unit_type_font", "unit.value_font", "objective.subtitle_font")
ORIGINAL_FAMILY = "LiberationSerif"
TARGET_FAMILY = iso.FAMILY
RIVAL_FAMILY = "UoC2D1Rival"
SHEETS = ("unit", "combat", "objective", "score")


def patch_style(package, name, changes):
    path = package / f"config/ui/sheets/{name}.patch.yml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(p.yaml.safe_dump(changes, sort_keys=True), encoding="utf8", newline="\n")


def make_marker(path, width=None):
    iso.make_test_font(path)
    if width is not None:
        from fontTools.ttLib import TTFont

        with TTFont(path, recalcTimestamp=False) as font:
            font["hmtx"].metrics["marker"] = (width, 50)
            font.save(path)


class FontSelection:
    def __init__(self, paths, lang, ttf, redact, fingerprints):
        self.paths = paths
        self.ttf = ttf
        self.redact = redact
        self.fingerprints = fingerprints
        self.tracker = iso.TrackingTTF(ttf)
        app, Scratch, _globals = iso.native_scratch(paths, self.tracker)
        app.settings.language = lang
        self.scratch = Scratch()
        self.scratch._fonts = {}

    def fingerprint(self, path):
        path = Path(path) if path else None
        if path is None or not path.is_file():
            return None
        if path not in self.fingerprints:
            self.fingerprints[path] = p.sha(path)
        return self.fingerprints[path]

    def resolve(self, style):
        css = self.scratch._fake_css_node(**style)
        filename = self.scratch._ttf_font_filename(css, None)
        path = self.paths.font_dir_abs(filename)
        return {"filename": filename, "path": self.redact(path), "sha256": self.fingerprint(path)}

    def opened(self, style):
        css = self.scratch._fake_css_node(**style)
        handle = self.scratch._ttf_font(css, None)
        actual, size = self.tracker.opens[handle]
        width, height = p.ctypes.c_int(), p.ctypes.c_int()
        result = self.ttf.TTF_SizeUTF8(handle, iso.SAMPLE.encode("utf8"),
                                      p.ctypes.byref(width), p.ctypes.byref(height))
        iso.require(result == 0, "SDL_ttf measure failed")
        return handle, {"path": self.redact(actual), "sha256": self.fingerprint(actual),
                        "width": width.value, "height": height.value, "size": size}

    def close(self):
        for handle in self.tracker.opens:
            self.ttf.TTF_CloseFont(handle)


def run_matrix(work, ttf, manifest):
    roots = {name: work / name for name in (
        "target", "missing", "same_name", "rival_patch", "full_sheet", "companion", "user")}
    for folder in roots.values():
        folder.mkdir()
    packages = {role: roots[role] / f"D1_{role}" for role in roots if role != "user"}
    locale = roots["user"] / "UoC2_ZH_Proofread" / iso.LANGUAGE_FILE
    locale.parent.mkdir(parents=True)
    shutil.copyfile(p.INSTALLED / iso.LANGUAGE_FILE, locale)

    target_font = packages["target"] / iso.FONT
    collision_font = packages["same_name"] / iso.FONT
    rival_font = packages["rival_patch"] / "assets/fonts" / f"{RIVAL_FAMILY}-Bold.ttf"
    make_marker(target_font)
    make_marker(collision_font, 680)
    make_marker(rival_font, 790)
    patch_style(packages["target"], "unit", {"unit_font": {"font_family": TARGET_FAMILY}})
    patch_style(packages["missing"], "unit", {"unit_font": {"font_family": TARGET_FAMILY}})
    patch_style(packages["rival_patch"], "unit", {"unit_font": {"font_family": RIVAL_FAMILY}})
    companion_subtitle = [0.25, 0.5, 0.75]
    companion_objective = [0.35, 0.55, 0.65]
    patch_style(packages["companion"], "unit", {"unit_type_font": {"color": companion_subtitle}})
    patch_style(packages["companion"], "objective", {"subtitle_font": {"color": companion_objective}})
    full = packages["full_sheet"] / "config/ui/sheets/unit.yml"
    full.parent.mkdir(parents=True)
    shutil.copyfile(p.BASE / "config/ui/sheets/unit.yml", full)
    fingerprints = {}

    def relative(value):
        if value is None:
            return None
        path = Path(value).resolve()
        for root, label in ((work, "$ISOLATED"), (p.GAME, "$GAME")):
            if path.is_relative_to(root):
                return label + "/" + path.relative_to(root).as_posix()
        raise RuntimeError("Native resolver left allowed roots")

    def context(roles):
        paths = iso.isolated_paths(roots["target"], roots["user"])
        # Each explicitly supplied search root holds one package. Reverse the
        # search roots, not the platform-specific os.listdir result.
        paths._mod_packages_dirs = [str(roots[role]) for role in roles]
        paths._build_package_list(False)
        iso.require(paths._packages[:len(roles)] == [str(packages[role]) for role in roles], "Root order differs")
        configs, sources = {}, {}
        for sheet in SHEETS:
            paths_out, configs[sheet] = iso.load_style(paths, f"{sheet}.yml")
            sources[sheet] = [relative(path) for path in paths_out]
        lang_file = paths.join_abs(*iso.LANGUAGE_FILE.split("/"), package=None)
        iso.require(Path(lang_file) == locale and p.sha(locale) == manifest["yaml_sha256"], "Base language changed")
        return paths, configs, sources

    def read_case(roles, lang="chi", all_styles=False):
        paths, configs, sources = context(roles)
        engine = FontSelection(paths, lang, ttf, relative, fingerprints)
        try:
            unit = configs["unit"]
            entry = {"source_roots_high_to_low": roles, "language": lang, "unit_sources_merge_order": sources["unit"],
                     "family": unit["unit_font"]["font_family"], "selected": engine.resolve(unit["unit_font"]),
                     "opened": engine.opened(unit["unit_font"])[1]}
            iso.require(entry["selected"]["sha256"] == entry["opened"]["sha256"]
                        and entry["selected"]["path"] == entry["opened"]["path"], "Resolved path differs from open")
            if not all_styles:
                return entry
            files = {}
            for sheet, config in configs.items():
                for field, style in config.items():
                    if not isinstance(style, dict) or "font_family" not in style:
                        continue
                    name = f"{sheet}.{field}"
                    files[name] = engine.resolve(style)
                    if name in OPENED:
                        files[name]["opened"] = engine.opened(style)[1]
            iso.require(len(files) == 31, "Tested style inventory differs")
            entry.update(objective_sources_merge_order=sources["objective"],
                         unit_type_color=unit["unit_type_font"].get("color"),
                         objective_subtitle_color=configs["objective"]["subtitle_font"]["color"],
                         controls_sha256=iso.digest({key: value for key, value in files.items() if key != TITLE}))
            return entry, files, configs
        finally:
            engine.close()

    def rejection(case, expected_path, expected_sha):
        found = case["selected"]
        return [problem for check, problem in ((found["path"] == expected_path, "unexpected_path"),
                                                (found["sha256"] == expected_sha, "unexpected_sha256")) if not check]

    clean = read_case([])
    expected = read_case(["target"])
    expected_path = relative(target_font)
    expected_sha = p.sha(target_font)
    iso.require(not rejection(expected, expected_path, expected_sha), "Unique target could not be loaded")

    paths, configs, _sources = context(["target"])
    engine = FontSelection(paths, "chi", ttf, relative, fingerprints)
    fresh = FontSelection(paths, "chi", ttf, relative, fingerprints)
    style = configs["unit"]["unit_font"]
    try:
        handle, cached_before = engine.opened(style)
        # The Windows SDL file handle denies renaming a loaded font. Switch
        # the resolver to a separate patch-only root while keeping it open.
        missing_paths, missing_configs, missing_sources = context(["missing"])
        iso.require(missing_configs == configs, "N1 altered the merged style")
        paths._mod_packages_dirs = missing_paths._mod_packages_dirs
        paths._build_package_list(False)
        missing = engine.resolve(style)
        old_handle, cached_after = engine.opened(style)
        iso.require(missing["path"] is None and cached_after == cached_before and old_handle == handle,
                    "Unexpected stale cache behavior")
        rebuilt_error = None
        try:
            fresh.opened(style)
        except AttributeError as error:
            rebuilt_error = type(error).__name__ + ": " + str(error)
        iso.require(rebuilt_error and "encode" in rebuilt_error, "Missing file unexpectedly opened")
        n1 = {"before": expected, "after_lookup": missing, "missing_unit_sources": missing_sources["unit"],
              "old_handle_still_used": True,
              "old_handle_open_fingerprint": cached_before["sha256"], "old_handle_after_missing": cached_after,
              "fresh_error": rebuilt_error, "preflight_reject": ["missing_resolved_path"],
              "removed_package_new_instance": read_case([])}
        iso.require(n1["removed_package_new_instance"] == clean, "N1 baseline did not restore")
    finally:
        fresh.close()
        engine.close()

    n2 = [read_case(order) for order in (["target", "same_name"], ["same_name", "target"])]
    for case, owner in zip(n2, (target_font, collision_font), strict=True):
        iso.require(case["unit_sources_merge_order"] == expected["unit_sources_merge_order"]
                    and case["selected"]["filename"] == expected["selected"]["filename"]
                    and case["opened"]["path"] == relative(owner) and case["opened"]["sha256"] == p.sha(owner),
                    "N2 lost separation of configuration and asset lookup")
        case["preflight_reject"] = rejection(case, expected_path, expected_sha)
    iso.require(n2[0]["opened"]["width"] != n2[1]["opened"]["width"], "Same name controls are indistinct")

    n3 = {"two_patches": [read_case(order) for order in (["target", "rival_patch"], ["rival_patch", "target"])],
          "full_yaml": [read_case(order) for order in (["target", "full_sheet"], ["full_sheet", "target"])]}
    for key, wanted in (("two_patches", RIVAL_FAMILY), ("full_yaml", ORIGINAL_FAMILY)):
        top, bottom = n3[key]
        iso.require((top["family"], bottom["family"]) == (TARGET_FAMILY, wanted), "N3 style priority differs")
        for case in (top, bottom):
            case["preflight_reject"] = rejection(case, expected_path, expected_sha)
        if key == "full_yaml":
            iso.require(len(bottom["unit_sources_merge_order"]) == 1
                        and bottom["unit_sources_merge_order"][0] == relative(full), "N3 unexpected YAML fallback")
    n3["all_removed"] = read_case([])
    iso.require(n3["all_removed"] == clean, "N3 baseline did not restore")

    t08 = {}
    for lang in LANGUAGES:
        a, a_styles, a_configs = read_case([], lang, True)
        b, b_styles, b_configs = read_case(["companion"], lang, True)
        iso.require(a_styles == b_styles and b["unit_type_color"] == companion_subtitle
                    and b["objective_subtitle_color"] == companion_objective, "Companion unexpectedly changed font files")
        enabled = enable_for_startup(lang, lang)
        c, c_styles, c_configs = read_case(["target", "companion"] if enabled else ["companion"], lang, True)
        changed = [key for key in b_styles if b_styles[key] != c_styles[key]]
        iso.require(changed == ([TITLE] if enabled else []) and c["controls_sha256"] == b["controls_sha256"],
                    "Language gate or control styles changed")
        c_without_title = {**c_configs, "unit": {**c_configs["unit"], "unit_font": b_configs["unit"]["unit_font"]}}
        iso.require(c_without_title == b_configs, "Companion style lost after enabling enhancement")
        want_path, want_sha = ((expected_path, expected_sha) if enabled else
                               (b["selected"]["path"], b["selected"]["sha256"]))
        iso.require(not rejection(c, want_path, want_sha), "Unexpected language gate selection")
        restored, restored_files, restored_configs = read_case(["companion"], lang, True)
        iso.require((restored, restored_files, restored_configs) == (b, b_styles, b_configs), "T08 withdrawal did not restore")
        final, final_styles, final_configs = read_case([], lang, True)
        iso.require((final, final_styles, final_configs) == (a, a_styles, a_configs), "Companion withdrawal did not restore")
        t08[lang] = {"styles_checked": len(b_styles), "enhancement_visible": enabled, "baseline": a,
                     "companion_only": b, "gated": c, "changed_fonts_vs_companion": changed,
                     "enhancement_removed": restored["opened"], "both_removed": final["opened"]}

    return {"build": 25892462, "base_language_sha256": p.sha(locale), "live": False,
            "controlled_root_order": "one package per explicit native search root", "clean": clean,
            "n1_missing_file": n1, "n2_same_relative_path": n2, "n3_configuration_priority": n3,
            "t08_companion_controls": t08}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, help="Local FontTools 4.69.1 wheel")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    before, manifest = iso.check_baseline()
    scratch = HERE / ("d1-conflict-" + uuid.uuid4().hex[:12])
    scratch.mkdir()
    try:
        with os.add_dll_directory(str(p.BIN)):
            _sdl, ttf = p.bind_ttf()
            iso.require(ttf.TTF_Init() == 0, "SDL_ttf init failed")
            try:
                evidence = run_matrix(scratch, ttf, manifest)
            finally:
                ttf.TTF_Quit()
    finally:
        iso.require(scratch.resolve().parent == HERE and not scratch.is_symlink(), "Unsafe cleanup path")
        shutil.rmtree(scratch)
    iso.require(iso.check_baseline()[0] == before, "Read-only baseline changed")
    evidence["baseline_verified_hashes"] = len(before)
    archive = HERE / "d1-conflict.json"
    data = (json.dumps(evidence, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    iso.require(not archive.is_symlink(), "Unsafe archive output")
    if args.record:
        archive.write_bytes(data)
    else:
        iso.require(archive.read_bytes() == data, "Archived conflict results differ")
    print(archive.name, p.sha(archive))


if __name__ == "__main__":
    main()
