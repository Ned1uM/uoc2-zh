"""Offline replay of the reinforcement HQ range multiline, without drawing a window."""
import importlib.util
from io import BytesIO
import marshal
from pathlib import Path
from types import FunctionType, SimpleNamespace as NS

import d3_css
import d3_layout
from d3_font import Fonts
from d3_metrics import SCALES
from d3_roster import load_dictionary, pinned
from d2_cases import descendants


_WIDGET = "lib/engine/ui/widgets/multiline.pyc"
_CSS = "_packages/base/config/ui/css/tooltip_enroute_hq.css"
_YML = "_packages/base/config/ui/yml/tooltip_enroute_hq.yml"
_INPUTS = {
    _WIDGET: "82c89f923b720c63d5b02712d8ae17ae290740fd4ffcd1b114d799b10db6d09a",
    _CSS: "3c004af7bad6c0506cd0ff7574a2af1973cc57e4a83067d2daf3e1142e4aa3c0",
    _YML: "07e73e0e484b2318a26aedd3d9a56ece5240cf8a71a54c8a0032808a05d19693",
}


def verify(game: Path, base_zip: Path, font: Fonts) -> dict:
    data = {path: pinned(game / path, h) for path, h in _INPUTS.items()}
    if data[_WIDGET][:4] != importlib.util.MAGIC_NUMBER:
        raise ValueError("需使用与原版字节码匹配的 Python 3.14")
    fmt = load_dictionary(base_zip)["id_range_trucks"]
    engine = d3_layout._engine(game)
    css = d3_css._Replay(game).mod
    styles = css.CSS(BytesIO(data[_CSS]))
    window = d3_css.yaml.safe_load(data[_YML])
    content = window["children"][0]
    field = next(c for c in content["children"] if c["name"] == "text_range")
    if (styles.errors or "tooltip_enroute_hq" not in css.get_ui_scaling_conf().enabled
            or field["type"] != "multiline" or field.get("lines") is not None):
        raise ValueError("增援浮窗结构或缩放配置有变")

    # The original widget measures text with Scratch._extents. This field has no
    # padding. Capture each requested TextStub without creating atlas sprites.
    def measure(text, node):
        return font.size(text, node.get_property("font-size"), "serif")

    env = dict(__builtins__=dict(len=len, list=list, range=range, max=max, enumerate=enumerate),
               R=engine.rect, clamp=engine.function("tools/clamp", "clamp"),
               ui=NS(scratch=NS(text_extents=measure)),
               Backgrounds=lambda *_: NS(init_state=lambda *_: None),
               TextStub=lambda **kw: NS(css_node=NS(), **kw))
    methods = {c.co_qualname: c for c in descendants(marshal.loads(data[_WIDGET][16:]))}

    class Field(NS):
        lines = property(FunctionType(methods["MultiLine.lines"], env))
        split_text = FunctionType(methods["MultiLine.split_text"], env, "split_text", (None,))
        size = FunctionType(methods["MultiLine.apply_natural_size"], env)
        activate = FunctionType(methods["MultiLine.on_enter__active"], env)

    def case(scale, mp, trucks):
        root, body, node = [css.CssNode(d["type"], d["name"], d["type"], d.get("classes"))
                            for d in (window, content, field)]
        root.add_child(body)
        body.add_child(node)
        root._ui_scale = scale
        styles.apply_style(root)
        width, px = node.get_property("width"), node.get_property("font-size")
        if ((width, px) != (170 * scale // 100, 14 * scale // 100)
                or node.get_property("font-family") != "LiberationSerif"
                or node.get_property("font-weight") != "normal" or any(d3_layout._padding(node))):
            raise ValueError("增援范围样式与测量条件不符")
        text, stubs = fmt.format(mp, trucks), []
        widget = Field(text=text, _lines=None, css_node=node, layer=None,
                       stubs=NS(append_stub=stubs.append, activate=lambda *_: None))
        widget.size()
        height = node.style["height"]
        # Supply the requested rectangle, not a full-window layout or screen clip.
        widget.rect = engine.rect(0, 0, width, height)
        widget.activate(None)
        lines = [stub.text for stub in stubs]
        widths = [measure(line, node)[0] for line in lines]
        y = [int(s.rect.pos[1]) for s in stubs]
        step = measure("", node)[1]
        expected = [text[:-1], "）"] if mp == 10 else [text]
        if (lines != expected or "".join(lines) != text or max(widths) > width
                or height != len(lines) * step or y != list(range(0, height, step))):
            raise ValueError(f"增援浮窗折行结果变化 {scale}% {text} {lines}")
        return dict(text=text, font_px=px, limit=width, unwrapped=measure(text, node)[0],
                    lines=lines, widths=widths, height=height, y=y)

    return dict(input_sha256=_INPUTS, whole_window_verified=False,
                scales={str(s): [case(s, 8, 2), case(s, 10, 3)] for s in SCALES})
