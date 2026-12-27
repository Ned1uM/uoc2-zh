"""司令部详情顶部的离线合成与指针命中。坐标以窗口为原点，右、下边界不含。

用固定版本的原生 CSS、布局、SDL_ttf 字模、Cairo、绘字及分隔线函数，
通过内存字模适配器替换 SDL 表面指针。窗口与图层只回放排列和裁切算法。
不创建 UI、不发送事件、不判断实际屏幕位置、窗口间遮挡或玩家可达性。
"""
from collections import Counter
from functools import lru_cache
import importlib.util
import marshal
import os
from pathlib import Path
from types import FunctionType, SimpleNamespace as NS

import d3_css
import d3_layout
from d3_font import Fonts
from d3_metrics import GENERAL, LEADER, POPOV, TITLE, SCALES, GAP_STYLES
from d2_cases import descendants, pinned


_CAIRO = "3674d242044891315d6c52d00e77cebf993bb5929793c301adbbe43508039c57"
_MODULES = {
    "engine/ui/system": "fc859bfe28a3fb01f5660a5543a97d7fd254b9abbdebb7cf2b69c7ad513d3bff",
    "engine/ui/window": "e59b76dc0ff9579d62ec9d12212dc72598a5833f2710c47b50975edc5c04f402",
    "engine/ui/backgrounds": "356a9fd47ebb8f8e58a6354aa777942a91dadfa33bd579670165fd2cf9fb5800",
    "engine/ui/widgets/background": "0f58279d9416b54cd25cb931f8e14b25f55485eada0cbaeeb2bb8ccd6bbe4683",
    "engine/ui/widgets/label": "afea5f3640cd22a8720599d712e6bd099586a5e7abe13646990ec460d1a31cb5",
    "engine/ui/custom/hq_sheet_ovr": "5432d9b037fef5adce4d47116a49fdcc67185a11f071b38cde47c5f52e519082",
}
_CONFIG = "_packages/base/config/ui/custom/"
_OVERLAY = _CONFIG + "hq_sheet_ovr/default.yml"
_OVERLAY_HASH = "ad5bad6fb601de6179409779f715a0d9d27c07bf67ae4d5d09c0ca4581e367ce"
_CP = ("cp_remaining", "cp_total")
_STATES = (None, "brass", "suppressed", "brass_suppressed")
_DIVIDER = "separator_h"
_FAMILY = b"#hq_name { font-family: UoC2D2Bonus4; }"
_TRIAL = b"#hq_name { font-family: UoC2D2Bonus4; margin-bottom: -3px; }"


@lru_cache(maxsize=1)
def _runtime(game):
    # 除下列纯函数外，只核验输入。Cairo 扩展与 D1 的来源相同。
    engine = d3_layout._engine(game)
    ext = game / "lib/cairo/_cairo.cp314-win_amd64.pyd"
    pinned(ext, _CAIRO)
    with os.add_dll_directory(str(game / "bin/win64")):
        spec = importlib.util.spec_from_file_location("_cairo", ext)
        cairo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cairo)
    overlay = d3_css.yaml.safe_load(pinned(game / _OVERLAY, _OVERLAY_HASH))
    if overlay["overlay_rgba"][3] or overlay["surface"]:
        raise ValueError("默认前景不再透明")
    hashes = {"lib/" + k + ".pyc": h for k, h in _MODULES.items()}
    hashes.update(d3_layout._REFERENCES)
    raw = {path: pinned(game / path, h) for path, h in hashes.items()}

    def function(path, name, **context):
        data = raw["lib/" + path + ".pyc"]
        if data[:4] != importlib.util.MAGIC_NUMBER:
            raise ValueError("要求 Python 3.14")
        code = next(x for x in descendants(marshal.loads(data[16:])) if x.co_qualname == name)
        return FunctionType(code, dict(__builtins__={}, **context))

    scale = engine.function("tools/draw", "scale_namespace_int", SimpleNamespace=NS,
                            vars=vars, setattr=setattr)
    scale.__kwdefaults__ = {"tuples": ()}
    line = function("engine/ui/custom/separator", "render_separator_bg",
                    int=int, cairo=cairo, scale_namespace_int=scale)
    styles = {key: NS(**d3_css.yaml.safe_load(raw[_CONFIG + "separator_bg/" + key + ".yml"]))
              for key in ("default", "brass_sheet")}
    # Scratch 所需的两个指针转换均为恒等映射，输入始终为 Python 管理的 A8 副本。
    arrays = NS(ctypeslib=NS(as_array=lambda buffer, shape: buffer))
    types = NS(c_int=lambda v: NS(value=v), POINTER=lambda t: t, c_uint8=int, cast=lambda data, t: data)
    render = function("engine/gl/scratch", "Scratch._render_text", cairo=cairo, numpy=arrays,
                      logger=NS(debug=lambda msg: None), sdlttf=_Masks, WHITE=255, BLACK=0,
                      ord=ord, ctypes=types, range=range)
    state = function("engine/ui/widgets/label", "Label.set_text_css_state")
    return NS(cairo=cairo, separator=line, styles=styles, text=render, state=state, function=function)


def _raster(mask):
    if not mask or not mask[0] or any(not isinstance(row, bytes) or len(row) != len(mask[0]) for row in mask):
        raise ValueError("需要非空、等宽的 A8 字节行")
    return len(mask[0]), len(mask), b"".join(mask)


class _Masks:
    """对原生 Scratch._render_text 提供已栅格化的完整字模，含必要的前导空格。"""
    def __init__(self, font, px, text, raster):
        self.font, self.px, self.text, self.raster = font, px, text, raster

    def TTF_GlyphMetrics(self, code, left, right, bottom, top, advance):
        left.value, advance.value = self.font.glyph_metrics(chr(code), self.px)

    def TTF_RenderUTF8_Shaded(self, encoded, white, black):
        if encoded.decode() != self.text:
            raise ValueError("补空格路径与布局不一致")
        w, h, data = self.raster
        stride = (w + 3) & ~3
        buf = bytearray(stride*h)
        for y in range(h):
            buf[y*stride:y*stride+w] = data[y*w:(y+1)*w]
        return NS(contents=NS(w=w, h=h, pitch=stride, pixels=buf))


@lru_cache(maxsize=12)
def _nodes(game, scale, state):
    nodes = d3_css._Replay(game)._cascade(_FAMILY, scale, "chi")[0]
    # HQCtrl._init_sheet 调用标签方法，会把父节点的状态属性写回 text。
    text = NS(css_node=nodes["cp_total/text"], update_enabled=lambda enabled: None)
    label = NS(css_node=nodes["cp_total"], stubs=NS(text=text), in_state=lambda state: False)
    _runtime(game).state(label, state)
    return nodes


def paint(game, font, scale, frame, key, mask=None, state=None):
    """返回未作标签裁切的 (宽, 高, BGRA 预乘字节)。mask 为带补空格的原生 A8 行。"""
    if state not in _STATES or key not in (*_CP, TITLE, LEADER, _DIVIDER):
        raise ValueError("未知标签或状态")
    native = _runtime(game)
    nodes = _nodes(game, scale, state)
    if key == _DIVIDER:
        node = nodes[key]
        w, h = frame["rects"][key][2:]
        style = native.styles["brass_sheet" if state in ("brass", "brass_suppressed") else "default"]
        left, top, right, bottom = d3_layout._padding(node)
        pic = native.separator((w, h), style, node, "horizontal", left, right, top, bottom)
    else:
        text = frame["paint_text"][key]
        if not text:
            return 0, 0, b""
        w, h = frame["sprites"][key][2:]
        px = frame["font_px"][key]
        raster = font.mask(text, px) if mask is None else _raster(mask)
        run = _Masks(font, px, text, raster)
        node = nodes[key + "/text"]
        if node.get_property("font-size") != px:
            raise ValueError("字模与原生字号不符")
        # 字库里这几种名称均无首空格。仅去掉布局预补的一格，由原生方法再生成。
        pic = native.text(NS(_ttf_font=lambda node, state: run), text.removeprefix(" "),
                          True, node, None, None)
    pic.flush()
    if (pic.get_width(), pic.get_height(), pic.get_stride()) != (w, h, w*4):
        raise ValueError(f"{key} 图层与布局尺寸不符")
    return w, h, bytes(pic.get_data())


class _Sizes:
    """复用 Alpha 1 原生布局，只为实际标题的文字表面提供新尺寸。"""
    def __init__(self, font, scale, masks):
        self.font, self.scale, self.masks = font, scale, masks
        self.glyph_metrics = font.glyph_metrics

    def size(self, text, px):
        if px == 20*self.scale//100:
            mask = self.masks.get((self.scale, text.removeprefix(" ")))
            if mask is not None:
                return len(mask[0]), len(mask)
        return self.font.size(text, px)


def layout(game, font, scale, masks, **kwargs):
    """与 d3_layout.layout 兼容，标题使用传入的字模尺寸。样式对照传 styles=GAP_STYLES。"""
    return d3_layout.layout(game, _Sizes(font, scale, masks), scale, **kwargs)


def _count(a):
    return len(a) - a.count(0)


def _crop(raster, origin, rect):
    """按窗口坐标裁切一个 A8 图层，返回逐行数据（保留全透明行）。"""
    w, h, alpha = raster
    x, y = origin
    left, top, width, height = rect
    lo, hi = max(0, left-x), min(w, left+width-x)
    if lo >= hi:
        return {}
    return {y+j: alpha[j*w+lo:j*w+hi] for j in range(max(0, top-y), min(h, top+height-y))}


_HIGH = bytes(int(i >= 128) for i in range(256))


def _measure(frame, key, body, painted):
    """先裁切字模和实际贴图，再按已逐像素验证的实心分隔线测量主字和纯阴影。"""
    x, y, w, h = frame["visible"][key]
    ox, oy = frame["ink_origins"][key]
    sx, sy, sw, sh = frame["separator_line"]
    left, top = max(x, sx), max(y, sy)
    line = left, top, max(0, min(x+w, sx+sw)-left), max(0, min(y+h, sy+sh)-top)
    px, py, pw, ph = frame["sprites"][key]
    pic = pw, ph, painted[2][3::4]
    if painted[:2] != (pw, ph) or len(pic[2]) != pw*ph:
        raise ValueError("贴图与布局不符")
    visible = _crop(body, (ox, oy), (x, y, w, h))
    actual = _crop(pic, (px, py), (x, y, w, h))
    ink = b"".join(_crop(body, (ox, oy), line).values())
    combined = b"".join(_crop(pic, (px, py), line).values())
    rows = [i for i, a in visible.items() if _count(a)]
    dark = [i for i in rows if max(visible[i]) >= 128]
    layers = [i for i, a in actual.items() if _count(a)]
    if not dark or not layers or min(rows) < min(layers) or max(rows) > max(layers):
        raise ValueError("主字缺失或越出合成图层")
    full_w, full_h, raw = body
    total = _count(raw)
    return dict(width=pw, clipped_width=pw-w,
                lost_x=total-sum(map(_count, _crop(body, (ox, oy), (x, oy, w, full_h)).values())),
                lost_y=total-sum(map(_count, _crop(body, (ox, oy), (ox, y, full_w, h)).values())),
                lost_painted=_count(pic[2])-sum(map(_count, actual.values())),
                body_pixels=sum(map(_count, visible.values())), covered=_count(ink),
                covered_128=ink.translate(_HIGH).count(1), covered_255=ink.count(255),
                covered_shadow_only=_count(combined)-_count(ink),
                body_y=[min(rows), max(rows)+1], dark_y=[min(dark), max(dark)+1],
                painted_y=[min(layers), max(layers)+1])


def _tree(game, font, scale, styles):
    """保留上半部的原生层级。下半部从 main_row 起，位于所有测点之外。"""
    engine = d3_layout._engine(game)
    native = _runtime(game)
    overrides = ((TITLE, (("margin-bottom", -3),)),) if styles else ()
    w = d3_layout._window(game, font, scale, None, overrides)
    objects = w.objects
    keys = {id(obj): key for key, obj in objects.items()}
    rect = type("Rect", (engine.rect,), {"collide_point": engine.function("tools/rect", "Rect.collide_point")})
    all_widgets = native.function("engine/ui/window", "Window.all_widgets")
    all_widgets.__defaults__ = (None,)
    window = type("Window", (), {"all_widgets": all_widgets})()
    window.rect = rect(*w.rects["hq_sheet"])

    def node(obj):
        key = keys[id(obj)]
        item = NS(name=key, type=obj.type, rect=rect(*d3_layout._list(obj.rect)),
                  mouse_focus_accept=obj.type == "label")
        if obj.type == "div":
            item.children = [node(c) for c in obj.children if keys[id(c)] != "main_row"]
        return item

    # Builder.create_window 首插背景、末插前景。Separator 和 Overlay 均拒绝鼠标焦点。
    window.children = [NS(type="background", name="_background", rect=window.rect, mouse_focus_accept=True),
                       node(objects["content"]),
                       NS(type="overlay", name="_overlay", rect=window.rect, mouse_focus_accept=False)]
    if objects["main_row"].rect.y < max(w.rects[k][1]+w.rects[k][3] for k in (*_CP, TITLE, LEADER)):
        raise ValueError("下半部与测量区域相交，需重查子控件")
    # Window.activate 顺序激活各控件。每个文字层/背景层只放置一个标记，
    # 以真实顶点顺序验证后画的不透明分隔线是否会盖住先画的将领姓名。
    layer = type("Layer", (engine.layer,), {"reorder_vb": engine.function(
        "engine/gl/renderer2d", "Layer2D.reorder_vb", N_VERT_PER_QUAD=4)})
    add = engine.function("engine/gl/renderer2d", "Renderer2D.add_layer", Layer2D=layer)
    parent = layer(None, window.rect)
    upload = []
    for obj in window.all_widgets():
        widget = add(None, obj.rect, parent)
        child = add(None, obj.rect.to_origin(), widget)
        child.sprites.append(NS(vb_pos=-1, name=obj.name))
    parent.reorder_vb(0, [], NS(add=lambda marker: upload.append(marker.name)))
    if upload != ["_background", *_CP, TITLE, LEADER, _DIVIDER, "_overlay"]:
        raise ValueError("顶部标签的图层顺序发生变化")
    return window, w.rects, upload


def _hits(game, font, scale, styles):
    """回放窗口内反向命中，检查两个 CP 框及其一像素外圈、标题与将领重合带。"""
    window, rects, order = _tree(game, font, scale, styles)
    native = _runtime(game)
    system = type("System", (), {
        "_reversed_children_collide": native.function("engine/ui/system",
                                                      "UISystem._reversed_children_collide", reversed=reversed),
        "find": native.function("engine/ui/system", "UISystem._find_target_in_window"),
    })()

    def lookup(x, y):
        system._UISystem__drop_shadow = False
        return getattr(system.find(window, (x, y)), "name", None)

    def points(rect, border=0):
        x, y, w, h = rect
        return {(u, v) for u in range(x-border, x+w+border) for v in range(y-border, y+h+border)}

    cp = {k: points(rects[k]) for k in _CP}
    check = set.union(*(points(rects[k], 1) for k in _CP))
    actual = Counter()
    for p in check:
        target = lookup(*p)
        for k in _CP:
            if (p in cp[k]) != (target == k):
                raise ValueError(f"指挥点命中异常 {p} {k} {target}")
        if target in _CP:
            actual[target] += 1
    band = points(rects[TITLE]) & points(rects[LEADER])
    if any(lookup(*p) != LEADER for p in band):
        raise ValueError("标签交叠带命中异常")
    return dict(cp_pixels=dict(actual), cp_points_with_rim=len(check), title_to_general=len(band),
                draw_order=order)


def _check_css(game, css, scale):
    replay = d3_css._Replay(game)
    stock, base, _ = replay._cascade(None, scale, "chi")
    for rule, margin in ((css, 0), (_TRIAL, -3)):
        nodes, parsed, _ = replay._cascade(rule, scale, "chi")
        selectors, declarations = parsed.rules[-1]
        expected = {"font-family": "UoC2D2Bonus4"}
        if margin:
            expected["margin-bottom"] = margin
        hits = [n.identifier for selector in selectors for n in selector.select(nodes["hq_sheet"])]
        if (len(parsed.rules) != len(base.rules)+1 or hits != [TITLE] or declarations != expected
                or nodes[TITLE+"/text"].get_property("font-family") != expected["font-family"]
                or nodes[TITLE].get_property("margin-bottom", default=0) != int(margin*scale/100)
                or d3_css._title_sizes(nodes, 20, scale) != d3_css._title_sizes(stock, 20, scale)):
            raise ValueError("标题样式超出约定范围")
        if not margin:
            delta = d3_css._diff(stock, nodes, replay.props.ALLOWED_PROPERTIES, _STATES)
            if delta != {k: ["font-family"] for k in (TITLE, TITLE+"/text")}:
                raise ValueError("原间距方案改变了其他属性")


def _check_line(game, font, scale, frame):
    ox, oy, w, h = frame["rects"][_DIVIDER]
    x, y, width, height = frame["separator_line"]
    line = bytearray(w*h)
    for j in range(y-oy, y-oy+height):
        start = j*w+x-ox
        line[start:start+width] = b"\xff"*width
    palettes = {}
    for state in _STATES:
        pixels = paint(game, font, scale, frame, _DIVIDER, state=state)[2]
        if pixels[3::4] != line:
            raise ValueError("分隔线并非预期的全不透明线段")
        i = 4*((y-oy)*w+x-ox)
        palettes[state] = [pixels[p:p+3][::-1].hex() for p in (i, i+4*w*(height-1))]
    if (palettes[None] != palettes["suppressed"] or palettes["brass"] != palettes["brass_suppressed"]
            or palettes[None] == palettes["brass"]):
        raise ValueError("分隔线状态选择不符")
    return dict(rect=frame["separator_line"], opaque_pixels=width*height,
                unit_rgb=palettes[None], hq_rgb=palettes["brass"])


def _paint_styles(game, scale):
    """解析状态写回后的实际绘字属性。Scratch 每步阴影强制使用 0.5 不透明度。"""
    def rgb(color):
        return bytes(round(v*255) for v in color[:3]).hex()

    def style(key, state):
        node = _nodes(game, scale, state)[key+"/text"]
        color = node.get_property("color")
        if color.alpha != 1:
            raise ValueError("非实色笔画需重查透明度阈值")
        data = dict(rgb=rgb(color), shadow_offsets=[])
        shadow = node.get_property("text-shadow")
        if shadow:
            x, y, r, tint = shadow
            if x % r or y % r:
                raise ValueError("阴影偏移不再为整像素")
            data.update(shadow_rgb=rgb(tint), shadow_alpha=0.5,
                        shadow_offsets=[[x*i//r, y*i//r] for i in range(1, r+1)])
        return data

    fixed = {k: style(k, None) for k in (TITLE, LEADER, "cp_remaining")}
    if any(style(k, s) != fixed[k] for s in _STATES[1:] for k in fixed):
        raise ValueError("控制器状态改变了其他标签")
    return dict(**fixed, cp_total={s or "default": style("cp_total", s) for s in _STATES})


def _cp(game, font, scale, sizes, normal, trial):
    from d3_cp import _cases
    # 重放控制器实际使用的余点、上限、样式组合。不同补给触发相同三元组时只画一次。
    cases = dict.fromkeys(expected[:3] for _, expected in _cases())
    examples, unique = {}, {}
    for remaining, total, state in cases:
        args = dict(cp_remaining=remaining, cp_total=total)
        frame = d3_layout.layout(game, sizes, scale, **args)
        shifted = d3_layout.layout(game, sizes, scale, styles=GAP_STYLES, **args)
        if frame["rects"] != normal["rects"] or shifted["rects"] != trial["rects"]:
            raise ValueError("替换指挥点改变了布局")
        for key in _CP:
            if any(frame[k][key] != shifted[k][key] for k in ("sprites", "visible", "ink_origins", "font_px")):
                raise ValueError("间距对照改变了指挥点")
            text = frame["paint_text"][key]
            token = key, text, state
            if token not in unique:
                body = font.mask(text, frame["font_px"][key])
                painted = paint(game, font, scale, frame, key, state=state)
                metric = _measure(frame, key, body, painted)
                if any(metric[k] for k in ("lost_x", "lost_y", "lost_painted", "covered", "covered_shadow_only")):
                    raise ValueError(f"指挥点发生裁切或遮挡 {token}")
                unique[token] = metric
        value = remaining + total
        if value in ("3/3", "9/9", "0/-", "1/1"):
            examples.setdefault(value, []).append(state or "default")
    rects = normal["rects"]

    def right(k):
        return rects[k][0]+rects[k][2]

    # 控件框不相交，精灵均经各自标签裁切。故所有已测 CP 可与任一标题、将领组合。
    if not (right("cp_remaining") <= rects["cp_total"][0] and
            right("cp_total") <= min(rects[TITLE][0], rects[LEADER][0])):
        raise ValueError("指挥点与右栏存在横向交叠")
    return dict(display_pairs=len({case[:2] for case in cases}), state_triples=len(cases),
                painted_variants=len(unique), examples=examples, paint_styles=_paint_styles(game, scale),
                rects={key: rects[key] for key in _CP}, font_px=normal["font_px"]["cp_total"],
                cropped_or_covered=0, horizontal_gap=rects[TITLE][0]-right("cp_total"))


def _names(game, font, scale, sizes, template, shifted, pairs):
    titles, generals, trial = {}, {}, {}
    for name, general in sorted(pairs):
        args = dict(title=name, general=general)
        f = d3_layout.layout(game, sizes, scale, **args)
        t = d3_layout.layout(game, sizes, scale, styles=GAP_STYLES, **args)
        if (f["rects"] != template["rects"] or t["rects"] != shifted["rects"]
                or any(f[k][TITLE] != t[k][TITLE] for k in ("sprites", "visible", "ink_origins"))):
            raise ValueError("按出场记录替换文字后重新分配了标签")
        if name not in titles:
            mask = sizes.masks[scale, name]
            body = _raster(mask)
            if (f["paint_text"][TITLE] != name
                    and body != font.mask(f["paint_text"][TITLE], f["font_px"][TITLE])):
                raise ValueError("负首字距标题的空格或字模发生变化")
            pic = paint(game, font, scale, f, TITLE, mask)
            titles[name] = _measure(f, TITLE, body, pic)
        if not general:
            if any(paint(game, font, scale, fr, LEADER) != (0, 0, b"") for fr in (f, t)):
                raise ValueError("空将领仍有贴图")
        elif general not in generals:
            body = font.mask(f["paint_text"][LEADER], f["font_px"][LEADER])
            pic = paint(game, font, scale, f, LEADER)
            generals[general] = _measure(f, LEADER, body, pic)
            # 仅变更标签的 y 偏移，字模、阴影和尺寸不变。
            trial[general] = _measure(t, LEADER, body, pic)
    return titles, generals, trial


def _stats(frame, pairs, titles, leaders):
    nonempty = [(n, g) for n, g in pairs if g]
    y = frame["separator_line"][1]
    gaps = {}
    for key in ("body_y", "dark_y", "painted_y"):
        between = min(leaders[g][key][0]-titles[n][key][1] for n, g in nonempty)
        divider = y-max(r[key][1] for r in leaders.values())
        if between < 0:
            raise ValueError("标题与将领存在墨迹行交叠")
        gaps[key] = dict(between=between, divider=divider)

    def count(key):
        return sum(bool(r[key]) for r in leaders.values())

    cut = sorted(g for g, r in leaders.items() if r["lost_x"])
    if cut != [GENERAL] or count("lost_y"):
        raise ValueError("将领本体裁切范围变化")
    return dict(general_rect=frame["rects"][LEADER], min_clear_rows=gaps, horizontal_cut=cut,
                vertical_cut=count("lost_y"), covered_names=count("covered"),
                covered_names_128=count("covered_128"), covered_names_255=count("covered_255"),
                covered_pairs=sum(bool(leaders[g]["covered"]) for n, g in nonempty),
                covered_deployments=sum(pairs[n, g] for n, g in nonempty if leaders[g]["covered"]),
                shadow_without_body=sum(bool(r["covered_shadow_only"]) and not r["covered"]
                                        for r in leaders.values()),
                examples={k: leaders[k] for k in ("波波夫", "安德森", GENERAL)})


def _scale(game, font, scale, css, pairs, masks):
    _check_css(game, css, scale)
    sizes = _Sizes(font, scale, masks)
    before = d3_layout.layout(game, font, scale)
    normal = d3_layout.layout(game, sizes, scale)
    shifted = d3_layout.layout(game, sizes, scale, styles=GAP_STYLES)
    if before != normal:
        raise ValueError("占位符改变了初始布局")
    for key, rect in normal["rects"].items():
        expected = list(rect)
        if key in (LEADER, LEADER+"/text"):
            expected[1] += int(-3*scale/100)
        if expected != shifted["rects"][key]:
            raise ValueError(f"间距试验发生意外位移 {key}")
    line = _check_line(game, font, scale, normal)
    cp = _cp(game, font, scale, sizes, normal, shifted)
    titles, leaders, trial = _names(game, font, scale, sizes, normal, shifted, pairs)
    standard = _stats(normal, pairs, titles, leaders)
    experiment = _stats(shifted, pairs, titles, trial)
    if experiment["covered_names"] or experiment["shadow_without_body"]:
        raise ValueError("间距对照仍有遮挡")
    standard["pointer"] = _hits(game, sizes, scale, None)
    experiment["pointer"] = _hits(game, sizes, scale, GAP_STYLES)
    if standard["pointer"] != _hits(game, font, scale, None):
        raise ValueError("字体替换改变了命中结果")
    return dict(title_rect=normal["rects"][TITLE], title_px=normal["font_px"][TITLE],
                general_px=normal["font_px"][LEADER], divider=line, cp=cp, unchanged_spacing=standard,
                margin_minus_3_trial=experiment, title_clipped_or_covered=sum(
                    any(record[k] for k in ("lost_x", "lost_y", "lost_painted", "covered", "covered_shadow_only"))
                    for record in titles.values()))


def verify(game: Path, font: Fonts, deployment: list, css: bytes, masks: dict) -> dict:
    """对照全部实际搭配。相同显示文本共享栅格，不做无依据的姓名与部队交叉配对。"""
    pairs = Counter((row["name"], row["general"]) for row in deployment)
    titles = {n for n, _ in pairs}
    leaders = {g for _, g in pairs if g}
    empty = sum(v for (_, g), v in pairs.items() if not g)
    if (len(deployment), len(pairs), len(titles), len(leaders), empty) != (2028, 487, 288, 270, 139):
        raise ValueError("司令部出场范围变动")
    if not pairs[POPOV, "波波夫"]:
        raise ValueError("缺少旧反馈对应的搭配")
    if any((s, name) not in masks for name in titles for s in SCALES):
        raise ValueError("缺少实际标题字模")
    try:
        scales = {str(s): _scale(game, font, s, css, pairs, masks) for s in SCALES}
        if any(value["title_clipped_or_covered"] for value in scales.values()):
            raise ValueError("新标题发生裁切或遮挡")
        return dict(live_game_tested=False, mouse_events_sent=False, deployments=len(deployment),
                    unique_pairs=len(pairs), nonempty_pairs=sum(bool(g) for _, g in pairs),
                    empty_deployments=empty, titles=len(titles), generals=len(leaders),
                    selected_margin=0, trial_margin=-3, scales=scales,
                    inputs={**_MODULES, "cairo": _CAIRO, _OVERLAY: _OVERLAY_HASH},
                    scope="默认透明前景，选中司令部或指挥范围内部队。原生 CPU 贴图及图层顺序离线推算，"
                          "未模拟 OpenGL 采样、淡入淡出、超出指挥范围的前景、下半部内容或窗口间遮挡。",
                    measures="各矩形用 x、y、宽、高。各 y 区间右开。body_y 为任意非零主字，dark_y 为主字 "
                             "alpha≥128，painted_y 含阴影。先裁切再统计被后画实线覆盖的主字和纯阴影，"
                             "covered_255 只数全不透明主字。负间距表示纵向范围相交。")
    finally:
        d3_layout._sprite.cache_clear()
        d3_layout._window.cache_clear()
