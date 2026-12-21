"""Offline resource and font measurement probe for UoC2 Build 25892462.

No game modules are imported, no game process is launched, and no game or
installed package files are written. Selected native code objects are called
with explicit offline contexts. This is not a runtime Mod implementation.
"""
from __future__ import annotations

import collections
import copy
import ctypes
import dis
import fnmatch
import hashlib
import importlib.util
import json
import marshal
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import types
from dataclasses import asdict, dataclass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GAME = Path(r"E:\Steam\steamapps\common\Unity of Command 2")
LIB = GAME / "lib"
BASE = GAME / "_packages/base"
LOCAL = Path(os.environ["LOCALAPPDATA"]) / ".uoc2"
INSTALLED = LOCAL / "_packages/UoC2_ZH_Proofread"
PROBE = HERE / "resource-probe/UoC2_DynamicFont_StyleProbe"
FONT_DIR = BASE / "assets/fonts"
BIN = GAME / "bin/win64"
sys.path.insert(0, str(ROOT / "UoC2-phase1/vendor"))
import yaml

FILES = [
    "uoc2.exe", "packages.yml", "lib/uoc2/paths.pyc", "lib/uoc2/main.pyc",
    "lib/uoc2/constants.pyc", "lib/uoc2/common/sheet.pyc",
    "lib/uoc2/common/sheets/unit_sheet.pyc", "lib/uoc2/common/sheets/objective_sheet.pyc",
    "lib/uoc2/game_world/hq_ctrl.pyc", "lib/tools/draw.pyc", "lib/tools/yaml_.pyc",
    "lib/engine/gl/scratch.pyc", "lib/engine/ui/widgets/label.pyc",
    "lib/tools/css/css_parse_properties.pyc",
    "_packages/base/config/ui/sheets/common.yml",
    "_packages/base/config/ui/sheets/unit.yml",
    "_packages/base/config/ui/sheets/objective.yml",
    "_packages/base/config/ui/yml/hq_sheet.yml",
    "_packages/base/config/ui/css/hq_sheet.css",
    "_packages/base/config/ui/css/shared.css",
    "_packages/base/assets/fonts/NotoSerifCJKsc-Bold.otf",
    "bin/win64/SDL2.dll", "bin/win64/SDL2_ttf.dll",
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def hashes():
    result = {file: sha(GAME / file) for file in FILES}
    result["installed_localization_sha256"] = sha(
        INSTALLED / "localization/chi/strings.yml")
    return result


def walk(code):
    yield code
    for value in code.co_consts:
        if isinstance(value, types.CodeType):
            yield from walk(value)


def load_code(path):
    data = (LIB / path).read_bytes()
    assert data[:4] == importlib.util.MAGIC_NUMBER, path
    return marshal.loads(data[16:])


def code(path, qualname):
    return next(c for c in walk(load_code(path)) if c.co_qualname == qualname)


def native(path, qualname, globals_, defaults=None):
    result = code(path, qualname)
    assert not result.co_freevars, qualname
    return types.FunctionType(result, globals_, qualname, defaults)


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def inspect_application():
    files = sorted(p for d in ("engine", "tools", "uoc2")
                   for p in (LIB / d).rglob("*.pyc"))
    matches = collections.defaultdict(list)
    count = 0
    adaptation = re.compile(
        r"auto.?fit|fit.?text|shrink.?font|auto.?font|fit.?font|font.?fit|"
        r"font.?scale|min.?font.?size|text.?fit|font.?size.?min|font.?size.?max|"
        r"small_title|resize.?font|scale.?text", re.I)
    extension = re.compile(r"plugin|entry.point|script.?path|mod.?script|python.?mod|mod.?hook", re.I)
    execution = {
        "import_module", "__import__", "exec", "eval", "run_path", "run_module",
        "spec_from_file_location", "SourceFileLoader", "ExtensionFileLoader",
        "load_module", "exec_module", "load_dynamic", "meta_path", "path_hooks",
    }
    for p in files:
        for item in walk(load_code(p.relative_to(LIB))):
            count += 1
            tokens = set(item.co_names) | set(item.co_varnames) | {
                s for s in item.co_consts if isinstance(s, str) and len(s) < 150
            }
            for key, selected in (
                ("font_adaptation", {s for s in tokens if adaptation.search(s)}),
                ("extension", {s for s in tokens if extension.search(s)}),
                ("dynamic_execution", set(item.co_names) & execution),
            ):
                if selected:
                    matches[key].append({
                        "file": p.relative_to(LIB).as_posix(), "function": item.co_qualname,
                        "line": item.co_firstlineno, "symbols": sorted(selected),
                    })
    return {"module_count": len(files), "code_object_count": count, **matches}


def path_allowed():
    policy = yaml.safe_load((GAME / "packages.yml").read_text("utf8"))
    components = ["UoC2_DynamicFont_StyleProbe", "config", "ui", "sheets", "unit.patch.yml"]
    def matches(pattern):
        return len(pattern) <= len(components) and all(
            fnmatch.fnmatchcase(value, part) for value, part in zip(components, pattern))
    return not any(matches(x) for x in policy["not_moddable"] + policy["addable"])


def resource_probe():
    class InvalidPathException(ValueError):
        pass

    globals_ = {"os": os, "exists": os.path.exists, "InvalidPathException": InvalidPathException}
    state = types.SimpleNamespace(
        _game_packages=[f"dlc{i}" for i in range(10, 0, -1)] + ["base"],
        _addable_paths=set(), disable_check=False,
    )
    for name in ("in_game_package", "check_path", "get_yml"):
        setattr(state, name, types.MethodType(
            native("uoc2/paths.pyc", f"_Paths.{name}", globals_), state))
    merge_globals = {}
    patch_obj = native("tools/yaml_.pyc", "_patch_obj", merge_globals)
    merge_globals["_patch_obj"] = patch_obj
    packages = [INSTALLED] + [
        GAME / "_packages" / name for name in state._game_packages
    ]
    expected_patch = PROBE / "config/ui/sheets/unit.patch.yml"
    assert path_allowed()
    assert {p.relative_to(PROBE).as_posix() for p in PROBE.rglob("*") if p.is_file()} == {
        "config/ui/sheets/unit.patch.yml"
    }

    def resolve(package_order):
        state._packages = [str(p) for p in package_order]
        paths = [Path(p) for p in state.get_yml("config", "ui", "sheets", "unit.yml")]
        obj = yaml.safe_load(paths[0].read_text("utf8"))
        for file in paths[1:]:
            # Parse only the known, plain-data probe; apply the game's merge code.
            obj = patch_obj(obj, yaml.safe_load(file.read_text("utf8")))
        return paths, obj

    original_paths, original = resolve(packages)
    probe_paths, modified = resolve([PROBE, *packages])
    reverted_paths, reverted = resolve(packages)
    expected = copy.deepcopy(original)
    expected["unit_font"]["color"] = [1.0, 0.2, 0.2]
    assert original_paths == [BASE / "config/ui/sheets/unit.yml"]
    assert probe_paths == [*original_paths, expected_patch]
    assert modified == expected
    assert reverted_paths == original_paths and reverted == original
    assert [x["unit_font"]["font_size"] for x in (original, modified, reverted)] == [22, 22, 22]
    return {
        "scope": "actual extracted get_yml/check_path/_patch_obj, controlled package list",
        "native_policy_allows_config_path": True,
        "base_then_patch_order": ["base/config/ui/sheets/unit.yml", "probe/config/ui/sheets/unit.patch.yml"],
        "baseline_color": original["unit_font"]["color"],
        "probe_color": modified["unit_font"]["color"],
        "reverted_color": reverted["unit_font"]["color"],
        "font_size_sequence": [22, 22, 22],
        "all_other_style_values_equal": True,
        "live_game_loaded": False,
    }


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int


class Version(ctypes.Structure):
    _fields_ = [("major", ctypes.c_uint8), ("minor", ctypes.c_uint8), ("patch", ctypes.c_uint8)]


def bind_ttf():
    # SDL is the game-shipped, cdecl library. No video device/game is opened.
    sdl = ctypes.CDLL(str(BIN / "SDL2.dll"))
    ttf = ctypes.CDLL(str(BIN / "SDL2_ttf.dll"))
    ptr = ctypes.c_void_p
    iptr = ctypes.POINTER(ctypes.c_int)
    sig = {
        "TTF_Init": ([], ctypes.c_int),
        "TTF_Quit": ([], None),
        "TTF_OpenFont": ([ctypes.c_char_p, ctypes.c_int], ptr),
        "TTF_CloseFont": ([ptr], None),
        "TTF_SetFontHinting": ([ptr, ctypes.c_int], None),
        "TTF_SetFontStyle": ([ptr, ctypes.c_int], None),
        "TTF_SizeUTF8": ([ptr, ctypes.c_char_p, iptr, iptr], ctypes.c_int),
        "TTF_GlyphMetrics": ([ptr, ctypes.c_uint16, iptr, iptr, iptr, iptr, iptr], ctypes.c_int),
        "TTF_FontAscent": ([ptr], ctypes.c_int),
        "TTF_FontDescent": ([ptr], ctypes.c_int),
        "TTF_FontHeight": ([ptr], ctypes.c_int),
        "TTF_Linked_Version": ([], ctypes.POINTER(Version)),
    }
    for n, (args, ret) in sig.items():
        f = getattr(ttf, n)
        f.argtypes = args
        f.restype = ret
    ttf.TTF_HINTING_LIGHT = 1
    ttf.TTF_STYLE_UNDERLINE = 4
    ttf.TTF_STYLE_STRIKETHROUGH = 8
    return sdl, ttf


def native_text_probe():
    status = json.loads((ROOT / "UoC2-ZH/translation_status.json").read_text("utf8"))
    rows = {r["n"]: r for r in status["entries"]}
    unit_conf = yaml.safe_load((BASE / "config/ui/sheets/unit.yml").read_text("utf8"))
    common = yaml.safe_load((BASE / "config/ui/sheets/common.yml").read_text("utf8"))
    objective = yaml.safe_load((BASE / "config/ui/sheets/objective.yml").read_text("utf8"))
    font = unit_conf["unit_font"]
    startup_font = copy.deepcopy(font)
    result = {}

    with os.add_dll_directory(str(BIN)):
        sdl, ttf = bind_ttf()
        assert ttf.TTF_Init() == 0
        fonts = {}
        try:
            app = types.SimpleNamespace(settings=types.SimpleNamespace(language="chi"),
                paths=types.SimpleNamespace(font_dir_abs=lambda name: str(FONT_DIR / name)))
            sg = {"ctypes": ctypes, "sdlttf": ttf, "SimpleNamespace": types.SimpleNamespace,
                  "app": app, "_CJK_LANGUAGES": ("chi", "kor", "jpn"),
                  "_CJK_SUBSTITUTION": {"Courier": "NotoSansMonoCJKsc",
                   "LiberationMono": "NotoSansMonoCJKsc", "LiberationSans": "NotoSansCJKsc",
                   "LiberationSerif": "NotoSerifCJKsc"},
                  "_CYRILLIC_LANGUAGES": ("rus",),
                  "_CYRILLIC_SUBSTITUTION": {"Courier": "LiberationMono"},
                  "SUFFIXES": {("normal", "normal"): "-Regular", ("italic", "normal"): "-Italic",
                               ("normal", "bold"): "-Bold", ("italic", "bold"): "-BoldItalic"}}
            def scratch_native(name, defaults=None):
                return native("engine/gl/scratch.pyc", name, sg, defaults)
            sg["_FakeCSSNode"] = type("_FakeCSSNode", (), {
                "__init__": scratch_native("_FakeCSSNode.__init__"),
                "get_property": scratch_native("_FakeCSSNode.get_property", (None, None)),
            })
            scratch_class = type("ScratchProbe", (), {
                "_fake_css_node": staticmethod(scratch_native("Scratch._fake_css_node")),
                "_ttf_font_filename": staticmethod(scratch_native("Scratch._ttf_font_filename")),
                "_ttf_font": scratch_native("Scratch._ttf_font"),
                "_extents": scratch_native("Scratch._extents", (0,)),
                "font_properties_no_css": scratch_native("Scratch.font_properties_no_css"),
                "text_extents_no_css": scratch_native("Scratch.text_extents_no_css"),
            })
            scratch = scratch_class()
            scratch._fonts = fonts
            app.scratch = scratch
            dg = {"app": app, "ceil": math.ceil, "R": Rect}
            for name in ("scale_int", "adjust_font", "align_with_font", "painted_text_rect"):
                dg[name] = native("tools/draw.pyc", name, dg)
            scale_int, adjust_font, text_rect = dg["scale_int"], dg["adjust_font"], dg["painted_text_rect"]

            def measure(text, base_font, logical, scale, right, y):
                style = {**base_font, "font_size": logical}
                scaled, _ = adjust_font(style, scale, None)
                name = scratch._ttf_font_filename(scratch._fake_css_node(**scaled), None)
                rect = text_rect(None, style, text, (right, y), scale, None, "midright")
                return {"logical_size": logical, "physical_size": scaled["font_size"],
                        "font": name, "rect": asdict(rect)}

            def fit(text, base_font, low, scale, right, y, safe_width, top, bottom):
                # Offline algorithm only. Every selection starts from a fresh style.
                default = base_font["font_size"]
                attempts = []
                for logical in range(default, low - 1, -1):
                    value = measure(text, base_font, logical, scale, right, y)
                    r = value["rect"]
                    fits = (r["w"] <= safe_width and r["y"] >= top and
                            r["y"] + r["h"] <= bottom)
                    attempts.append({**value, "fits": fits})
                    if fits:
                        return {**value, "status": "fits", "attempts": attempts}
                return {"status": "overflow", "selected_size": None,
                        "default": attempts[0], "minimum": attempts[-1],
                        "excess_at_minimum": max(0, attempts[-1]["rect"]["w"] - safe_width),
                        "attempts": attempts}

            def unit_geometry(scale):
                # Name anchor under the most generous panel-only assumption.
                right = scale_int(common["width"], scale) - 2*scale_int(common["border"], scale) - scale_int(unit_conf["waist"], scale)
                safe = right - scale_int(4, scale)
                y = scale_int(unit_conf["unit_h"], scale)
                baseline = measure(rows[14796]["text"], font, font["font_size"], scale, right, y)
                top = baseline["rect"]["y"]
                bottom = top + baseline["rect"]["h"]
                return right, safe, y, top, bottom

            version = ttf.TTF_Linked_Version().contents
            result["sdl_ttf"] = f"{version.major}.{version.minor}.{version.patch}"
            result["font_resolution"] = scratch._ttf_font_filename(
                scratch._fake_css_node(**font), None)
            for scale in (1.0, 1.5):
                right, width, y, top, bottom = unit_geometry(scale)
                native_sequence, fitted = [], []
                for n in (14796, 12409, 14796):
                    text = rows[n]["text"]
                    native_sequence.append({"n": n, "text": text, **measure(
                        text, font, 22, scale, right, y)})
                    fitted.append({"n": n, "text": text, **fit(
                        text, font, 16, scale, right, y, width, top, bottom)})
                assert [x["logical_size"] for x in native_sequence] == [22, 22, 22]
                assert fitted[0]["logical_size"] == fitted[2]["logical_size"] == 22
                assert fitted[1]["status"] == "fits" and fitted[1]["logical_size"] < 22
                assert [x["rect"]["x"]+x["rect"]["w"] for x in native_sequence] == [right]*3
                assert font == startup_font
                name_cases = []
                for n in (13211, 12409, 14018, 10798, 10379, 10848, 14796):
                    name_cases.append({"n": n, "text": rows[n]["text"], **fit(
                        rows[n]["text"], font, 16, scale, right, y, width, top, bottom)})
                exact = native_sequence[1]["rect"]["w"]
                boundary = fit(rows[12409]["text"], font, 16, scale, right, y, exact, top, bottom)
                almost = fit(rows[12409]["text"], font, 16, scale, right, y, exact-1, top, bottom)
                assert boundary["logical_size"] == 22 and almost["logical_size"] < 22
                result[f"unit_{int(scale*100)}"] = {
                    "nominal_panel_px": scale_int(common["width"], scale),
                    "optimistic_anchor_px": right, "synthetic_safe_width": width,
                    "synthetic_vertical_bounds": [top, bottom],
                    "native_sequence": native_sequence, "prototype_sequence": fitted,
                    "extra_samples": name_cases, "boundary_fit": boundary["logical_size"],
                    "one_pixel_over": almost["logical_size"],
                }
            # No actual widget layout exists here; use explicit illustrative budgets.
            hq_style = {**font, "font_size": 20}
            hq = rows[4197]["text"]
            hq_values = [measure(hq, hq_style, s, 1.5, 240, 40) for s in range(20,13,-1)]
            result["hq_estimate"] = {"n":4197, "text":hq, "illustrative_budget":240, "sizes":hq_values}
            deadline_style = objective["subtitle_font"]
            objective_name = rows[5947]["text"]
            total = scale_int(common["width"],1.5)-2*scale_int(objective["side_padding"],1.5)-scale_int(objective["text_align_campaign"],1.5)
            timers=[]
            timer_template=next(r["text"] for r in rows.values() if r["k"]=="id_sheet_turn")
            for turn in (3,4,10):
                label=timer_template.format(turn)
                timer_width=measure(label,deadline_style,deadline_style["font_size"],1.5,0,0)["rect"]["w"]
                allowance=total-timer_width-6
                minimum=measure(objective_name,objective["objective_font"],12,1.5,0,0)["rect"]["w"]
                timers.append({"turn_example":turn,"deadline":label,"deadline_width":timer_width,
                    "name_allowance":allowance,"minimum_size_width":minimum,"overflow":minimum>allowance})
            result["objective_estimate"]={"n":5947,"text":objective_name,
                "illustrative_name_and_deadline_budget":total,"cases":timers}
            return result
        finally:
            for handle in fonts.values():
                ttf.TTF_CloseFont(handle)
            ttf.TTF_Quit()


def main():
    before = hashes()
    stable = json.loads((ROOT / "UoC2-ZH/release/v1.5.1/manifest.json").read_text("utf8"))
    assert before["installed_localization_sha256"] == stable["yaml_sha256"]
    assert sha(ROOT/"UoC2-ZH/release/v1.5.1"/stable["archive"]) == stable["zip_sha256"]
    acf=(GAME.parent.parent/"appmanifest_809230.acf").read_text("utf8")
    assert re.search(r'"buildid"\s+"25892462"',acf)
    result = {"build":25892462,"repository_head":git("rev-parse","HEAD"),
        "language": "chi", "before_hashes":before,
        "static_analysis": inspect_application(),
        "resource_probe":resource_probe(), "text_probe":native_text_probe()}
    after=hashes()
    assert before==after
    result["after_hashes"]=after
    result["baseline_unchanged"]=True
    out=HERE/"probe-evidence.json"
    out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n","utf8",newline="\n")
    print("Static modules/code objects",result["static_analysis"]["module_count"],result["static_analysis"]["code_object_count"])
    print("Resource color before/probe/after",*[result["resource_probe"][k] for k in ("baseline_color","probe_color","reverted_color")])
    for k in ("unit_100","unit_150"):
        u=result["text_probe"][k]
        print(k,"budget",u["synthetic_safe_width"],"native",[x["logical_size"] for x in u["native_sequence"]],
              "offline fit",[x["logical_size"] for x in u["prototype_sequence"]])
    print("Game and installed language fingerprints unchanged; no game runtime integration.")
    print(out)


if __name__ == "__main__":
    main()
