"""Language-specific stock MultiLine frames and exact native line splitting."""

from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace as NS

from p3_shared import english_file
import e1_css as e1
from p2_window_native import Runtime, Unmeasurable, _font, _multiline_methods, at_own_box, pad
from p2_windows import _doc_template


TAIL = frozenset("）)]】〕］｝}〉》」』”’、。，．，！？；：!?.,;:…％%")


class English(Runtime):
    """Re-run Builder routes in English, including explicitly selected overlay files."""

    def styles(self, css, scale):
        styles, applied = self.rt.load(css + ".css", scale, "eng")
        if styles.errors:
            raise Unmeasurable(f"英文 CSS 未完成解析 {css}")
        return styles, applied

    def locale(self, value):
        if not isinstance(value, str):
            return ""
        if value.startswith(("id_", "idp_")):
            return self.env.tr(value, "en") or ""
        return value

    def extents(self, text, node):
        file, px = resolve_english(node)
        if "\n" in text or "\r" in text or px is None or file not in self.env.raster.files:
            raise Unmeasurable("英文模板包含未核定的字库或单行输入")
        width, height = self.env.extents(file, px, text)
        left, top, right, bottom = pad(node)
        return width + left + right, height + top + bottom


class Official(Runtime):
    def locale(self, value):
        if isinstance(value, str) and value.startswith(("id_", "idp_")):
            return self.env.tr(value, "official") or ""
        return super().locale(value)


def resolve_english(node):
    return (english_file(node.get_property("font-family"), node.get_property("font-weight"),
                         node.get_property("font-style")), node.get_property("font-size"))


def _window_for(env, cid):
    stem, name = cid.split("#", 1)
    alt = "campaign" if name.endswith("@campaign") else "observer" if name.endswith("@observer") else ""
    info = env.controls[cid]
    paths = [Path(path).stem for path in info.get("css_files", []) if not path.endswith("/shared.css")]
    if not paths:
        return None
    return stem, alt, paths[0], info.get("css_route_source")


def _native_frame(entry, assumed):
    node = entry.node
    raw = entry.record.raw
    kwargs = raw.get("kwargs") or {}
    return dict(padding=pad(node), initial=node.get_property("width", use_fallback=False),
                hard_lines=raw.get("lines", kwargs.get("lines")), fixed_height=node.get_property("height", use_fallback=False),
                max_height=node.get_property("max-height", use_fallback=False),
                scale_applied=node.ui_scale, width_basis=assumed)


def inserted_frames(rt, stem, css, scale, profile, record, children, basis):
    """Validate inserted controls against their declared and assigned text slots."""
    styles, applied = rt.styles(css, scale)
    root, entries = e1._tree(rt.rt, record, stem, "")
    root._ui_scale = applied or 100
    styles.apply_style(root)
    chosen = {cid: _native_frame(entry, basis) for cid, entry in entries.items()
              if entry.record.address in children and entry.node.element_type == "multiline"}
    replay = rt.replay(stem, css, scale, record)
    if profile == "en" and any(path.endswith("_chi.css") for path in replay.css_files):
        raise ValueError("英文原版插入节点布局误加载简中覆盖")
    layout_nodes = {id(entry.node): key for key, entry in replay.entries.items()}
    result = {}
    for cid, info in chosen.items():
        src = entries[cid]
        obj = replay.multiline[cid]
        x, _, width, _ = at_own_box(obj)
        left, _, right, _ = info["padding"]
        text_left, text_right = x + left, x + width - right
        parent = obj.css_node.parent
        while parent is not None:
            box = replay.objects[layout_nodes[id(parent)]]
            outer_left, _, outer_width, _ = at_own_box(box)
            text_left = max(text_left, outer_left)
            text_right = min(text_right, outer_left + outer_width)
            parent = parent.parent
        net = text_right - text_left
        if width != info["initial"] or net != width - left - right or net <= 0:
            continue
        font = resolve_english(src.node) if profile == "en" else _font(src.node)
        result[src.record.address] = info | dict(limit=net, row_width=width, css_files=replay.css_files, font=font)
    return result


class Native:
    def __init__(self, env):
        self.env = env
        self.chinese = Runtime(env)
        self.english = English(env)
        self.official = Official(env)
        self.runtimes = {"en": self.english, "official": self.official, "base": self.chinese}
        self.engine = self.chinese.engine
        self.metrics_native = _multiline_methods(env.game, NS(text_extents=self._extents), self.engine)
        self.layout_pins = self.english.source_hashes
        self.calculate = lru_cache(maxsize=30000)(self._calculate)

    def frames(self, samples):
        """Use one unmodified stock template per route, language and scale."""
        groups = defaultdict(dict)
        for (cid, scale), text in sorted(samples.items()):
            route = _window_for(self.env, cid)
            if route:
                groups[route, scale][cid] = text
        result = {"chi": {}, "eng": {}}
        for ((stem, suffix, css, route), scale), texts in groups.items():
            mapping = {cid: cid for cid in texts}
            for lang, rt in (("chi", self.chinese), ("eng", self.english)):
                record = _doc_template(rt, stem, suffix, route, mapping, texts)
                styles, applied = rt.styles(css, scale)
                root, entries = e1._tree(rt.rt, record, stem, suffix)
                root._ui_scale = applied or 100
                styles.apply_style(root)
                files = [f.name for f in styles.filenames if f is not None]
                if lang == "eng" and any(p.endswith("_chi.css") for p in files):
                    raise ValueError("英文布局误加载简中覆盖")
                for cid in texts:
                    item = entries.get(cid)
                    if item and item.node.element_type == "multiline":
                        style = _native_frame(item, "原版级联声明") | {"css_files": files}
                        if lang == "eng":
                            style["font"] = resolve_english(item.node)
                        result[lang][cid, scale] = style
                if lang != "eng":
                    continue
                try:
                    # The width belongs to this replay, independent of the later
                    # height calculated for each tested text in the same slot.
                    replay = rt.replay(stem, css, scale, record)
                except Unmeasurable as exc:
                    for cid in texts:
                        if (cid, scale) in result[lang]:
                            result[lang][cid, scale]["gap"] = str(exc)
                    continue
                for cid in texts:
                    evidence = result[lang].get((cid, scale))
                    actual = cid.removesuffix("@" + suffix) if suffix else cid
                    obj = replay.multiline.get(actual)
                    if evidence is None or obj is None:
                        continue
                    left, _, right, _ = evidence["padding"]
                    x, _, width, _ = at_own_box(obj)
                    _, _, outer, _ = at_own_box(replay.window)
                    net = min(x + width - right, outer) - max(x + left, 0)
                    # Only use across the corpus if the full replay agrees with
                    # the control's own declaration. Relative/intrinsic rows
                    # need an instance-specific runtime layout instead.
                    if net > 0 and width == evidence["initial"] and net == width - left - right:
                        evidence.update(width_basis="英文原版窗口回放且自声明宽一致", limit=net, row_width=width)
                    elif evidence["initial"] is not None:
                        evidence["gap"] = "英文窗口实分与自声明宽或内边距不一致"
        return result

    def _extents(self, text, stub):
        width, height = self.env.extents(stub.file, stub.px, text)
        pl, pt, pr, pb = stub.padding
        return width + pl + pr, height + pt + pb

    def _calculate(self, text, file, px, padding, row_width, limit, hard_lines, fixed_height, max_height):
        stub = NS(file=file, px=px, padding=padding)
        widget = self.metrics_native(text=text, css_node=stub)
        lines = widget.split_text(row_width)
        raw_widths = [self.env.measure(file, px, line) for line in lines]
        # split_text constructs finished fragments with one trailing ASCII
        # space. Preserve that exact line, but exclude the blank from the
        # visual-advance check. Leading spaces still occupy real position.
        used = [self.env.measure(file, px, line.rstrip(" ")) if line.endswith(" ") else raw
                for line, raw in zip(lines, raw_widths, strict=True)]
        step = self._extents("", stub)[1]
        explicit = []
        if isinstance(hard_lines, int):
            explicit.append((hard_lines, "YML lines"))
        for value, proof in ((fixed_height, "CSS height"), (max_height, "CSS max-height")):
            if isinstance(value, int):
                explicit.append((max(0, value // step), proof))
        line_limit, constraint = min(explicit, default=(None, None))
        visible = lines if line_limit is None else lines[:line_limit]
        horizontal = any(advance > limit for advance in used[:line_limit])
        vertical = line_limit is not None and len(lines) > line_limit
        # Only flag a punctuation-only continuation, not punctuation attached
        # to a normal wrapped phrase or punctuation in single-line source text.
        tails = [i + 1 for i, line in enumerate(visible) if i and line.strip()
                 and all(char in TAIL for char in line.strip()) and any(s.strip() for s in visible[:i])]
        return dict(text=text, used=max(used, default=0), limit=limit, lines=lines,
                    line_widths=used, raw_widths=raw_widths, line_limit=line_limit, line_height=step,
                    tail=bool(tails), tail_lines=tails, clipped=vertical,
                    advance_overrun=horizontal, trailing_space_overrun=any(raw > limit >= natural
                        for raw, natural in zip(raw_widths[:line_limit], used[:line_limit], strict=True)),
                    clip_fixed_lines=vertical, line_constraint=constraint)
