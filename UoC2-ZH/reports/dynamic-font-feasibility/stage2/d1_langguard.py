"""Build 25892462, offline language counterexamples and simulated preflight.

Only fixed synthetic YAML samples enter the settings harness. No CLI for
user settings, no launcher, no package activation and no output to game paths.
"""
from __future__ import annotations

import argparse
import builtins
from collections import Counter
import importlib.util
import io
from itertools import product
import json
import os
from pathlib import Path
import sys
import types
from types import SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "d1-langguard-result.json"
SHEETS = ("unit", "combat", "objective", "score")
LANGS = ("chi", "jpn", "kor", "eng", "ger", "rus")
TITLE = "unit.unit_font"
INPUT_DIGEST = "2f7028002eda9f0966a87618875f8c275817e958320558f40dab83c37649d195"


def preflight(request, snapshot, recheck, validated_language):
    """Pure conditional decision. Positive means candidate for further checks only."""
    if type(request) is not str or request != "chi":
        return "request_not_chi"
    if type(snapshot) is not bytes or not snapshot:
        return "missing_or_empty"
    if type(recheck) is not bytes or recheck != snapshot:
        return "snapshot_changed"
    try:
        lang = validated_language(snapshot)
    except (ValueError, TypeError, AttributeError, RecursionError, OSError, OverflowError):
        return "invalid_settings"
    return "candidate" if type(lang) is str and lang == "chi" else "not_explicit_chi"


def strict_reader(yaml, schema):
    """Use safe YAML, no duplicate keys, aliases, merges or type tags."""
    class Unique(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            seen = set()
            for key, _ in node.value:
                if key.tag != "tag:yaml.org,2002:str" or key.value in seen:
                    raise ValueError("ambiguous key")
                seen.add(key.value)
            return super().construct_mapping(node, deep)

    def read(raw):
        try:
            data = raw.decode("utf-8")
            tokens = yaml.tokens
            if any(isinstance(t, (tokens.AliasToken, tokens.AnchorToken, tokens.TagToken))
                   for t in yaml.scan(data, Loader=Unique)):
                raise ValueError("unsupported YAML feature")
            obj = yaml.load(data, Loader=Unique)
            if type(obj) is not dict or "language" not in obj:
                return None
            alternate = yaml.load(data, Loader=yaml.CSafeLoader)
            if obj != alternate:
                raise ValueError("YAML readers disagree")
            lang = schema(obj).language
            return lang if obj["language"] == lang == schema(alternate).language else None
        except (yaml.YAMLError, ValidationError) as exc:
            raise ValueError("invalid settings") from exc

    return read


def fingerprint():
    code = ("tools/data_validation", "uoc2/settings", "uoc2/constants",
            "uoc2/main_screen/debug_ctrl", "uoc2/main_screen/opt_ctrl", "engine/ui/builder",
            "tools/yaml_", "uoc2/common/sheet", "uoc2/common/sheets/unit_sheet",
            "tools/draw", "engine/gl/scratch")
    deps = ("__init__", "error", "humanize", "schema_builder", "util", "validators")
    paths = [f"lib/{m}.pyc" for m in code] + [f"lib/voluptuous/{m}.pyc" for m in deps]
    paths += [f"_packages/base/config/ui/sheets/{f}.yml" for f in SHEETS]
    paths += [f"_packages/base/config/ui/css/{f}.css" for f in ("options", "options_chi", "sheet")]
    digest = d1.digest({f: probe.sha(probe.GAME / f) for f in paths})
    d1.require(digest == INPUT_DIGEST, "Build inputs changed")
    return {"files": len(paths), "sorted_sha256_map_digest": digest}


def isolated(mod, deps, fn="<module>", **context):
    """Resolve only explicit dependencies. No game module imports or filesystem APIs."""
    names = ("__build_class__ all bool classmethod dict float getattr hasattr int isinstance "
             "len list map set setattr staticmethod str tuple type vars AttributeError "
             "FileNotFoundError OSError TypeError ValueError")
    scope = {k: getattr(builtins, k) for k in names.split()}
    scope["__import__"] = lambda name, *_: deps[name]
    env = dict(__name__="d1_synthetic", __builtins__=scope, **context)
    code = probe.native(mod + ".pyc", fn, env)
    if fn != "<module>":
        return code
    code()  # Materialize declarations, never run game startup.
    return NS(**env)


def unexpected(*args, **kwargs):
    raise RuntimeError("Unexpected dependency")


class ValidationError(ValueError):
    pass


def validation_module():
    # Load only the bundled pure-Python schema library, never add game lib to sys.path.
    spec = importlib.util.spec_from_file_location("voluptuous", probe.LIB / "voluptuous/__init__.pyc")
    v = importlib.util.module_from_spec(spec)
    sys.modules["voluptuous"] = v
    spec.loader.exec_module(v)
    import voluptuous.humanize
    return isolated("tools/data_validation", {
        "voluptuous": v, "voluptuous.error": v, "voluptuous.humanize": v, "types": types,
        "numpy": NS(array=unexpected), "os.path": NS(join=os.path.join, isfile=unexpected),
        "exceptions": NS(DataValidationError=ValidationError)})


def settings_harness(validation):
    mem = NS(events=[], data=None, steam=None)
    app = NS(debug=NS(production=True), is_deck_mode=lambda: False)

    def read(name, mode, encoding):
        d1.require((name, mode, encoding) == (os.path.join("virtual", "settings.yml"), "r", "utf-8"),
                   "Unexpected settings read")
        mem.events.append("read")
        if mem.data is None:
            raise FileNotFoundError
        return io.TextIOWrapper(io.BytesIO(mem.data), encoding=encoding)

    def steam():
        mem.events.append("steam")
        return mem.steam

    app.steam_api = NS(get_steam_ui_language=steam)
    # Native yaml_load, with the vendored safe C loader for built-in YAML types.
    load = probe.native("tools/yaml_.pyc", "yaml_load", {
        "open": read, "yaml": NS(load=probe.yaml.load, CLoader=probe.yaml.CSafeLoader),
        "validate_data": validation.validate_data}, (False, None))
    module = isolated("uoc2/settings", {
        "globals": NS(app=app), "sys": NS(platform="win32"), "yaml": probe.yaml,
        "os.path": NS(join=os.path.join), "tools.data_validation": validation,
        "tools.yaml_": NS(yaml_load=load, yaml_dump=lambda *_: mem.events.append("dump_suppressed")),
        "logging": NS(getLogger=lambda _: NS(info=lambda *_: None, warning=lambda *_: None))})
    return mem, app, module


def scenarios(validation):
    mem, _, settings = settings_harness(validation)
    reader = strict_reader(probe.yaml, lambda obj: validation.validate_data(settings.settings_schema, obj, None))
    chi = b"language: chi"
    # Synthetic file bytes, simulated Steam response, simulated explicit request.
    cases = (
        ("chi_steam_english", chi, "english", "chi"),
        ("chi_ui150", b'language: "chi"\nui: {scale: 150}', None, "chi"),
        ("english", b"language: eng", "schinese", "chi"),
        ("unknown", b"language: zzz", "schinese", "chi"),
        ("wrong_case", b"language: CHI", "schinese", "chi"),
        ("no_request", chi, "schinese", None),
        ("request_mismatch", chi, "schinese", "eng"),
        ("changed", chi, "schinese", "chi"),
        ("duplicate_chi_last", b"language: eng\nlanguage: chi", "english", "chi"),
        ("duplicate_eng_last", b"language: chi\nlanguage: eng", "schinese", "chi"),
        ("duplicate_nested", chi + b"\nui: {scale: 130, scale: 150}", "english", "chi"),
        ("anchor", b"language: &lang chi", "english", "chi"),
        ("empty_mapping", b"{}", "schinese", "chi"),
        ("no_language", b"ui: {scale: 150}", "schinese", "chi"),
        ("empty_file", b"", "schinese", "chi"),
        ("null_language", b"language: null", "tchinese", "chi"),
        ("invalid_scale_en", chi + b"\nui: {scale: 130}", "english", "chi"),
        ("invalid_scale_zh", chi + b"\nui: {scale: 130}", "schinese", "chi"),
        ("unknown_field", chi + b"\nunknown: 1", "russian", "chi"),
        ("nul_byte", b"language: \x00", "schinese", "chi"),
        ("invalid_yaml", b"language: [", "schinese", "chi"),
        ("invalid_utf8", b"language: \xff", "schinese", "chi"),
        *((f"missing_{s}", None, s, "chi") for s in ("schinese", "tchinese", "german", "russian", "unknown", None)),
    )
    result = {}
    for case, raw, steam, request in cases:
        mem.events.clear()
        mem.data = b"language: eng" if case == "changed" else raw
        mem.steam = steam
        verdict = preflight(request, raw, mem.data, reader)
        try:
            language, error = settings.init_settings("virtual")[0].language, None
        except (probe.yaml.YAMLError, UnicodeError) as exc:
            language, error = None, type(exc).__name__
        queried = "steam" in mem.events
        d1.require((verdict == "candidate") == (case in {"chi_steam_english", "chi_ui150"}),
                   f"Unexpected preflight: {case}")
        d1.require(verdict != "candidate" or (language == "chi" and not queried), case)
        result[case] = dict(request=request, simulated_steam=steam, queried=queried,
                            settings_language=language, error=error, preflight=verdict)
    return result

def font_matrix(validation):
    constants = isolated("uoc2/constants", {"tools.data_validation": validation,
                         "tools.yaml_": NS(yaml_load=unexpected), "os.path": NS(join=os.path.join)})
    styles = {}
    defaults = []
    for sheet in SHEETS:
        raw = probe.yaml.safe_load((probe.BASE / f"config/ui/sheets/{sheet}.yml").read_text("utf8"))
        parsed = getattr(constants, sheet + "_sheet_schema")(raw)
        for key, style in vars(parsed).items():
            if isinstance(style, dict) and "font_family" in style:
                name = f"{sheet}.{key}"
                styles[name] = style
                if "font_weight" not in raw[key]:
                    defaults.append(name)
    app, scratch, rules = d1.native_scratch(None, None)

    def resolve(language, style):
        app.settings.language = language
        return scratch._ttf_font_filename(scratch._fake_css_node(**style), None)

    baseline = {lang: {key: resolve(lang, style) for key, style in styles.items()} for lang in LANGS}
    families = sorted(set(rules["_CJK_SUBSTITUTION"]) | set(rules["_CYRILLIC_SUBSTITUTION"]))
    rows = []
    for family, (style, weight) in product(families + [d1.FAMILY], rules["SUFFIXES"]):
        candidate = dict(styles[TITLE], font_family=family, font_style=style, font_weight=weight)
        resolved = {lang: resolve(lang, candidate) for lang in LANGS}
        changed = [lang for lang in LANGS if resolved[lang] != baseline[lang][TITLE]]
        d1.require(resolved["chi"] == resolved["jpn"] == resolved["kor"], "Recheck CJK rule")
        rows.append(dict(request=[family, style, weight], filenames=resolved, changed=changed))
    shared = [key for key, file in baseline["chi"].items() if file == baseline["chi"][TITLE]]
    d1.require(len(styles) == 31 and len(shared) == 27 and len(rows) == 20, "Unexpected style count")
    return dict(chi_histogram=dict(Counter(baseline["chi"].values())), chi_title_shared=shared,
                schema_weight_defaults=defaults, languages_order=LANGS, matrix=rows)


def css_check():
    def lookup(file, extra=False):
        def resolve(name):
            if (extra and name == "sheet_chi.css") or (probe.BASE / "config/ui/css" / name).is_file():
                return name
        load = probe.native("engine/ui/builder.pyc", "Builder._load_css", {
            "ui": NS(paths=NS(ui_css_dir_abs=resolve)), "get_ui_scaling_conf": lambda: None,
            "CSS": lambda *files: list(files)})
        return {lang: load(file, 100, lang)[0] for lang in ("chi", "eng")}

    chain = {}
    for mod, func, name in (
            ("uoc2/common/sheet", "Sheet.show_unit", "set_surface"),
            ("uoc2/common/sheets/unit_sheet", "_render_unit_sheet", "unit_font"),
            ("tools/draw", "paint_text", "adjust_font"),
            ("tools/draw", "adjust_font", "font_properties_no_css"),
            ("engine/gl/scratch", "Scratch.font_properties_no_css", "_fake_css_node")):
        lines = [i.positions.lineno for i in d1.instructions(mod + ".pyc", func) if i.argval == name]
        d1.require(lines, f"Review {func}")
        chain[f"{func} -> {name}"] = lines
    return dict(options=lookup("options.css"), sheet=lookup("sheet.css"),
                simulated_chi_sheet=lookup("sheet.css", True), static_calls=chain)


def menu_switch(validation):
    mem, app, settings = settings_harness(validation)
    mem.data = b"language: chi"
    app.settings, app.settings_rw = settings.init_settings("virtual")
    mem.events.clear()

    def trace(name):
        return lambda *args: mem.events.append([name, *args])

    def save():
        trace("simulated_save")(app.settings.language)
        mem.data = ("language: " + app.settings.language).encode()

    app.paths = NS(ui_css_dir_abs=str, config_dir_yml=str, user_dir=lambda: "virtual")
    app.locale = NS(get=str, set_language=trace("set_language"))
    app.scratch = NS(clear_surface_cache=trace("clear_surface_cache"))
    reload_css = isolated("uoc2/main_screen/debug_ctrl", {
        "tools.css": NS(set_default_css=trace("css"), set_ui_scaling_conf=trace("scale")),
        "uoc2.settings": settings, "engine.ui.globals": NS(ui=NS()),
        "pydispatch": NS(dispatcher=NS(send=trace("signal_intercepted")))}, "DebugCtrl.reload_css", app=app)
    debug = NS(_copy_config=trace("copy_suppressed"))
    app.ctrl = NS(world_ctrl=None, debug_ctrl=NS(reload_css=lambda: reload_css(debug)))
    select = isolated("uoc2/main_screen/opt_ctrl", {}, "OptCtrl.slot_menu_event", app=app, save_settings=save)
    select(NS(set_widget_value=trace("widget")), "eng", "language_menu")
    d1.require(app.settings.language == "eng" and ["set_language", "eng"] in mem.events, "Menu changed")
    return {"before": "chi", "after": app.settings.language, "events": mem.events}


def main():
    global d1, probe
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="Create new evidence, never overwrite")
    args = parser.parse_args()
    if (sys.version_info[:2] != (3, 14) or not __debug__ or not sys.dont_write_bytecode
            or not sys.flags.isolated):
        parser.error("Requires Python 3.14 -I -B without optimization")
    sys.path.insert(0, str(HERE))
    import d1_isolation as d1
    probe = d1.probe
    before = fingerprint()
    validation = validation_module()
    result = dict(build=25892462, inputs_unchanged=before, yaml=probe.yaml.__version__,
                  synthetic_settings_only=True, steam_and_writes_simulated=True,
                  game_launched=False, package_activation=False, automatic_isolation_proven=False,
                  fonts=font_matrix(validation), css=css_check(), menu=menu_switch(validation),
                  settings=scenarios(validation))
    d1.require(fingerprint() == before, "Inputs changed")
    if args.record:
        with EVIDENCE.open("x", encoding="utf8", newline="\n") as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
    d1.require(json.loads(EVIDENCE.read_text("utf8")) == json.loads(json.dumps(result)), "Evidence mismatch")
    print(f"Verified {len(result['settings'])} synthetic settings cases and "
          f"{len(result['fonts']['matrix'])} style probes, CSS selection and menu switch")


if __name__ == "__main__":
    main()
