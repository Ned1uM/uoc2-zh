"""Replay Build 25892462's scenario and legend headers on mounted Scratch faces.

The presenter chooses the size and line breaks. Its strict wrap threshold and
the physical inside edge of the frame are two different pixel coordinates.
"""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

D2 = Path(__file__).resolve().parents[1]
for directory in (D2 / "a4", D2, D2.parent / "stage2"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import a4_mount
from a2 import a2_legend
from a3 import a3_geometry
import d1_langguard as guard
import d1_layout as layout
import d1_paint as paint
from d1_paint import require
from d2_cases import CODE_HASHES, YAML_SHA256, locale_get, pinned
from d2_metrics import Raster, SCALES, pixels

PANELS = ("objective", "score")
PRESENTERS = {panel: f"uoc2/common/sheets/{panel}_sheet.pyc" for panel in (*PANELS, "legend")}
STOCK = "NotoSerifCJKsc-Bold.otf"
DRAW = "tools/draw.pyc"


def _inputs(rt, paths):
    p = rt.p
    for panel, name in PRESENTERS.items():
        digest = (a2_legend.INPUTS["lib/" + name] if panel == "legend"
                  else CODE_HASHES[f"common/sheets/{panel}_sheet"])
        pinned(p.LIB / name, digest)
    with (patch.dict(sys.modules), patch.object(guard, "probe", p, create=True),
          patch.object(guard, "d1", rt.iso, create=True)):
        guard.fingerprint()
        schema = guard.isolated("uoc2/constants", {
            "tools.data_validation": guard.validation_module(),
            "tools.yaml_": NS(yaml_load=guard.unexpected), "os.path": NS(join=os.path.join)})
        sheets = {}
        for panel in PANELS:
            files, raw = rt.iso.load_style(paths, panel + ".yml")
            parse = getattr(schema, panel + "_sheet_schema")
            old, new = parse(p.yaml.safe_load(files[0].read_bytes())), parse(raw)
            family = a4_mount.D2["score.title_font"]
            subtitle = a4_mount.D2.get(panel + ".subtitle_font", old.subtitle_font["font_family"])
            require(new.title_font == dict(old.title_font, font_family=family)
                    and new.subtitle_font == dict(old.subtitle_font, font_family=subtitle)
                    and new.side_padding == a4_mount.PADDINGS[panel], f"Unexpected {panel} header style")
            for key in ("title_pos", "subtitle_pos", "small_title_size", "small_title_y_offset"):
                require(getattr(new, key) == getattr(old, key), f"Changed {panel}.{key}")
            sheets[panel] = old, new
    require(sheets["score"][1].objective_font["font_family"] == family,
            "Expected both headers to share the score face")
    path = Path(paths.join_abs("localization", "chi", "strings.yml", package=None))
    words = p.yaml.load(pinned(path, YAML_SHA256), Loader=p.yaml.CSafeLoader)
    common = NS(**rt.iso.load_style(paths, "common.yml")[1])
    return sheets, common, words


@contextmanager
def _baseleft(rt, paths):
    """Reuse D1's guarded draw, SDL lifetime and uncut source-pixel capture."""
    methods = {}

    class Rect(rt.p.Rect):
        right = property(rt.p.native("tools/rect.pyc", "Rect.right", {}))

    def setup(source, tracker):
        scratch, env = rt.native.setup_scratch(source, tracker)
        # D1's unit-title adapter supplies 'midright' to both native calls.
        # Bind just this private Scratch instance to the header's 'baseleft'.
        # The presenter must independently request that alignment below.
        native_align = env["align_with_font"]
        env.update(R=Rect, align_with_font=lambda pos, size, props, align:
                   native_align(pos, size, props, "baseleft"))
        for name, defaults in (("scale_tuple_int", None), ("adjust_font", (1.0, None)),
                               ("painted_text_rect", (1.0, None, "midleft")), ("split_text", None)):
            env[name] = rt.p.native(DRAW, name, env, defaults)
        methods.update({name: env[name] for name in ("scale_int", "scale_tuple_int", "adjust_font",
                                                     "painted_text_rect", "split_text")})
        return scratch, env

    private = NS(**(vars(rt) | {"native": NS(setup_scratch=setup)}))
    with paint.painter(private, paths) as draw:
        yield methods, draw


def _frame(size, common, scale):
    shadow, border = pixels(common.shadow, scale), pixels(common.border, scale)
    width = size[0] - 2 * shadow
    x, y = pixels(22, scale), pixels(43, scale)
    require(width == pixels(common.width, scale), "Native window and titlebar widths differ")
    return dict(content_width=width, shadow=shadow, border=border, titlebar=pixels(common.titlebar, scale),
                x=x, y=y, wrap_threshold=width-2*border-2*x, inner_budget=width-border-x)


class _HeaderDone(Exception):
    """Stop at the actual subtitle call, before any map or objective body data."""


def _overlap(a, b):
    """Count common nontransparent BGRA pixels in panel space, including faint shadows."""
    (first, x1, y1), (second, x2, y2) = a, b
    xs = range(max(x1, x2), min(x1+first.get_width(), x2+second.get_width()))
    ys = range(max(y1, y2), min(y1+first.get_height(), y2+second.get_height()))
    pixels_a, pixels_b = first.get_data(), second.get_data()
    stride_a, stride_b = first.get_stride(), second.get_stride()
    return sum(1 for y in ys for x in xs if pixels_a[(y-y1)*stride_a+4*(x-x1)+3]
               and pixels_b[(y-y2)*stride_b+4*(x-x2)+3])


def _presenter(rt, methods, draw, panel, sheet, common, words, scale, size, frame):
    game = NS(locale=NS(scenario_name=None), get_campaign=lambda: None,
              view_faction=None, nonview_faction=None)
    keys = {v: k for k, v in words.items() if k.startswith("id_scenario_name_")}
    check_overlap = False
    app = NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=2)),
             scratch=NS(surface=lambda key: key), locale=NS(get=lambda key: locale_get(words, key)))
    widths, splits, runs, captures = [], [], [], []

    def measure(ctx, style, text, pos, factor, *, align):
        require(style is sheet.title_font and align == "baseleft" and factor == scale/100,
                "Header measurement bypassed its title style")
        rect = methods["painted_text_rect"](ctx, style, text, pos, factor, align=align)
        widths.append(rect.w)
        return rect

    def split(text, font, width):
        require(width == frame["wrap_threshold"] and font["font_size"] == pixels(18, scale),
                "Unexpected native small-title width or size")
        lines = methods["split_text"](text, font, width)
        splits.append(lines)
        return lines

    def record(ctx, style, text, pos, factor=1.0, color=None, *, align):
        require(align == "baseleft" and ctx.user_to_device(0, 0) == (frame["shadow"],)*2,
                "Header alignment or content origin changed")
        args = text, round(factor * 100), pos, color
        rec, canvas = draw(style, *args)
        surface, left, top = canvas
        if check_overlap:
            plain, plain_canvas = draw(paint.without_shadow(style), *args)
            require(plain["rect"] == rec["rect"], "Removing shadow moved the run")
            captures.append((canvas, plain_canvas))
        rect = rec["rect"]
        family = style["font_family"]
        filename = STOCK if family == "LiberationSerif" else a4_mount.filename(family)
        expected = sheet.subtitle_font if style is sheet.subtitle_font else sheet.title_font
        require(style == dict(expected, font_size=style["font_size"])
                and rec["font"] == filename and not rec["missing"] and not rec["prefixed_space"]
                and rec["raw_size"] == rec["painted_rect"][2:] == [rect["w"], rect["h"]]
                and (rect["x"], rec["baseline"]) == tuple(pos), f"Unexpected Scratch header for {text!r}")
        # The guard captures even stock ink beyond the physical panel edge.
        ctx.set_source_surface(surface, left, top)
        ctx.paint()
        runs.append(dict(text=text, px=rec["px"], x=rect["x"], y=rec["baseline"],
                         width=rect["w"], ink=rec["ink"]))
        if style is sheet.subtitle_font:
            raise _HeaderDone

    env = dict(methods, app=app, SHEET=common, UNIT_SHEET=NS(bevel=1), SCORE=sheet, OBJECTIVE=sheet,
               cairo=rt.cairo, get_ui_scaling_conf=lambda: NS(enabled={"sheet"}),
               SheetItemInfo=lambda rect: rect, R=lambda *args: args, paint_text=record,
               painted_text_rect=measure, split_text=split)
    render = rt.p.native(PRESENTERS[panel], f"_render_{panel}_sheet", env)

    def trace(name=None, view=None, capture=False):
        nonlocal check_overlap
        widths.clear()
        splits.clear()
        runs.clear()
        captures.clear()
        game.locale.scenario_name = keys.get(name, name)
        check_overlap = capture
        if panel == "legend":
            title = words["id_sheet_map_legend"]
            key = "edit_supply" if view == "deploy_supply" else view
            subtitle = words[f"id_{key}_view"].upper()
            args = size, view, game
        else:
            title = name or words["id_sheet_no_name"]
            subtitle = words["id_sheet_objectives" if panel == "objective" else "id_sheet_score_sheet"]
            args = size, game
        try:
            render(*args)
        except _HeaderDone:
            pass
        require(len(widths) == 1 and len(runs) == 2 and [r["text"] for r in runs] == [title, subtitle],
                f"Unexpected split or omitted text on {panel}: {title!r}")
        small = widths[0] >= frame["wrap_threshold"]
        require(splits == ([[title]] if small else []), f"Unexpected native line breaks: {title!r}")
        head, sub = runs
        require((head["px"], head["x"], head["y"]) ==
                (pixels(18 if small else 25, scale), frame["x"], frame["y"])
                and (sub["px"], sub["x"], sub["y"]) == tuple(pixels(k, scale) for k in (12, 22, 58)),
                f"Unexpected header size or baseline: {title!r}")
        result = dict(large_width=widths[0], small=small, title=head, subtitle=sub)
        if capture:
            result["overlap"] = dict(with_shadow=_overlap(captures[0][0], captures[1][0]),
                                     without_shadow=_overlap(captures[0][1], captures[1][1]))
        return result

    return trace


def _bounds(run, frame):
    head = run["title"]
    left, top, right, bottom = head["ink"]["bounds"]
    require(frame["border"] <= head["x"] <= left < right <= head["x"] + head["width"]
            and frame["border"] <= top < bottom < frame["titlebar"], "Header ink outside its surface")
    return dict(width=head["width"], at_wrap_limit=head["width"] >= frame["wrap_threshold"],
                frame_gap=frame["inner_budget"]-head["width"],
                ink_gap=frame["content_width"]-frame["border"]-right)


def _compare(old, new, frame, selected):
    name = old["title"]["text"]
    before, after = _bounds(old, frame), _bounds(new, frame)
    require(min(after["frame_gap"], after["ink_gap"]) > 0, f"Header touches or crosses frame: {name!r}")
    require(old["subtitle"] == new["subtitle"], "Subtitle changed on a shared face")
    if selected:
        require(before["frame_gap"] < 0 and old["small"] and new["small"]
                and old["title"]["text"] == new["title"]["text"] and after["width"] < before["width"],
                f"Expected an overflowing single-line small title: {name!r}")
    else:
        require(old == new, f"Unselected header pixels or size changed: {name!r}")
    return before, after


def _summary(rows):
    return dict(at_or_over_wrap_threshold=sum(r["at_wrap_limit"] for r in rows),
                outside_frame=sum(r["frame_gap"] < 0 for r in rows),
                min_frame_gap=min(r["frame_gap"] for r in rows), min_ink_gap=min(r["ink_gap"] for r in rows))


def _scenarios(traces, names, selected, frame):
    stock, active, changed = [], [], {}
    overlap = {}
    digest = sha256()
    small = 0
    for name in names:
        old, new = (trace(name, capture=name in selected) for trace in traces)
        before, after = _compare(old, new, frame, name in selected)
        stock.append(before)
        active.append(after)
        small += new["small"]
        if name in selected:
            changed[name] = dict(before=before, after=after, large_widths=[old["large_width"], new["large_width"]])
            overlap[name] = dict(stock=old["overlap"], mounted=new["overlap"])
            require(not new["overlap"]["without_shadow"]
                    and new["overlap"]["with_shadow"] <= old["overlap"]["with_shadow"],
                    f"New title/subtitle contact: {name!r}")
        digest.update(name.encode() + b"\0" + bytes.fromhex(new["title"]["ink"]["sha256"]))
    _compare(*(trace() for trace in traces), frame, False)
    summary = dict(titles=len(names), small_single_line=small, unchanged=len(names)-len(selected),
                   changed=changed, no_name_unchanged=True, stock=_summary(stock), mounted=_summary(active),
                   painted_sha256=digest.hexdigest())
    return summary, overlap


def _neighbors(raster, scale, selected):
    near = {s for t in selected for s in ("甲"+t, t+"乙", " "+t, t+" ")}
    for size in (15, 18, 25):
        px = pixels(size, scale)
        for text in sorted(near):
            require(raster.bitmap("stock", px, text) == raster.bitmap("mounted", px, text),
                    f"Partial header trigger at {px}px: {text!r}")
    return 3 * len(near)


def verify(rt, paths, titles, selected):
    """Compare stock and mounted native header runs, deduplicated by visible name."""
    names = sorted({row["name"] for row in titles})
    require(selected and set(selected) < set(names) and all(names), "Incomplete scenario header controls")
    sheets, common, words = _inputs(rt, paths)
    views = sorted(a2_legend._views(rt.p.GAME))
    make_layout, styles = layout.layout_functions(), a3_geometry._layout(rt.p)
    filename = a4_mount.filename(a4_mount.D2["score.title_font"])
    files = dict(stock=rt.p.FONT_DIR / STOCK, mounted=Path(paths.font_dir_abs(filename)))
    report = dict(live_game_tested=False, stock=STOCK, mounted=filename, legend_views=views, scales={})
    with _baseleft(rt, paths) as (methods, draw), Raster(rt, files) as raster:
        for scale in SCALES:
            size, _, _ = layout.layout_case(make_layout, styles, scale)
            frame = _frame(size, common, scale)
            stats = dict(frame=frame, unchanged_near_matches=_neighbors(raster, scale, selected),
                         subtitle_overlap={})
            for panel in (*PANELS, "legend"):
                pair = sheets["score" if panel == "legend" else panel]
                traces = [_presenter(rt, methods, draw, panel, sheet, common, words, scale, size, frame)
                          for sheet in pair]
                if panel == "legend":
                    for view in views:
                        _compare(*(trace(view=view) for trace in traces), frame, False)
                    stats["legend"] = dict(unchanged_views=len(views), title=words["id_sheet_map_legend"])
                else:
                    stats[panel], stats["subtitle_overlap"][panel] = _scenarios(traces, names, selected, frame)
            require(stats["objective"] == stats["score"], "Objective and score headers diverged")
            report["scales"][str(scale)] = stats
    return report
