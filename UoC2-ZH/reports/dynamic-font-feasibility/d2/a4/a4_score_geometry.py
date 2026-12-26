"""Replay the native score presenter and Row layout without starting the game.

Use the same mounted faces on both passes to isolate the effect of side_padding.
The title is a short placeholder. Header fitting and ink are checked separately.
Coordinates use the content origin, with exclusive right edges.
"""
from copy import copy
from itertools import product
from math import ceil
from pathlib import Path
import sys
from types import SimpleNamespace as NS

A3 = Path(__file__).resolve().parents[1] / "a3"
if str(A3) not in sys.path:
    sys.path.insert(0, str(A3))
import a3_geometry
import a3_nord
import a4_legend_geometry as legend
from d1_paint import require
from d2_cases import CODE_HASHES, YAML_SHA256, locale_get, pinned
from d2_metrics import pixels

PRESENTER = "uoc2/common/sheets/score_sheet.pyc"
DRAW = "tools/draw.pyc"
OLD, NEW = 12, 8


def budget(scale, padding=NEW):
    """Total row width including the name, deadline and right-aligned value."""
    return pixels(250, scale) - 2 * (pixels(1, scale) + pixels(padding, scale))


def _objective(rt, paths):
    """Keep the A3 objective verifier and its strict geometry allowlist intact."""
    import a4_baseline

    styles = {}

    def load(source, name):
        files, raw = rt.iso.load_style(source, name)
        styles[name[:-4]] = raw
        if name == "score.yml":
            require(raw["side_padding"] == NEW, "Unexpected score padding")
            # Only the archived probe receives the old score margin. Its entire
            # result must still match A3, including hit boxes, icons and rewards.
            raw = raw | {"side_padding": OLD}
        return files, raw

    view = copy(rt)
    view.iso = NS(load_style=load)
    report = a3_geometry.verify(view, paths)
    require(report == a4_baseline.load()["geometry"], "A3 objective geometry changed")
    return report, styles


def _presenter(rt, scratch, words, styles, scale, size):
    p, events = rt.p, []
    common, score = NS(**styles["common"]), NS(**styles["score"])
    common.separator_colors = NS(**common.separator_colors)
    # The score schema supplies normal for this slot. Raw YAML omits it,
    # whereas an unqualified Scratch font would default to bold.
    score.objective_font_turns = {"font_weight": "normal", **score.objective_font_turns}
    app = NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=2)), scratch=scratch,
             locale=NS(get=lambda key, *args: locale_get(words, key, *args)))
    positions = []
    env = dict(app=app, ceil=ceil, SimpleNamespace=NS,
               paint_text=lambda ctx, font, text, pos, *a, **kw: positions.append(ctx.user_to_device(*pos)))
    env["scale_int"] = px = p.native(DRAW, "scale_int", env)
    shadow = px(common.shadow, scale / 100)
    render_row = p.native(DRAW, "Row.render", env)

    def record(ctx, role, width, text=(), pos=(0, 0)):
        x, y = ctx.user_to_device(*pos)
        events.append((role, x-shadow, y-shadow, width, text))

    class Row:
        __init__ = p.native(DRAW, "Row.__init__", env, (1.0, "left", "center", False))
        add_text = p.native(DRAW, "Row.add_text", env, (None, True, None))
        add_spacing = p.native(DRAW, "Row.add_spacing", env)

        def render(self):
            positions.clear()
            render_row(self)
            width = sum(op.w for op in self.ops)
            x = 0 if self.justify == "left" else self.size[0]-width
            y = self.size[1]/2 if self.align == "center" else self.size[1]
            record(self.ctx, self.justify, width,
                   tuple(op.text for op in self.ops if op.op == "paint_text"), (x, y))
            expected = []
            for op in self.ops:
                if op.op == "paint_text":
                    expected.append(self.ctx.user_to_device(x, y))
                x += op.w
            require(expected == positions, "Native Row placed a score run unexpectedly")

    render = p.native(PRESENTER, "_render_score_sheet", dict(
        app=app, cairo=rt.cairo, SHEET=common, SCORE=score, OBJECTIVE=NS(**styles["objective"]),
        UNIT_SHEET=NS(bevel=1), get_ui_scaling_conf=lambda: NS(enabled={"sheet"}),
        scale_int=px, scale_tuple_int=p.native(DRAW, "scale_tuple_int", env),
        painted_text_rect=lambda *a, **kw: NS(right=1),
        paint_text=lambda ctx, font, text, pos, *a, **kw: record(ctx, "header", 0, text, pos),
        separator_h=lambda ctx, width, *a: record(ctx, "separator", width),
        Row=Row, R=lambda *xywh: xywh, SheetItemInfo=lambda rect: rect, objective_text=lambda obj: obj.name))

    def item(i, bonus):
        # Include the longest complete line, failures, timed and expired rows.
        captured, failed = i % 4 == 0, i % 4 == 1
        return NS(name=a3_nord.TITLES["score"] if bonus and not i else "塔林",
                  captured=captured, failed=failed, take_by_turn=lambda: 5 if i % 4 == 2 else 1,
                  score_value_now=lambda: 20, earned_score=lambda: 20 if captured else 0 if failed else None,
                  total_available_score=lambda: 20)

    items = [[item(i, bonus) for i in range(8)] for bonus in (False, True)]

    def trace(primary, bonus, campaign, multiplier):
        events.clear()
        game = NS(locale=NS(scenario_name="塔林"), view_faction=None, turn=1,
                  get_campaign=lambda: NS(score=12345) if campaign else None,
                  get_primary_objectives=lambda _: items[0][:primary],
                  get_bonus_objectives=lambda _: items[1][:bonus],
                  get_score={"enemy_kia": 123, "prisoners": 0, "casualties": -20, "destruction": 9}.get,
                  get_scenario_score=lambda: 1234, get_score_multiplier=lambda: multiplier)
        render(size, game)
        return list(events), app.sheet_items

    return trace


def _compare(before, after, left, right, shift, centers):
    events, old_hits = before
    current, hits = after
    require(old_hits == hits == {"dummy": (10, 10, 1, 1)}, "Score hit rectangle changed")
    dx = dict(left=-shift, right=shift, separator=-shift, header=0)
    for (role, x, y, width, text), actual in zip(events, current, strict=True):
        dw = 2*shift if role == "separator" else 0
        require(actual == (role, x+dx[role], y, width+dw, text), f"Unexpected score {role} movement")
    for role, x, y, width, text in current:
        if role in ("left", "separator"):
            require(x == left, "Wrong score left edge")
        if role in ("right", "separator"):
            require(x+width == right, "Wrong score right edge")
        if role != "header":
            require(left <= x < x+width <= right, "Score run outside the frame")
    labels = [row for row in current if row[0] == "left"]
    values = [row for row in current if row[0] == "right"]
    require(len(labels) == len(centers)+4 and len(values) in (len(labels)+1, len(labels)+2),
            "Missing score result or total")
    require([row[2] for row in labels[:-4]] == centers, "Wrong score row centers")
    gaps = []
    for label, value in zip(labels, values[:len(labels)], strict=True):
        gap = value[1] - (label[1]+label[3])
        require(label[2] == value[2] and gap > 0, "Score label and value overlap")
        if label[4][0] == a3_nord.TITLES["score"]:
            require(value[4] == ("20/20",), "Missing full score")
            gaps.append(gap)
    return gaps


def _scale(rt, scratch, words, styles, scale, info):
    left, right = info["row_x"]
    old_x = info["score_x"]
    old_width, width = budget(scale, OLD), budget(scale)
    shift = old_x[0]-left
    require(old_x[1]-old_x[0] == old_width and right-left == width and right-old_x[1] == shift > 0,
            "Score and objective frame budgets disagree")
    centers = [pixels(86, scale) + pixels(10, scale)/2 + i*pixels(20, scale) for i in range(8)]
    old = styles | {"score": styles["score"] | {"side_padding": OLD}}
    replay = [_presenter(rt, scratch, words, config, scale, info["window"]) for config in (old, styles)]
    layouts, gaps = 0, set()
    for n in range(9):
        for primary, campaign, multiplier in product(range(n+1), (False, True), (0, 25)):
            before, after = (trace(primary, n-primary, campaign, multiplier) for trace in replay)
            gaps.update(_compare(before, after, left, right, shift, centers[:n]))
            layouts += 1
    require(len(gaps) == 1, "Inconsistent Nordland full score gap")
    return dict(layouts=layouts, old_x=old_x, old_budget=old_width, budget=width, value_dx=shift,
                centers_y=centers, clear_inside_frame=info["clear_inside_frame"],
                unchanged_dummy_rect=[10, 10, 1, 1], row_hit_rectangles=0, nordland_gap=gaps.pop())


def verify(rt, paths):
    """Check 45 objective count combinations in both game modes with and without a bonus."""
    report, styles = _objective(rt, paths)
    digest = CODE_HASHES["common/sheets/score_sheet"]
    pinned(rt.p.LIB / PRESENTER, digest)
    report["source_sha256"]["lib/" + PRESENTER] = digest
    path = Path(paths.join_abs("localization", "chi", "strings.yml", package=None))
    words = rt.p.yaml.load(pinned(path, YAML_SHA256), Loader=rt.p.yaml.CSafeLoader)
    resources = legend.resources(rt.p, paths)
    report["source_sha256"].update(legend.a2_legend.INPUTS)
    tracker = rt.iso.TrackingTTF(rt.ttf)
    try:
        scratch, _ = rt.native.setup_scratch(paths, tracker)
        for key, info in report["scales"].items():
            info["score"] = _scale(rt, scratch, words, styles, int(key), info)
            info["score_x"] = info["row_x"].copy()
            info["legend"] = legend.verify_scale(rt, scratch, words, styles, int(key), info, resources)
    finally:
        for handle in tracker.opens:
            rt.ttf.TTF_CloseFont(handle)
    return report
