"""只提取已锁定的目标、计分绘制函数。画布记录命令，不创建窗口，不读存档。"""
from hashlib import sha256
import importlib.util
import json
from math import ceil
from struct import unpack
from types import FunctionType, SimpleNamespace as NS

from p2_shared import STUDY, RESEARCH_PINS, require, pinned, probe, yaml


DEPS = ("d2/d2_cases.py", "d2/a4/a4.json")
PRIMARY = "sheet:objective#objective_font"
BONUS = "sheet:objective#bonus_name_font"
DESCRIPTION = "sheet:objective#bonus_description_font"
DEADLINE = "sheet:objective#deadline"
SCORE = "sheet:score#objective_font"
VALUE = "sheet:score#objective_font_turns"
RESULT = "sheet:score#result"
TOTAL = "sheet:score#total_font"
CAMPAIGN = "sheet:score#campaign_total"
OBJECTIVE = "lib/uoc2/common/sheets/objective_sheet.pyc"
SCORING = "lib/uoc2/common/sheets/score_sheet.pyc"
DRAW = "lib/tools/draw.pyc"


def cases_module():
    path = STUDY / DEPS[0]
    raw = pinned(path, RESEARCH_PINS[DEPS[0]])
    spec = importlib.util.spec_from_file_location("_e1_p2_cases", path)
    module = importlib.util.module_from_spec(spec)
    # D2 的脚本首部会把研究树 vendor 插入 sys.path。只用本轮已锁定的主树 yaml。
    import sys
    previous = sys.path[:]
    try:
        exec(compile(raw, str(path), "exec"), module.__dict__)
    finally:
        sys.path[:] = previous
    return module


def inputs(env):
    d2 = cases_module()
    geom = json.loads(pinned(STUDY / DEPS[1], RESEARCH_PINS[DEPS[1]]))["geometry"]
    root = env.game / "_packages"
    common = root / "base/config/ui/sheets"
    styles = {k: yaml.load((common/(k+".yml")).read_bytes(), Loader=yaml.CSafeLoader)
              for k in ("common", "objective", "score")}
    raw = pinned(root / "base/config/game.yml", d2.GAME_CONFIG_SHA256)
    constants = NS(**yaml.load(raw, Loader=yaml.CSafeLoader))
    codes = {}
    for source in (OBJECTIVE, SCORING, DRAW):
        raw = pinned(env.game / source, geom["source_sha256"][source])
        codes[source] = {c.co_qualname: c for c in probe.codes(probe.read_code(raw))}
    icons = {}
    for path in sorted(root.glob("*/assets/surfaces/sheet/obj_*.png")):
        if "standalone" not in path.name:
            require(path.name not in icons, "奖励图资源重名")
            raw = path.read_bytes()
            require(raw[:8] == b"\x89PNG\r\n\x1a\n", "奖励图格式改变")
            icons[path.name] = unpack(">II", raw[16:24])
    digest = sha256(json.dumps(icons, sort_keys=True).encode()).hexdigest()
    require(digest == geom["stock_icon_sizes_sha256"], "D2 奖励图尺寸指纹改变")
    return NS(d2=d2, geometry=geom, styles=styles, constants=constants, codes=codes,
              icons={k[:-4]: w for k, (w, h) in icons.items()})


class _Canvas:
    """不参与测量的 Cairo 操作只接收参数，字串、行宽、起点由程序写入。"""
    def blank(*args, **kwargs):
        pass

    save = restore = translate = fill = set_source_rgba = blank


class _Row:
    def __init__(self, ctx, size, scale, justify="left", **kwargs):
        self.width, self.justify = size[0], justify
        self.images, self.texts, self.gaps = [], [], []
        ctx.rows.append(self)

    def add_surface(self, image, *args, advance=True):
        require(not advance, "奖励图开始占用横向步进")
        self.images.append(image)

    add_mask = add_surface

    def add_spacing(self, width):
        self.gaps.append(width)

    def add_text(self, font, text, **kwargs):
        self.texts.append(text)

    def render(self):
        pass


class Presenter:
    """每一档重放一次每种不同的绘制输入。计分名称不拆串测量。"""
    def __init__(self, env, data, scale, enhanced):
        geom = data.geometry["scales"][str(scale)]
        self.size = geom["window"]
        self.scale = scale
        self.lookup = env.lookup
        self.canvas = ctx = _Canvas()
        common, objective, score = [NS(**data.styles[k]) for k in ("common", "objective", "score")]
        common.separator_colors = NS(**common.separator_colors)
        for panel, name in ((objective, PRIMARY), (score, SCORE)):
            panel.side_padding = env.style(name, 100, enhanced)["side_padding"]
        self.row_width = geom["score"]["budget" if enhanced else "old_budget"]
        self.rail = self.row_width - geom["budget" if enhanced else "old_budget"]
        self.number_x = geom["reward_number_x"] - geom["pad"]
        self.rect = objective.bonus_rect_campaign_w * scale // 100
        require(self.rail == objective.text_align_campaign * scale // 100 and
                self.row_width == env.style(SCORE, scale, enhanced)["width"] and
                all(self.row_width-self.rail == env.style(k, scale, enhanced)["width"]
                    for k in (PRIMARY, BONUS, DESCRIPTION)), "D2 和 E1 面板行宽不一致")

        def get(key, *args):
            if key == "NAME":
                return key  # 实际名称不影响控制流，运行时前后缀仍由原生函数生成。
            if key.startswith("id_sheet_"):
                ctx.calls.append((key, args))
            return self.lookup(key, *args)

        def paint(ctx, font, label, pos, *args, **kwargs):
            ctx.paints.append((label, pos))

        builtins = dict(dict=dict, list=list, len=len, int=int, max=max, reversed=reversed,
                        tuple=tuple, zip=zip)
        scope = dict(__builtins__=builtins, ceil=ceil, SimpleNamespace=NS, Row=_Row,
                     cairo=NS(ImageSurface=ctx.blank, Context=lambda _: ctx, FORMAT_ARGB32=0),
                     app=NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=2)),
                            scratch=NS(surface=lambda key: key.removeprefix("sheet/")),
                            locale=NS(get=get)), SHEET=common, UNIT_SHEET=NS(bevel=1),
                     OBJECTIVE=objective, SCORE=score,
                     get_ui_scaling_conf=lambda: NS(enabled={"sheet"}),
                     # 页眉折行不在本次回放内，固定走短标题，避免引入任何标题测量。
                     painted_text_rect=lambda *a, **kw: NS(right=1), paint_text=paint,
                     R=lambda *a: a, SheetItemInfo=ctx.blank,
                     rounded_rect=ctx.blank, separator_h=ctx.blank)
        for file, functions in ((DRAW, ("scale_int", "scale_tuple_int")),
                                (OBJECTIVE, ("bonus_objective_text", "bonus_objective_sub_text",
                                             "_render_objective_sheet")),
                                (SCORING, ("objective_text", "_render_score_sheet"))):
            for name in functions:
                scope[name] = FunctionType(data.codes[file][name], scope)
        self.objective = scope["_render_objective_sheet"]
        self.score = scope["_render_score_sheet"]

    def render(self, function, obj, turn, *, campaign=False, points=0, multiplier=0, count=1):
        ctx = self.canvas
        ctx.rows, ctx.calls, ctx.paints = [], [], []
        game = NS(locale=NS(scenario_name="NAME"), turn=turn, view_faction=None,
                  get_primary_objectives=lambda _: [obj]*count if obj and obj.primary else [],
                  get_bonus_objectives=lambda _: [obj]*count if obj and not obj.primary else [],
                  get_campaign=lambda: NS(score=points) if campaign else None,
                  get_score=lambda _: points, get_scenario_score=lambda: points,
                  get_score_multiplier=lambda: multiplier)
        function(self.size, game)
        require(all(r.width == self.row_width for r in ctx.rows), "原生行宽改变")
        return ctx.rows

    def trace(self, obj, turn):
        ctx = self.canvas
        rows = self.render(self.objective, obj, turn)
        first = rows[0]
        require(first.images and first.gaps == ([self.number_x] if first.texts else []),
                "奖励区位置变化")
        if obj.primary:
            require(rows[1].gaps == [self.rail] and rows[1].texts == ["NAME"], "主要目标位置变化")
            if len(rows) == 3:
                require(rows[2].justify == "right", "期限对齐变化")
            due = rows[2].texts[0] if len(rows) == 3 else ""
            desc = None
        else:
            require([pos[0] for _, pos in ctx.paints[2:4]] == [self.rail, self.rail],
                    "额外目标上下两行起点变化")
            due = ""
            desc, = [item for item in ctx.calls
                     if item[0] not in ("id_sheet_objectives", "id_sheet_bonus_objectives")]
        label, value = self.render(self.score, obj, turn)[:2]
        require(label.justify == "left" and value.justify == "right" and not label.gaps
                and not value.gaps and len(value.texts) == 1 and "NAME" in label.texts[0],
                "计分行绘制规则变化")
        suffix = label.texts[1] if len(label.texts) == 2 else ""
        return NS(images=tuple(first.images), award=first.texts[0] if first.texts else "",
                  due=due, desc=desc, score_name=label.texts[0], suffix=suffix, value=value.texts[0])
