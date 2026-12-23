"""Offline geometry of the reinforcement unit tooltip in Build 25892462."""

import builtins
from math import ceil, floor, pi
import re
from types import SimpleNamespace as NS

import d1_clearance as gap
import d1_layout as layout_probe
from d1_paint import require


CTRL = "uoc2/game_world/ctrl.pyc"
SHEET = "uoc2/common/sheets/unit_sheet.pyc"
SCRATCH = "engine/gl/scratch.pyc"
STUB = "engine/ui/stub.pyc"
CONFIG = "config/ui_scaling.yml"
COMMON = "config/ui/sheets/common.yml"
UNIT = "config/ui/sheets/unit.yml"
ASSETS = "config/constants.yml"
YML = "config/ui/yml/tooltip_enroute_unit.yml"
CSS = "config/ui/css/tooltip_enroute_unit.css"
NAME = "enroute_unit_7"
IMAGE = f"tooltip_enroute/{NAME}"


def _settings(rt, scale):
    def read(path):
        return rt.p.yaml.safe_load((rt.p.BASE / path).read_bytes())

    asset = read(ASSETS)["asset"]["scale"]
    config = NS(enabled=read(CONFIG)["enabled"])
    app = NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=asset)))
    return app, config, read(COMMON), read(UNIT)


def _capture_menu(rt, app, config):
    """Exercise the actual unit branch with an inert image label and no UI."""
    record, label = {}, NS()

    def render(unit, size, spec_idx, tooltip_scale):
        require(unit.id == 7, "Unexpected reinforcement unit lookup")
        record.update(window_size=list(size), spec_idx=spec_idx, tooltip_scale=tooltip_scale)
        return True

    def edit(filename):
        return NS(io=filename, find=lambda name: label if name == "sheet_image" else None)

    def add_image(name, surface):
        require(surface is True, "Unexpected reinforcement surface")
        record["image"] = name

    to_import = {
        "uoc2.common.sheets.unit_sheet": NS(_render_unit_sheet=render),
        "tools.css.css": NS(get_ui_scaling_conf=lambda: config),
    }
    app.scratch = NS(add_surface=add_image)
    app.tooltips = NS(set_tooltip_info=lambda value: record.update(yml=value[0], css=value[1]))
    slot = rt.p.native(CTRL, "GameWorldCtrl.slot_enroute_menu_tooltip", {
        "__builtins__": {**vars(builtins), "__import__": lambda name, *_: to_import[name]},
        "app": app, "YAMLEdit": edit, "TooltipInfo": lambda yml, css: (yml, css),
    })
    ctrl = NS(game_proxy=NS(enroute_unit_view_object=lambda unit_id: NS(id=unit_id)))
    slot(ctrl, f"game_enroute_menu.{NAME}")
    require(record.get("image") == IMAGE and label.img == IMAGE
            and record["yml"] == "tooltip_enroute_unit.yml"
            and record["css"] == "tooltip_enroute_unit.css", "Unexpected reinforcement tooltip UI binding")
    return record


class _TitleAndSubtitleCaptured(Exception):
    pass


def _capture_render(rt, app, config, common, unit, menu):
    """Run the render entry through its text anchors on a CPU-only canvas."""
    text_calls = []
    scale_int = rt.p.native("tools/draw.pyc", "scale_int", {"ceil": ceil})
    app.locale = NS(get=lambda text: text)
    app.scratch = NS(surface=lambda name: None)

    def paint_text(ctx, style, text, anchor, scale, align, color=None):
        current = ctx.get_matrix()
        require(align == "midright", "Unexpected reinforcement text alignment")
        text_calls.append(dict(
            text=text, local_anchor=list(anchor), surface_anchor=[anchor[0]+int(current.x0), anchor[1]+int(current.y0)],
            scale=scale, font_size=scale_int(style["font_size"], scale), font_family=style["font_family"],
        ))
        if len(text_calls) == 2:
            raise _TitleAndSubtitleCaptured

    render = rt.p.native(SHEET, "_render_unit_sheet", {
        "app": app, "cairo": rt.cairo, "get_ui_scaling_conf": lambda: config, "scale_int": scale_int,
        "SHEET": NS(**common), "UNIT_SHEET": NS(**unit), "pi": pi,
        "paint_surface": lambda *_: None, "paint_text": paint_text,
    })
    sample = NS(id=7, faction="axis", type="ita_arm_42", future_cmp_games=0, name_brief="title", type_brief="subtitle")
    try:
        render(sample, menu["window_size"], menu["spec_idx"], menu["tooltip_scale"])
    except _TitleAndSubtitleCaptured:
        pass
    require([call["text"] for call in text_calls] == ["title", "subtitle"], "Unexpected text render sequence")
    title, subtitle = text_calls
    scale = title["scale"]
    require(scale == subtitle["scale"] == 2, "Expected a shared physical raster scale of 2")
    shadow = scale_int(common["shadow"], scale)
    border = scale_int(common["border"], scale)
    waist = scale_int(unit["waist"], scale)
    width, height = menu["window_size"]
    inner_width = width - 2 * shadow - 2 * border
    require(title["local_anchor"] == [inner_width - waist, scale_int(unit["unit_h"], scale)]
            and subtitle["local_anchor"] == [inner_width - waist, scale_int(unit["unit_type_h"], scale)],
            "Unexpected reinforcement title or subtitle anchor")
    return dict(
        extra_width_css_px=0, language="chi", requested_scale_percent=200,
        native_sheet_scaling_enabled=True, effective_scale_percent=200,
        css_files=[f"$GAME/_packages/base/{CSS}"], window_size=menu["window_size"],
        content_rect=dict(left=shadow, top=shadow, width=width-2*shadow, height=height-2*shadow),
        shadow=shadow, border=border, waist=waist, inner_width=inner_width,
        title_anchor_after_shadow=title["local_anchor"], title_anchor_on_surface=title["surface_anchor"],
        title_font_size_px=title["font_size"], title_font_family_yaml=title["font_family"],
        subtitle_anchor_after_shadow=subtitle["local_anchor"], subtitle_font_size_px=subtitle["font_size"],
        title_bar_bottom_on_surface=shadow + scale_int(common["titlebar"], scale),
    )


def _internal(rt, scale, active=None):
    app, config, common, unit = _settings(rt, scale)
    menu = _capture_menu(rt, app, config)
    return app, menu, _capture_render(rt, app, config, common, unit if active is None else active, menu)


def layouts(rt, *, active=None):
    """Return panel and tooltip geometry, optionally with the loaded title style."""
    stock = gap.dimensions()
    _, _, reinforcement = _internal(rt, 100, active)
    panels = {scale: stock[scale, 0] for scale in gap.SCALES}
    if active is not None:
        scale_int = rt.p.native("tools/draw.pyc", "scale_int", {"ceil": ceil})
        for scale, layout in panels.items():
            y = scale_int(active["unit_h"], scale / 100)
            layout["title_anchor_after_shadow"][1] = y
            layout["title_anchor_on_surface"][1] = y + layout["shadow"]
            layout["title_font_family_yaml"] = active["unit_font"]["font_family"]
            layout["title_font_size_px"] = scale_int(active["unit_font"]["font_size"], scale / 100)
    return {**panels, 200: reinforcement}


def _source_visible_bound(window, image, raster):
    """Map the viewport/image intersection back to integer source pixels."""
    x1, y1, w1, h1 = window
    x2, y2, w2, h2 = image
    rx, ry = raster
    require(w2 > 0 and h2 > 0 and max(x1, x2) < min(x1+w1, x2+w2)
            and max(y1, y2) < min(y1+h1, y2+h2), "Tooltip and image do not intersect")
    return [
        ceil((max(x1, x2)-x2)*rx/w2), ceil((max(y1, y2)-y2)*ry/h2),
        floor((min(x1+w1, x2+w2)-x2)*rx/w2), floor((min(y1+h1, y2+h2)-y2)*ry/h2),
    ]


def _outer(rt, app, internal, scale):
    source = rt.p.yaml.safe_load((rt.p.BASE / YML).read_bytes())
    require(source["children"] == [{"type": "div", "name": "content",
                                   "children": [{"type": "label", "name": "sheet_image"}]}]
            and source["type"] == "window", "Unexpected tooltip layout tree")
    css = re.sub(r"/\*.*?\*/", "", (rt.p.BASE / CSS).read_text("utf8"), flags=re.DOTALL)
    root = layout_probe.rule(css, "window")
    content = layout_probe.rule(css, "#content")
    require(root["padding"] == content["padding"] == "0px", "Unexpected tooltip padding")
    scale_int = rt.p.native("tools/draw.pyc", "scale_int", {"ceil": ceil})
    factor = scale / 100
    raster = internal["window_size"]
    source_image = rt.cairo.ImageSurface(rt.cairo.FORMAT_ARGB32, *raster)
    get_image_size = rt.p.native(SCRATCH, "Scratch.get_img_size",
                                 {"ASSET_SCALE": app.constants.asset.scale, "ceil": ceil}, (None, True))
    scratch = NS(surface=lambda _: source_image)
    scratch.get_img_size = lambda *args: get_image_size(scratch, *args)
    app.scratch = scratch
    clamp_env = {name: rt.p.native("tools/clamp.pyc", name, {}) for name in ("clamp_down", "clamp_up")}
    natural_size = rt.p.native(STUB, "ImgStub.apply_natural_size", {
        "ui": app, "scale_tuple_int": rt.p.native("tools/draw.pyc", "scale_tuple_int", {"scale_int": scale_int}),
        "clamp": rt.p.native("tools/clamp.pyc", "clamp", clamp_env),
    })
    label_style = {}
    css_node = NS(ui_scale=scale, ui_scale_f=factor, has_property=label_style.__contains__,
                  get_property=lambda key, default=None: label_style.get(key, default),
                  set_style=label_style.__setitem__)
    natural_size(NS(img_name=IMAGE, css_node=css_node))
    root_node = NS(style={}, isTextNode=False)
    content_node = NS(style={name: scale_int(layout_probe.pixels(content[name]), factor)
                             for name in ("width", "height")}, isTextNode=False)
    content_node.style["flex-direction"] = content["flex-direction"]
    image_node = NS(style=label_style, isTextNode=False, children=[], parent=content_node)
    root_node.children = [content_node]
    content_node.parent, content_node.children = root_node, [image_node]
    layout_probe.layout_functions()(root_node, None)
    keys = ("left", "top", "width", "height")
    window = [root_node.layout[key] for key in keys]
    image = [image_node.layout[key] for key in keys]
    visible = _source_visible_bound(window, image, raster)
    shadow, border = internal["shadow"], internal["border"]
    title_strip = [shadow+border, shadow+border, raster[0]-shadow-border, internal["title_bar_bottom_on_surface"]]
    contains_title = (visible[0] <= title_strip[0] <= title_strip[2] <= visible[2]
                      and visible[1] <= title_strip[1] <= title_strip[3] <= visible[3])
    require(contains_title, "Tooltip viewport encroaches on the internal title strip")
    return dict(requested_scale_percent=scale, window_rect=window, image_rect=image,
                image_visible_source_bounds=visible, title_strip_source_bounds=title_strip,
                viewport_covers_title_strip=contains_title)


def proof(rt, *, active=None):
    """Return native draw and conservative outer viewport evidence, without game images."""
    cases = []
    for scale in gap.SCALES:
        app, menu, layout = _internal(rt, scale, active)
        cases.append(dict(menu=menu, internal=layout, outer=_outer(rt, app, layout, scale)))
    require(cases[0]["internal"] == cases[1]["internal"], "Stock UI scales do not share one internal case")
    return dict(build=25892462, live_game_tested=False, screen_placement_tested=False, cases=cases)
