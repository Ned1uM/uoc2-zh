"""Read-only adapters for the original text, image and layout methods."""

from copy import copy
from hashlib import sha256
from importlib import import_module
from importlib.util import MAGIC_NUMBER
import marshal
from math import ceil
from pathlib import Path
from struct import unpack
import sys
from types import CodeType, FunctionType, SimpleNamespace as NS

import e1_css as e1


RESEARCH = e1.ADAPTER.parent
RESEARCH_PINS = {
    "d3_css.py": e1.ADAPTER_SHA,
    "d3_layout.py": "f4a4de6e8d535b9c18b28ddd7d9945d7364f38f541c26ccc0992cd8acc06a503",
}
MULTILINE = "lib/engine/ui/widgets/multiline.pyc"
MULTILINE_SHA = "82c89f923b720c63d5b02712d8ae17ae290740fd4ffcd1b114d799b10db6d09a"
FONTS = {"Courier": "NotoSansMonoCJKsc", "LiberationMono": "NotoSansMonoCJKsc",
         "LiberationSans": "NotoSansCJKsc", "LiberationSerif": "NotoSerifCJKsc"}
PADDING = ("padding-left", "padding-top", "padding-right", "padding-bottom")


class Unmeasurable(ValueError):
    """An input needed for the specific fixture is unproven or missing."""


def _layout_engine(game):
    # Use the same audited adapters as D3. Only the CSS and layout helpers are
    # imported. All game code executed by them is pinned before deserialization.
    for name, digest in RESEARCH_PINS.items():
        path = RESEARCH / name
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected Phase 2 layout adapter {name}")
        loaded = sys.modules.get(path.stem)
        if loaded and Path(loaded.__file__).resolve() != path.resolve():
            raise ValueError(f"Unexpected already loaded layout adapter {name}")
    original_path = sys.path[:]
    sys.path.insert(0, str(RESEARCH))
    try:
        module = import_module("d3_layout")
        return module._engine(game)
    finally:
        sys.path[:] = original_path


def _multiline_methods(game, scratch, engine):
    raw = (game / MULTILINE).read_bytes()
    if raw[:4] != MAGIC_NUMBER or sha256(raw).hexdigest() != MULTILINE_SHA:
        raise ValueError(f"Unexpected Build 25892462 MultiLine module {MULTILINE}")
    scope = dict(__builtins__=dict(len=len, list=list, range=range, max=max, enumerate=enumerate, int=int),
                 clamp=engine.function("tools/clamp", "clamp"), ui=NS(scratch=scratch))
    code = marshal.loads(raw[16:])
    widget = next(c for c in code.co_consts if isinstance(c, CodeType) and c.co_name == "MultiLine")
    methods = {c.co_name: c for c in widget.co_consts if isinstance(c, CodeType)}
    return type("MultiLine", (NS,), {
        "lines": property(FunctionType(methods["lines"], scope)),
        "split_text": FunctionType(methods["split_text"], scope, argdefs=(None,)),
        "apply_natural_size": FunctionType(methods["apply_natural_size"], scope),
    })


def pad(node):
    return tuple(node.get_property(key, default=0) for key in PADDING)


def _font(node):
    family = node.get_property("font-family")
    weight = node.get_property("font-weight")
    px = node.get_property("font-size")
    if family not in FONTS or weight not in ("normal", "bold") or not isinstance(px, int) or px <= 0:
        raise Unmeasurable(f"Unknown stock font metrics: {family}/{weight}/{px}")
    suffix = "Bold" if weight == "bold" else "Regular"
    return f"assets/fonts/{FONTS[family]}-{suffix}.otf", px


def at_own_box(obj):
    return [int(v) for v in (*obj.rect.pos, *obj.rect.size)]


class Runtime:
    def __init__(self, env):
        self.env = env
        self.game = Path(env.game).resolve(strict=True)
        self.rt = e1._native(self.game)
        self.engine = copy(_layout_engine(self.game))
        self.engine.builder = copy(self.engine.builder)
        self.engine.builder._widgets = self.rt.stubs._widgets | {"multiline", "decimal_label", "separator"}
        self.scratch = NS(text_extents=self.extents, get_img_size=self.image_extents)
        self.multi = _multiline_methods(self.game, self.scratch, self.engine)
        context = dict(ui=NS(scratch=self.scratch), app=NS(locale=NS(get=self.locale)),
                       scale_tuple_int=self.engine.function("tools/draw", "scale_tuple_int", (1.0,)))
        self.natural_text = self.engine.function("engine/ui/stub", "TextStub.apply_natural_size", **context)
        self.natural_img = self.engine.function("engine/ui/stub", "ImgStub.apply_natural_size", **context)
        self.natural_separator = self.engine.separator
        self.images = {}
        self.source_hashes = {}

    def locale(self, value):
        if not isinstance(value, str):
            return ""
        return self.env.lookup(value) if value.startswith(("id_", "idp_")) else value

    def extents(self, text, node):
        file, px = _font(node)
        w, h = self.env.extents(file, px, text)
        l, t, r, b = pad(node)
        return w + l + r, h + t + b

    def image(self, name):
        if name in self.images:
            return self.images[name]
        tail = Path(name + ".png")
        if tail.is_absolute() or ".." in tail.parts:
            raise Unmeasurable(f"Unrecognized stock image: {name}")
        path = self.game / "_packages/base/assets/surfaces" / tail
        if not path.is_file():
            raise Unmeasurable(f"Stock PNG bounds unverified: {name}")
        with path.open("rb") as stream:
            header = stream.read(24)
        if len(header) != 24 or header[:16] != b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR":
            raise Unmeasurable(f"Invalid stock PNG header: {name}")
        size = unpack(">II", header[16:])
        self.source_hashes[path.relative_to(self.game).as_posix()] = sha256(header).hexdigest()
        self.images[name] = size
        return size

    def image_extents(self, name, node):
        w, h = self.image(name)
        l, t, r, b = pad(node)
        return ceil(w / 2) + l + r, ceil(h / 2) + t + b

    def template(self, stem):
        path = self.game / e1.YML / (stem + ".yml")
        raw = path.read_bytes()
        return e1._record(self.rt.yaml, self.rt.yaml.safe_load(raw), self.rt.yaml.compose(raw))

    def styles(self, css, scale):
        styles, applied = self.rt.load(css + ".css", scale, "chi")
        if styles.errors:
            raise Unmeasurable(f"Stock CSS did not parse: {css}")
        return styles, applied

    def multi_row(self, node, text, rect=None, lines=None):
        widget = self.multi(text=text, css_node=node, _lines=lines, rect=rect)
        widget.apply_natural_size()
        return self.multiline_result(widget)

    def multiline_result(self, widget):
        node = widget.css_node
        initial = node.get_property("width", use_fallback=False)
        rect = widget.rect
        if initial is None and rect is None:
            raise Unmeasurable("MultiLine has neither a fixed initial width nor a layout rectangle")
        width = rect.w if rect is not None else initial
        fragments = widget.split_text(width)
        if widget.lines is None:
            raise Unmeasurable("MultiLine leaves the line budget to runtime geometry")
        l, t, r, b = pad(node)
        visible = fragments[:widget.lines]
        return dict(width=max(0, width - l - r), row_width=width, reserved=l + r,
                    initial_width=initial, line_height=self.extents("", node)[1], line_limit=widget.lines,
                    lines=visible, line_widths=[self.extents(line, node)[0] - l - r for line in visible],
                    clipped_lines=fragments[widget.lines:])

    def replay(self, stem, css, scale, record, *, root_width=None, root_height=None):
        styles, applied = self.styles(css, scale)
        root, entries = e1._tree(self.rt, record, stem, "")
        # E1 includes hypothetical text stubs. Builder only puts real shorthands
        # into layout, so drop these unless the fixture supplied their value.
        for key, entry in list(entries.items()):
            if entry.stub and entry.conditional:
                entry.node.parent.children.remove(entry.node)
                del entries[key]
        root._ui_scale = applied or 100
        styles.apply_style(root)
        if root_width is not None:
            root.set_style("width", root_width)
        if root_height is not None:
            root.set_style("height", root_height)
        reverse = {id(e.node): k for k, e in entries.items()}
        objects, multiline = {}, {}

        def build(node):
            key = reverse[id(node)]
            entry = entries[key]
            raw = entry.record.raw
            kw = raw.get("kwargs") or {}
            own = {"css_node": node, "type": node.element_type, "children": [], "stubs": []}
            if node.element_type == "multiline":
                obj = self.multi(**own, text=self.locale(raw.get("text", kw.get("text"))),
                                 _lines=raw.get("lines", kw.get("lines")))
                obj.apply_natural_size()
                multiline[key] = obj
            else:
                obj = NS(**own)
                if node.element_type == "text":
                    attr = node.identifier if entry.stub else "text"
                    obj.text = raw.get(attr, kw.get(attr, ""))
                    self.natural_text(obj)
                elif node.element_type == "img":
                    attr = node.identifier if entry.stub else "img"
                    obj.img_name = raw.get(attr, kw.get(attr))
                    self.natural_img(obj)
                elif node.element_type == "separator":
                    obj.orientation = raw.get("orientation", kw.get("orientation", "horizontal"))
                    self.natural_separator(obj)
                elif node.element_type == "label":
                    self.label_size(obj, raw.get("background") or kw.get("background") or {})
            objects[key] = obj
            for child in node.children:
                child_obj = build(child)
                (obj.stubs if child_obj.type in {"text", "img"} else obj.children).append(child_obj)
            return obj

        window = build(root)
        self.engine.make_layout(root, None)
        root.manage_relative_positions()
        self.engine.builder._create_rects_from_layout(window)
        return NS(window=window, objects=objects, multiline=multiline, entries=entries, scale=root._ui_scale,
                  css_files=[f.name for f in styles.filenames if f is not None])

    def label_size(self, obj, background):
        kind = background.get("custom_class")
        if kind not in {"fixed_bg", "hq_upgrade_bg", "game_upgrade_bg"}:
            return
        if kind != "fixed_bg":
            raise Unmeasurable(f"Unhandled natural-size label renderer: {kind}")
        name = background.get("fixed_image")
        if not name:
            data = background.get("custom_data") or "default"
            path = self.game / e1.CONFIG / "ui/custom/fixed_bg" / (data + ".yml")
            if not path.is_file():
                raise Unmeasurable(f"Unverified fixed label background: {data}")
            meta = self.rt.yaml.safe_load(path.read_bytes())
            name = meta.get("fixed_bg")
        if not isinstance(name, str):
            raise Unmeasurable("Fixed label background lacks a PNG name")
        try:
            w, h = self.image(name)
        except Unmeasurable:
            w, h = self.image(name + "_neutral")
        css = obj.css_node
        ratio = css.ui_scale_f / 2
        clamp = self.engine.function("tools/clamp", "clamp")
        for prop, value in (("width", w), ("height", h)):
            css.set_style(prop, clamp(css.get_property("min-" + prop), ceil(value * ratio),
                                      css.get_property("max-" + prop)))


def by_name(record, name):
    matches = [r for r in e1._walk(record) if r.raw.get("name") == name]
    if len(matches) != 1:
        raise Unmeasurable(f"Expected a unique fixture node {name}")
    return matches[0]


def append(parent, raw):
    record = NS(raw=raw, address=parent.address + (len(parent.children),), line=parent.line,
                entries=[], children=[], synthetic="Phase 2 fixture")
    parent.children.append(record)
    return record
