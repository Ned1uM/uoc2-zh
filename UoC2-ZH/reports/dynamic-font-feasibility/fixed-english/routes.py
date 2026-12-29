"""固定英文目标名称的只读路线复算。

默认对照 routes.csv，只有 --record 会更新该表。可用 --game、--base-zip 指定输入。
复放 Build 25892462 的阵营筛选、排序和计分/目标面板，到各自的文字绘制调用为止。
以第 1 回合和合成完成/失败状态确认整串不变。计分值、奖励图和背景用内存桩，不测像素。
rank 是排序后占用的前八个共享名额中的序号。目标页按相反顺序写入额外目标行。
placements 保留来源行在各变体、难度下的实际入围名次，省略未入围的组合。
"""

import argparse
from collections import defaultdict
import csv
from functools import partial
from importlib.util import MAGIC_NUMBER
import io
import marshal
from math import ceil
from pathlib import Path
import re
import sys
from types import FunctionType, SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parent / "d2"))
import d2_cases as d2


REPORT = HERE / "routes.csv"
RAW_LABEL = "Rout Army Group North"
ENGLISH_MODELS = {"unit_kill", "unit_survive"}
DIFFICULTIES = (*d2.DIFFICULTIES, "hard")
FIELDS = ("scene", "path", "line", "faction", "number", "primary", "model", "key", "source",
          "face", "font_slot", "rank", "placements", "trigger")
FILTER = "uoc2/state/gamelike/gamelike.pyc"
SORT = "uoc2/state/proxy/gamelike_proxy.pyc"
DRAW = "tools/draw.pyc"
OBJECTIVE = "uoc2/common/sheets/objective_sheet.pyc"
SCORE = "uoc2/common/sheets/score_sheet.pyc"
CODE_SHA = {
    FILTER: "2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    SORT: "897703993d5b17f1e9d9551ffc317d357c290a6669c4ef822087050b24c8fe9c",
    DRAW: "1bd5d4587f4a778d77d8f359ffa2c38ba1db4a4b9c5d5b69e0a38a66e4f8ecfe",
    OBJECTIVE: d2.CODE_HASHES["common/sheets/objective_sheet"],
    SCORE: d2.CODE_HASHES["common/sheets/score_sheet"],
}
STYLE_SHA = {
    "common": "7394818b3052ac99c774a215a57fe9dbd58c0cf00d75ff8527518fd5ad9bb1ae",
    "objective": "185d4a85d166d6b0044492d02629f7f35bc361a48a0828d842ce5eb6ba18d6cb",
    "score": "203a8bdc31e1b9d1606fdd37e2eb35bff0d747fb620c1180190491062f9ac455",
}


def check(condition, message):
    if not condition:
        raise ValueError(message)


def bind_game_code(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    build = re.search(r'"buildid"\s+"(\d+)"', manifest)
    check(build and build[1] == d2.BUILD, f"只支持 Steam Build {d2.BUILD}")
    check(sys.version_info[:2] == (3, 14), "原版字节码须用 Python 3.14 离线复放")
    methods = {}
    for name, digest in CODE_SHA.items():
        data = d2.pinned(game / "lib" / name, digest)
        check(data[:4] == MAGIC_NUMBER, f"字节码版本不符 {name}")
        methods[name] = {code.co_qualname: code for code in d2.descendants(marshal.loads(data[16:]))}

    def bind(name, function, scope=None):
        return FunctionType(methods[name][function], {} if scope is None else scope)

    return bind


def fixed_faces(row):
    if row["name_brief"] == RAW_LABEL:
        check(not row["primary"] and row["model"]["type"] == "prisoners", "库尔兰目标模型变化")
        return "Score", "Bonus"
    if not row["primary"] and row["model"]["type"] in ENGLISH_MODELS:
        return ("Score",)
    return ()


def scenario_inputs(packages):
    """Reuse the stock table audit, and include variants that inherit an entire table."""
    for scene, variant, main, locale, effective in d2.scenario_inputs(packages):
        yield scene, variant, main, locale, effective
        if variant or not any(fixed_faces(row) for _, row in effective):
            continue
        directory = effective[0][0].parent
        for overlay in sorted((directory / "variants").glob("*")):
            if not overlay.is_dir() or (overlay / "objectives.yml").is_file():
                continue
            excluded = set(d2.yaml_file(overlay / "deleted_entities.yml", {}).get("objectives", ()))
            inherited = [(path, row) for path, row in effective if row["id"] not in excluded]
            settings = main | d2.yaml_file(overlay / "main.yml", {})
            words = d2.yaml_file(overlay / "locale.yml", locale)
            yield scene, overlay.name, settings, words, inherited


def name_lines(path):
    """Read the exact one-based name_brief line from the YAML syntax tree."""
    doc = d2.yaml.compose(path.read_bytes(), Loader=d2.yaml.CSafeLoader)
    lines = {}
    for entry in doc.value:
        fields = {key.value: value for key, value in entry.value}
        label = next(key for key, _ in entry.value if key.value == "name_brief")
        lines[int(fields["id"].value)] = label.start_mark.line + 1
    return lines


class Canvas:
    def __init__(self, runs):
        self.runs = runs

    def noop(self, *args, **kwargs):
        pass

    translate = save = restore = fill = set_source_rgba = noop

    def text(self, font, text):
        if "route_face" in font:
            self.runs.append((font["route_face"], text))


class Row:
    def __init__(self, ctx, *args, **kwargs):
        self.ctx = ctx

    def add_text(self, font, text, **kwargs):
        self.ctx.text(font, text)

    add_surface = add_mask = add_spacing = render = Canvas.noop


def make_renderers(packages, dictionary, bind, text_functions):
    def noop(*args, **kwargs):
        pass

    styles = {}
    for name, sha in STYLE_SHA.items():
        path = packages / "base/config/ui/sheets" / f"{name}.yml"
        styles[name] = NS(**d2.yaml.load(d2.pinned(path, sha), Loader=d2.yaml.CSafeLoader))
    styles["common"].separator_colors = NS(**styles["common"].separator_colors)
    styles["objective"].bonus_name_font["route_face"] = "Bonus"
    styles["score"].objective_font["route_face"] = "Score"

    captured = []
    scope = dict(text_functions,
                 app=NS(settings=NS(ui=NS(scale=150)), constants=NS(asset=NS(scale=2)),
                        scratch=NS(surface=lambda key: key),
                        locale=NS(get=lambda key, *args: d2.locale_get(dictionary, key, *args))),
                 cairo=NS(FORMAT_ARGB32=0, ImageSurface=noop, Context=lambda _: Canvas(captured)),
                 logger=NS(warning=noop), SHEET=styles["common"], SCORE=styles["score"],
                 UNIT_SHEET=NS(bevel=1), OBJECTIVE=styles["objective"], Row=Row,
                 get_ui_scaling_conf=lambda: NS(enabled={"sheet"}),
                 painted_text_rect=lambda *a, **kw: NS(right=1),
                 paint_text=lambda ctx, font, text, *args, **kwargs: ctx.text(font, text),
                 R=lambda *args: args, SheetItemInfo=noop, separator_h=noop, rounded_rect=noop,
                 SimpleNamespace=NS, ceil=ceil)
    for name in ("scale_int", "scale_tuple_int"):
        scope[name] = bind(DRAW, name, scope)
    renderers = (bind(SCORE, "_render_score_sheet", scope),
                 bind(OBJECTIVE, "_render_objective_sheet", scope))

    def render(game, objects):
        names = {
            "Score": [(o, text_functions["objective_text"](o)) for o in objects],
            "Bonus": [(o, text_functions["bonus_objective_text"](o))
                      for o in reversed(objects) if not o.primary],
        }
        for state in ("opening", "completed", "failed"):
            for obj in objects:
                obj.captured = state == "completed"
                obj.failed = state == "failed" and not obj.primary
                if obj.model.type == "prisoners":
                    obj.model._count = obj.model.num if obj.captured else 0
            captured.clear()
            for draw in renderers:
                draw((380, 740), game)
            score_runs = [value for face, value in captured if face == "Score"]
            bonus_runs = [value for face, value in captured if face == "Bonus"]
            expected_score = [value for _, value in names["Score"]]
            # The score summary follows the objectives and uses the same font.
            check(score_runs[:len(expected_score)] == expected_score
                  and bonus_runs == [value for _, value in names["Bonus"]],
                  f"{state} 的实际绘制名称或前八项截取变化\n绘制记录：{captured}\n预期目标：{names}")
        return names

    return render


def view_object(path, row, extra, length):
    # D2 对目标模型、期限和难度的转换与 E1 的已验模型相同。
    model, _, deadline = d2.layout_model(row["model"], extra, length)
    reward = row.get("reward") or {}
    view = NS(path=path, row=row, id=row["id"], player_faction=row["player_faction"],
              primary=row["primary"], name_brief=row["name_brief"], model=model,
              reward=NS(type=reward.get("type"), token="A"), captured=False, failed=False,
              turns=deadline, take_by_turn=lambda: deadline, prestige_value_now=lambda: 0,
              earned_prestige=lambda: 0, score_value_now=lambda: 0, earned_score=lambda: 0,
              total_available_score=lambda: 0)
    view.get_view_object = lambda **kwargs: view
    return view


def panel_game(bind, views, faction):
    world = NS(objectives={view.id: view for view in views})
    check(len(world.objectives) == len(views), "变体合并后目标编号重复")
    proxy = NS(_gamelike=world, view_faction=faction, turn=1, locale=NS(scenario_name="TITLE"),
               get_campaign=lambda: None, get_score=lambda _: 0, get_scenario_score=lambda: 0,
               get_score_multiplier=lambda: 0)
    for name in ("get_primary_objectives", "get_bonus_objectives"):
        setattr(world, name, partial(bind(FILTER, f"Gamelike.{name}"), world))
        setattr(proxy, name, partial(bind(SORT, f"GamelikeProxy.{name}"), proxy))
    return proxy


def collect(game: Path, base_zip: Path) -> list[dict]:
    """Return the pinned v1.5.3 source strings actually passed to the two faces."""
    game = Path(game).resolve()
    packages = game / "_packages"
    bind = bind_game_code(game)
    dictionary = d2.load_dictionary(base_zip)
    text = d2.presenters(game, dictionary)
    render = make_renderers(packages, dictionary, bind, text)
    constants = NS(**d2.yaml.load(d2.pinned(packages / "base/config/game.yml", d2.GAME_CONFIG_SHA256),
                                  Loader=d2.yaml.CSafeLoader))
    rows, placements, stock = {}, defaultdict(set), set()
    for _, variant, main, locale, effective in scenario_inputs(packages):
        fixed = [(path, row) for path, row in effective if fixed_faces(row)]
        if not fixed:
            continue
        stock.update((path, row["player_faction"], row["id"], face)
                     for path, row in fixed for face in fixed_faces(row))
        for level in DIFFICULTIES:
            adjustable = "no_length_modification" not in main.get("flags", [])
            extra = constants.extra_turns_on_objectives.get(level, 0) if adjustable else 0
            length_extra = constants.extra_turns_on_scenario_length.get(level, 0) if adjustable else 0
            length = main["base_num_turns"] + length_extra
            views = [view_object(path, row, extra, length) for path, row in effective]
            for faction in sorted({row["player_faction"] for _, row in fixed}):
                panel = panel_game(bind, views, faction)
                order = (panel.get_primary_objectives(None) + panel.get_bonus_objectives(None))[:8]
                ranks = {obj.id: position for position, obj in enumerate(order, 1)}
                for face, entries in render(panel, order).items():
                    for obj, source in entries:
                        if face not in fixed_faces(obj.row):
                            continue
                        marker = obj.path, faction, obj.id, face
                        rank = ranks[obj.id]
                        placements[marker].add((variant or "base", level, rank))
                        if marker in rows:
                            check(rows[marker]["source"] == source, f"目标输入变化 {marker}")
                            continue
                        zh = dictionary[locale["scenario_name"]]
                        path = obj.path.relative_to(packages).as_posix()
                        rows[marker] = dict(scene=zh, path=path, line=name_lines(obj.path)[obj.id],
                                            faction=faction, number=obj.id, primary=obj.primary,
                                            model=obj.model.type, key=obj.name_brief, source=source,
                                            face=face, rank=rank, placements="",
                                            font_slot="score.objective_font" if face == "Score"
                                            else "objective.bonus_name_font",
                                            trigger="追踪分数 · 当前阵营 · 前八项" if face == "Score"
                                            else "追踪目标 · 当前阵营 · 额外目标且入前八项")
    check(rows.keys() == stock, f"有目标来源从未进入实际面板 {sorted(stock - rows.keys())}")
    for marker, row in rows.items():
        cases = sorted(placements[marker], key=lambda p: (p[0] != "base", p[0], DIFFICULTIES.index(p[1])))
        row["placements"] = " ".join(f"{variant}/{level}={rank}" for variant, level, rank in cases)
        row["rank"] = cases[0][2]
    records = sorted(rows.values(), key=lambda row: (row["path"], row["line"], row["face"]))
    score_goals = [r for r in records if r["model"] in ENGLISH_MODELS]
    check(len(score_goals) == 26 and len({r["source"] for r in score_goals}) == 24,
          "消灭/保护目标未复现 26 个实例和 24 个不同整串")
    check({r["face"] for r in records if r["source"] == RAW_LABEL} == {"Score", "Bonus"}
          and len(records) == 28, "库尔兰未复现两个原版入口")
    return records


def serialize(records):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    return stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", type=Path, default=d2.DEFAULT_GAME)
    parser.add_argument("--base-zip", type=Path, default=d2.DEFAULT_ARCHIVE)
    parser.add_argument("--record", action="store_true", help="更新同目录的 routes.csv")
    args = parser.parse_args()
    records = collect(args.game, args.base_zip)
    result = serialize(records)
    if args.record:
        REPORT.write_text(result, encoding="utf8", newline="\n")
    else:
        check(REPORT.read_bytes() == result.encode("utf8"), "routes.csv 与本次复算不一致")
    print("Build 25892462：26 个消灭/保护目标、24 种计分整串、库尔兰 2 个面板入口。")


if __name__ == "__main__":
    main()
