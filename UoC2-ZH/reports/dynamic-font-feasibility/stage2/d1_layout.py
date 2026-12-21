"""Offline native layout check for Sheet CSS sizing and language overrides."""
import argparse
import dis
import json
from math import ceil
import os
from pathlib import Path
import re
import shutil
import sys
from types import SimpleNamespace
import uuid

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_isolation as iso

p = iso.probe
LAYOUT = "tools/css/layout.pyc"
OUTPUT = HERE / "d1-layout.json"


def layout_functions():
    # Only definitions and literal constants are evaluated. The game module
    # is never imported and this check rejects executable startup logic.
    code = p.load_code(LAYOUT)
    allowed = {"RESUME", "LOAD_CONST", "STORE_NAME", "STORE_GLOBAL", "LOAD_SMALL_INT", "BUILD_MAP",
               "MAKE_FUNCTION", "SET_FUNCTION_ATTRIBUTE", "RETURN_VALUE", "EXTENDED_ARG", "NOP"}
    iso.require(all(op.opname in allowed for op in dis.get_instructions(code)), "Unexpected layout initialization")
    namespace = {}
    exec(code, namespace)
    return namespace["make_layout"]


def rule(css, selector):
    match = re.search(r"(?m)^" + re.escape(selector) + r"\s*\{([^}]+)\}", css)
    iso.require(match, f"Missing extracted rule: {selector}")
    return {key: value.strip() for key, value in re.findall(r"([a-z-]+):\s*([^;]+);", match[1])}


def pixels(declaration):
    iso.require(re.fullmatch(r"\d+px", declaration), f"Unexpected pixel declaration: {declaration}")
    return int(declaration[:-2])


def layout_case(make_layout, styles, scale):
    # Use the actual CssNode dimension accessor for the relevant rules.
    attributes = iso.instructions("tools/css/css_properties.pyc")
    name = next(index for index, op in enumerate(attributes)
                if op.opname == "STORE_NAME" and op.argval == "SCALABLE_INT_PROPERTIES")
    scalable = attributes[name - 2].argval
    iso.require(isinstance(scalable, frozenset) and {"width", "height", "padding-left"} <= scalable,
                "Unexpected CSS scaled property set")
    get = p.native("tools/css/css_node.pyc", "CssNode.get_property", {"SCALABLE_INT_PROPERTIES": scalable})

    def node(declarations):
        result = SimpleNamespace(_css=declarations, _css_states={}, ui_scale_f=scale / 100,
                                 children=[], isTextNode=False)
        keys = {key for declaration in declarations for key in declaration}
        result.style = {key: get(result, key, None, None, False, False) for key in sorted(keys)}
        return result

    root, child = (node(declarations) for declarations in styles)
    root.children = [child]
    child.parent = root
    make_layout(root, None)
    keys = ("left", "top", "width", "height")
    window = {key: root.layout[key] for key in keys}
    content = {key: child.layout[key] for key in keys}
    int_size = p.native("tools/rect.pyc", "Rect.int_size", {})
    w, h = int_size(p.Rect(window["left"], window["top"], window["width"], window["height"]))
    return [w, h], content, root.style


def probe_layout(work):
    base = p.BASE
    stock_css = base / "config/ui/css/sheet.css"
    default_css = base / "config/ui/css/shared.css"
    ui_scaling = base / "config/ui_scaling.yml"
    sheet = base / "config/ui/yml/sheet.yml"
    common = base / "config/ui/sheets/common.yml"
    unit = base / "config/ui/sheets/unit.yml"
    source_inputs = [stock_css, default_css, ui_scaling, sheet, common, unit]
    source_inputs.extend(p.LIB / name for name in (LAYOUT, "tools/css/css_properties.pyc", "tools/css/css_node.pyc",
                                                     "engine/ui/builder.pyc", "tools/rect.pyc"))
    hashes = {path.relative_to(p.GAME).as_posix(): p.sha(path) for path in source_inputs}
    source = p.yaml.safe_load(sheet.read_text("utf8"))
    iso.require(source["type"] == "window" and source["children"] == [{"type": "div", "name": "content"}]
                and "titled" in source["classes"].split(), "Unexpected Sheet tree")

    original = stock_css.read_text("utf8")
    shared = default_css.read_text("utf8")
    default_content = rule(original, "#content")
    common_layout = p.yaml.safe_load(common.read_text("utf8"))
    unit_layout = p.yaml.safe_load(unit.read_text("utf8"))
    enabled = set(p.yaml.safe_load(ui_scaling.read_text("utf8"))["enabled"])
    width, height = (pixels(default_content[name]) for name in ("width", "height"))
    padding = pixels(rule(original, "window")["padding"])
    iso.require((width, height, padding) == (250, 420, 35) and "sheet" in enabled, "Unexpected stock sizes")
    title_flow = rule(shared, "window.titled")["flex-direction"]
    content_padding = [pixels(value) for value in rule(shared, "window.titled > #content")["padding"].split()]
    sides = ("top", "right", "bottom", "left")
    windows = [{"flex-direction": title_flow, **{f"padding-{side}": padding for side in sides}}]
    contents = [{"width": width, "height": height,
                 **{f"padding-{side}": value for side, value in zip(sides, content_padding, strict=True)}}]

    mods, user = work / "mods", work / "user"
    mods.mkdir()
    user.mkdir()
    css_path = mods / "D1_layout" / "config/ui/css/sheet_chi.css"
    css_path.parent.mkdir(parents=True)
    paths = iso.isolated_paths(mods, user)
    path_globals = paths.join_abs.__func__.__globals__
    install = p.native("uoc2/paths.pyc", "_Paths._path_decorator_abs", path_globals)
    install("ui_css_dir_abs", os.path.normpath("config/ui/css"))
    paths._build_package_list(False)
    unit_sources, effective_unit = iso.load_style(paths, "unit.yml")
    iso.require(unit_sources == [unit] and effective_unit == unit_layout, "Native unit YAML lookup changed")

    disabled = enabled - {"sheet"}
    make_layout = layout_functions()
    scale_int = p.native("tools/draw.pyc", "scale_int", {"ceil": ceil})
    rows = []
    for addition in (0, 48, 80):
        if addition:
            css_path.write_text(f"#content {{ width: {width + addition}px; }}\n", encoding="utf8", newline="\n")
        for language in ("chi", "eng", "jpn"):
            for scale_in, use_scaling in ((100, True), (150, True), (150, False)):
                current = enabled if use_scaling else disabled
                load_css = p.native("engine/ui/builder.pyc", "Builder._load_css", {
                    "ui": SimpleNamespace(paths=paths), "get_ui_scaling_conf": lambda: SimpleNamespace(enabled=current),
                    # Capture the actual selected paths, then extract the
                    # known relevant CSS rules to seed the native layout tree.
                    "CSS": lambda *filenames: list(filenames),
                })
                files, scale_out = load_css("sheet.css", scale_in, language)
                expected_override = bool(addition and language == "chi")
                iso.require(Path(files[0]) == stock_css and len(files) == (2 if expected_override else 1),
                            f"Unexpected CSS selection for {language} +{addition}: {[Path(file).name for file in files]}")
                content = contents.copy()
                if expected_override:
                    iso.require(Path(files[1]) == css_path, "Unexpected CSS patch path")
                    content.append({"width": pixels(rule(css_path.read_text("utf8"), "#content")["width"])})
                window_box, child, style = layout_case(make_layout, (windows, content), scale_out)
                s = scale_out / 100
                shadow = scale_int(common_layout["shadow"], s)
                border = scale_int(common_layout["border"], s)
                waist = scale_int(unit_layout["waist"], s)
                title_y = scale_int(unit_layout["unit_h"], s)
                interior_width = window_box[0] - 2 * shadow - 2 * border
                x = interior_width - waist
                want = int((width + (addition if expected_override else 0)) * s)
                iso.require(child["width"] == want and window_box[0] == want + 2 * style["padding-left"],
                            "CSS layout width differs from expected box")
                rows.append({"extra_width_css_px": addition, "language": language, "requested_scale_percent": scale_in,
                             "native_sheet_scaling_enabled": use_scaling, "effective_scale_percent": scale_out,
                             "css_files": ["$GAME/" + stock_css.relative_to(p.GAME).as_posix()] + (
                                 ["$ISOLATED/" + css_path.relative_to(work).as_posix()] if expected_override else []),
                             "window_size": window_box, "content_rect": child, "shadow": shadow, "border": border,
                             "waist": waist, "inner_width": interior_width, "title_anchor_after_shadow": [x, title_y],
                             "title_anchor_on_surface": [x + shadow, title_y + shadow],
                             "title_font_size_px": scale_int(unit_layout["unit_font"]["font_size"], s),
                             "title_font_family_yaml": unit_layout["unit_font"]["font_family"]})
    iso.require(all(p.sha(p.GAME / key) == digest for key, digest in hashes.items()), "Source file changed")
    return {"build": 25892462, "live_game": False, "source_sha256": hashes,
            "unchanged_unit_yml": "$GAME/" + unit.relative_to(p.GAME).as_posix(), "cases": rows}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    before, _manifest = iso.check_baseline()
    work = HERE / ("d1-layout-" + uuid.uuid4().hex[:12])
    work.mkdir()
    try:
        result = probe_layout(work)
    finally:
        iso.require(work.resolve().parent == HERE and not work.is_symlink(), "Unsafe cleanup path")
        shutil.rmtree(work)
    iso.require(iso.check_baseline()[0] == before and not OUTPUT.is_symlink(), "Baseline/output changed")
    data = (json.dumps(result, indent=2) + "\n").encode("utf8")
    if args.record:
        OUTPUT.write_bytes(data)
    else:
        iso.require(data == OUTPUT.read_bytes(), "Layout archive differs")
    print(len(result["cases"]), "isolated layout cases", p.sha(OUTPUT))


if __name__ == "__main__":
    main()
