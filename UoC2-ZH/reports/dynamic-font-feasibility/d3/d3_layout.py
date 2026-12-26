"""HQ detail header only. Cold-build the four labels, then replace their text.

Build 25892462, no game imports, display, files written or settings. The window
tree and CSS come from d3_css. The top row and its divider have fixed heights
and no shrink factor. Lower controls keep their CSS, but are not measured here.
An atlas adapter supplies sizes. No inference about glyph ink, shadow or the
screen position of the whole window is made from the clipped rectangles.
"""
from __future__ import annotations

import builtins
from functools import lru_cache
from hashlib import sha256
import importlib.util
import marshal
import math
from pathlib import Path
from types import CodeType, FunctionType, SimpleNamespace as NS

import d3_css


_INPUTS = {
    "tools/css/layout": "67277dbec0355bda5aa98e308ae9046dd021e45c0bf19e65977f1e4022fc853a",
    "tools/rect": "e75933fa88c65faa10924db1923e3afa321154647d7acc8da37d827280c19b9d",
    "tools/clamp": "f1fef4e108b506dc16faae46af7ae5da16cd74ccb023da8498f1a72e4d2b0857",
    "tools/draw": "1bd5d4587f4a778d77d8f359ffa2c38ba1db4a4b9c5d5b69e0a38a66e4f8ecfe",
    "engine/ui/builder": "823bed5129dd4ba3984d4d343b7f5b2a1a2257cbdb2a4ebe40e854dc2b90cca8",
    "engine/ui/stub": "3e7752407cc91441152244cc5639927bc72e5487c6c515f22762a1755d07203d",
    "engine/ui/widgets/separator": "73f3d9d4b3219cc67d7faded08b797cdff86e0a4b954369fbf13bbbc840108b6",
    "engine/gl/renderer2d": "7cf47fb095021e65a2a4ee32f3ed02babc725fd52608485f9803774608a34d77",
}
# These paths anchor the adapted atlas arithmetic, ownership and divider
# geometry below. No module from this second list is loaded or executed.
_REFERENCES = {
    "lib/engine/gl/scratch.pyc": "21c83639619e7391b02bc7c779bc8be89cd0ce2f3ab988caea8dd1682df4db04",
    "lib/engine/ui/widget.pyc": "8ad3a85dcc143896ee4814409fba386600b98cd822b00cc51cdaaff3a450542c",
    "lib/uoc2/game_world/hq_ctrl.pyc": "d78e6320b34fcdf22e12ad3c3da18f4f25a285cf3aafa38ee657ee236b763a00",
    "lib/engine/ui/custom/separator.pyc": "1057f1ad31dcaddfef277e275255a621ffd527b52fc90816172ab00046d8640a",
    "_packages/base/config/ui/custom/separator_bg/default.yml":
        "1b386ac01f79460ac248b885ab36f577b321e24f2d7fc07afaf4173d152aac0a",
    "_packages/base/config/ui/custom/separator_bg/brass_sheet.yml":
        "b0436e5132af119be8cb8217b6da30ed588a2ab4cd0336223d8676bf22ef03fd",
}
_LABELS = ("cp_remaining", "cp_total", "hq_name", "general_name")
_CONTAINERS = ("hq_sheet", "content", "title_row", "title_right", "separator_h")
_PROPS = ("left", "top", "width", "height")
_PADDING = ("padding-left", "padding-top", "padding-right", "padding-bottom")
_ENV = {k: getattr(builtins, k) for k in (
    "ValueError any dict float hasattr hex id int isinstance len list max min range reversed tuple"
).split()}


def _code(game, mod):
    raw = (game / "lib" / (mod + ".pyc")).read_bytes()
    if sha256(raw).hexdigest() != _INPUTS[mod] or raw[:4] != importlib.util.MAGIC_NUMBER:
        raise ValueError(f"Expected Build 25892462 and CPython 3.14 for {mod}")
    return marshal.loads(raw[16:])


@lru_cache(maxsize=2)
def _engine(game):
    # As in stage2/d1_layout.py the pinned layout module only defines constants
    # and functions. Other modules supply selected methods, never their startup.
    for filename, digest in _REFERENCES.items():
        if sha256((game / filename).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Header geometry inputs changed: {filename}")
    code = {name: _code(game, name) for name in _INPUTS}
    scope = dict(__builtins__=_ENV, trunc=math.trunc, ceil=math.ceil)
    exec(code["tools/css/layout"], scope)

    def function(module, name, defaults=None, **context):
        obj = code[module]
        for part in name.split("."):
            obj = next(o for o in obj.co_consts if isinstance(o, CodeType) and o.co_name == part)
        return FunctionType(obj, dict(scope, **context) if context else scope, name, defaults)

    for name in ("clamp_up", "clamp_down", "clamp"):
        scope[name] = function("tools/clamp", name)
    scope["scale_int"] = function("tools/draw", "scale_int")
    scope["_t"] = function("tools/rect", "_t")
    # Rect truncates each local coordinate before adding parent offsets.
    rect = type("Rect", (), {
        name: function("tools/rect", "Rect." + name)
        for name in ("__init__", "copy", "to_origin", "move_ip", "clip_ip")
    })
    rect.pos = property(function("tools/rect", "Rect.pos"))
    rect.size = property(function("tools/rect", "Rect.size"))
    scope.update(Rect=rect, R=rect, app=NS(locale=NS(get=str)))
    layer = type("Layer2D", (), {
        "__init__": function("engine/gl/renderer2d", "Layer2D.__init__"),
        "update_clip": function("engine/gl/renderer2d", "Layer2D.update_clip", (None, True)),
    })
    builder = type("Builder", (), {
        "_widgets": {"label", "separator", "button", "tool_button"}, "_stubs": {"text", "img"},
        "_create_rects_from_layout": function("engine/ui/builder", "Builder._create_rects_from_layout", ((0, 0),))
    })()
    return NS(rect=rect, layer=layer, builder=builder, make_layout=scope["make_layout"],
              separator=function("engine/ui/widgets/separator", "Separator.apply_natural_size"),
              function=function)


def _list(rect):
    return [int(v) for v in (*rect.pos, *rect.size)]


def _objects(nodes):
    keys = {id(node): name for name, node in nodes.items()}
    objects = {}

    def build(node):
        children = [build(child) for child in node.children]
        obj = NS(css_node=node, type=node.element_type, children=children, stubs=children)
        objects[keys[id(node)]] = obj
        return obj

    build(nodes["hq_sheet"])
    return objects


def _padding(node):
    return tuple(node.get_property(key, default=0) for key in _PADDING)


@lru_cache(maxsize=32)
def _window(game, font, scale, css, overrides):
    engine = _engine(game)
    nodes = d3_css.nodes(game, css, scale)
    root = nodes["hq_sheet"]
    for key, properties in overrides:
        nodes[key].set_declarations(dict(properties))
    if overrides:
        root.copy_style_properties()
    objects = _objects(nodes)
    config = game / "_packages/base/config/ui/yml/hq_sheet.yml"
    row = d3_css.yaml.safe_load(config.read_bytes())["children"][0]["children"][0]["children"]
    samples = {d["name"]: d["text"] for d in (*row[:2], *row[2]["children"])}
    natural, px = {}, {}

    def extents(text, node):
        # Scratch._extents: measure the original placeholder, then add padding.
        width, height = font.size(text, node.get_property("font-size"))
        left, top, right, bottom = _padding(node)
        natural[text] = [width, height]
        return width + left + right, height + top + bottom

    measure = engine.function("engine/ui/stub", "TextStub.apply_natural_size",
                              ui=NS(scratch=NS(text_extents=extents)))
    for name in _LABELS:
        text = objects[name + "/text"]
        node = text.css_node
        if (node.get_property("font-family"), node.get_property("font-weight")) != ("LiberationSerif", "bold"):
            raise ValueError("Expected Chinese mapping of LiberationSerif Bold")
        px[name] = node.get_property("font-size")
        text.text = samples[name]
        measure(text)
    objects["separator_h"].orientation = "horizontal"
    engine.separator(objects["separator_h"])
    engine.make_layout(root, None)
    root.manage_relative_positions()
    engine.builder._create_rects_from_layout(objects["hq_sheet"])

    # Builder._build:309,316 parents widgets directly to the window. Divs have
    # layout boxes but no render layers. Text stubs use their label's origin.
    window = engine.layer(None, objects["hq_sheet"].rect)
    rects = {name: _list(objects[name].rect) for name in (*_CONTAINERS, *_LABELS)}
    clips = {}
    for name in _LABELS:
        label = engine.layer(window, objects[name].rect)
        clips[name] = engine.layer(label, label.rect.to_origin())
        box = objects[name + "/text"].rect.copy()
        box.move_ip(label.pos)
        rects[name + "/text"] = _list(box)
    separator = nodes["separator_h"]
    x, y, w, h = rects["separator_h"]
    l, t, r, b = _padding(separator)
    # render_separator_bg:70–85 draws the two 1px bevels contiguously
    # between the two padding edges, in both standard and brass states.
    line = [x + l, y + t, w - l - r, h - t - b]
    return NS(objects=objects, rects=rects, px=px, clips=clips, natural=natural, line=line)


@lru_cache(maxsize=16384)
def _sprite(game, font, scale, css, overrides, name, text):
    window = _window(game, font, scale, css, overrides)
    engine = _engine(game)
    pos = window.clips[name].pos
    stub = window.objects[name + "/text"]
    if not text:
        box = (*map(int, pos), 0, 0)
        return box, box, box[:2], ""
    # Scratch._render_text:152–200 prepends a space for a negative first
    # bearing. Both the surface width and the Cairo origin use this delta.
    px = window.px[name]
    bearing = font.glyph_metrics(text[0], px)[0]
    delta = 0
    if bearing < 0:
        text = " " + text
        delta = -bearing - font.glyph_metrics(" ", px)[1]
    width, height = font.size(text, px)
    left, top, right, bottom = _padding(stub.css_node)
    size = width + delta + left + right, height + top + bottom
    # Use the original TextStub alignment with an in-memory atlas size.
    ui = NS(scratch=NS(ensure_text=lambda *_args, **_kw: size),
            atlases=NS(get_pixel_size=lambda key: key),
            rndr_2d=NS(add_sprite=lambda key, rect, layer: rect))
    update = engine.function("engine/ui/stub", "TextStub.update_sprite", (None,), ui=ui)
    instance = NS(text=text, enabled=True, css_node=stub.css_node, rect=stub.rect, layer=window.clips[name])
    update(instance)
    sprite = instance.sprite
    # Sprite2D.update_visible_rect:306–307 intersects the local sprite with
    # the accumulated layer clip before translating either into window space.
    visible = sprite.copy()
    visible.clip_ip(instance.layer.clip)
    visible.move_ip(pos)
    sprite.move_ip(pos)
    origin = int(sprite.x + delta + left), int(sprite.y + top)
    return tuple(_list(sprite)), tuple(_list(visible)), origin, text


def layout(game: Path, font, scale=150, *, title_px=None, general_px=None, title="VII US",
           general="Patton", cp_remaining="4", cp_total="/6", styles=None, css=None) -> dict:
    """Window-local pixels. Rectangles are [x,y,w,h], right/bottom exclusive.

    Pass actual override bytes as css. Optional title_px/general_px and styles
    inject unscaled declarations after CSS resolution for diagnostics only.
    Rasterize paint_text at font_px and place at ink_origins, then intersect
    that mask with visible. A clipped transparent margin need not cut any ink.
    """
    if not isinstance(scale, int) or scale <= 0:
        raise ValueError("Provide UI scale as an integer percentage")
    declarations = {k: dict(v) for k, v in (styles or {}).items()}
    for name, px in (("hq_name", title_px), ("general_name", general_px)):
        if px is not None:
            if type(px) is not int or px < 1:
                raise ValueError("Expected positive CSS pixels")
            declarations.setdefault(name, {})["font-size"] = px
    overrides = tuple((k, tuple(sorted(v.items()))) for k, v in sorted(declarations.items()))
    args = (Path(game), font, scale, css, overrides)
    w = _window(*args)
    values = dict(cp_remaining=cp_remaining, cp_total=cp_total, hq_name=title, general_name=general)
    result = {k: {} for k in ("sprites", "visible", "ink_origins", "paint_text")}
    for name, text in values.items():
        sprite, visible, origin, rendered = _sprite(*args, name, str(text))
        result["sprites"][name] = list(sprite)
        result["visible"][name] = list(visible)
        result["ink_origins"][name] = list(origin)
        result["paint_text"][name] = rendered
    return dict(**result, rects={k: list(v) for k, v in w.rects.items()}, font_px=dict(w.px),
                placeholders={k: list(v) for k, v in w.natural.items()}, separator_line=list(w.line),
                title_width=w.rects["hq_name"][2], general_width=w.rects["general_name"][2],
                cp_total_width=w.rects["cp_total"][2], cp_remaining_width=w.rects["cp_remaining"][2])
