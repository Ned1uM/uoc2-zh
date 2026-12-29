"""Source-based parameter samples for E1. No game process or save reads."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from e1_inputs import yaml
from e1_sheets_data import _description, _entries, _load
from p2_panel_replay import cases_module

import p2_domain_combat
import p2_domain_editor
import p2_domain_misc


WORLD = "lib/uoc2/game_world/ctrl.pyc:"
MAIN = "lib/uoc2/main_screen/ctrl.pyc:"
CAM = "lib/uoc2/main_screen/campaign_ctrl.pyc:"
OBJECTIVES = "lib/uoc2/common/sheets/objective_sheet.pyc:"
SCORE = "lib/uoc2/common/sheets/score_sheet.pyc:"
GAME_CONFIG = "base/config/game.yml"
TANK_HQ = "base/data/entity_types/hq_types/sov_hq_dlc9_tank.yml"
POPOV_HQ = "base/data/entity_types/hq_types/sov_hq_dlc8.yml"


class Domains:
    def __init__(self, env):
        self.env = env
        self.root = Path(env.game) / "_packages"
        self.wanted = defaultdict(list)
        for row in env.rows.values():
            if row["params"]:
                self.wanted[row["key"]].append(row)
        self.rows = []
        self._objects = {}

    def read(self, filename):
        if filename not in self._objects:
            self._objects[filename] = yaml.load((self.root / filename).read_bytes(), Loader=yaml.CSafeLoader)
        return self._objects[filename]

    def add(self, key, args, state, source, evidence="model", *, inner_keys=None, inner_args=None, joined_keys=None, note=None):
        if key not in self.wanted:
            return
        if evidence not in {"resource", "model", "unresolved"} or (args is None) != (evidence == "unresolved"):
            raise ValueError(f"Evidence and parameters disagree: {key}")
        data = dict(key=key, args=None if args is None else list(args), state=state, source=source, evidence=evidence)
        if inner_keys:
            if args is None or any(not key or not isinstance(args[int(index)], str) for index, key in inner_keys.items()):
                raise ValueError(f"Nested lookup does not match original arguments: {data}")
            data["inner_keys"] = {str(i): name for i, name in inner_keys.items()}
        if inner_args:
            data["inner_args"] = {str(i): values for i, values in inner_args.items()}
        if joined_keys:
            data["joined_keys"] = {str(i): names for i, names in joined_keys.items()}
        if note:
            data["note"] = note
        self.rows.append(data)

    def local(self, key):
        text = self.env.lookup(key)
        if not isinstance(text, str) or text.startswith("ERR:"):
            raise ValueError(f"Expected a known nested key: {key}")
        return text

    def wrapped(self, key, inner, state, source, evidence="resource", *, prefix=(), suffix=(), note=None):
        self.add(key, [*prefix, self.local(inner), *suffix], state, source, evidence,
                 inner_keys={len(prefix): inner}, note=note)

    def bounds(self, key, values, state, source):
        for value in values:
            self.add(key, [value], state.format(value), source)


def scenario_params(d):
    game = d.read(GAME_CONFIG)
    documents = []
    dates = defaultdict(list)
    turns = defaultdict(list)
    adjustable = defaultdict(list)
    corpus = sorted(d.root.glob("*/data/*/*.usc/scenarios/**/main.yml"))
    for file in corpus:
        relative = file.relative_to(d.root).as_posix()
        data = d.read(relative)
        if type(data.get("start")) is date:
            dates[data["start"].month].append((data["start"], relative))
        if type(data.get("base_num_turns")) is int:
            count = data["base_num_turns"]
            turns[count].append(relative)
            if "/variants/" not in relative and "/tutorial_" not in relative and "no_length_modification" not in data.get("flags", ()):
                adjustable[count].append(relative)
        if "theater_assets" in data:
            documents.append((data, relative))
    for month in sorted(dates):
        start, source = min(dates[month])
        d.add("id_date", [start], "关卡起始日 · " + start.isoformat(),
              f"{source}#start; {WORLD}3342", "resource", note="原实参是日期对象，月份不预先查词。")
    for count in sorted({min(turns), max(turns), 8} & turns.keys()):
        source = turns[count][0]
        d.add("idp_n_turns", [count], f"标称 {count} 回合", f"{source}#base_num_turns; {WORLD}2991", "resource",
              note="原简报只传整数；已存在的字符串复数分支并非数值 1/2/3/4。")
    for count in sorted({min(adjustable), max(adjustable), 8} & adjustable.keys()):
        source = adjustable[count][0]
        for difficulty, extra in sorted(game["extra_turns_on_scenario_length"].items()):
            d.add("idp_n_turns", [count + extra], f"{difficulty} 的关卡预览 · 基准 {count}，附加 {extra}",
                  f"{source}#base_num_turns; {GAME_CONFIG}:22–24; {MAIN}782–786,805–809", "resource",
                  note="允许难度加时的关卡先进行整数加法，再传一个实参。")
    for slot, key in (("uses_turn", "idp_super_tooltip_theater_uses_turn"),
                      ("uses_total", "idp_super_tooltip_theater_uses_total")):
        amounts = {}
        for data, source in documents:
            for group in data["theater_assets"]:
                for asset in group:
                    value = asset.get(slot)
                    if type(value) is int and value > 0 and (asset.get("uses_turn") or 0) > 0:
                        amounts.setdefault(value, (asset["asset"], source))
        if amounts:
            for value in sorted({min(amounts), max(amounts)}):
                label, source = amounts[value]
                d.add(key, [value], f"{label} 初始可用 {value} 次", f"{source}#theater_assets; lib/uoc2/game_world/theater_ctrl.pyc:258–268",
                      "resource", note="原程序耗尽时转到禁用提示，有限总次数须大于零。")


def objective_params(d):
    config = d.read(GAME_CONFIG)
    d2 = cases_module()
    by_key = defaultdict(dict)
    numeric = {"loss_max_step": 360, "loss_max_spec": 363, "prisoners": 366, "destroy_max": 369}
    lines = dict(numeric, take_by=347, unit_kill_turn=357, unit_survive_turn=352, hold_until_turn=380,
                 take_hold_turns=390, take_by_hold=394, take_by_hold_1_turn=397, take_by_hold_turns=400)
    for document in sorted(d.root.glob("*/data/*/*.usc")):
        for scenario, variant, folder, tables in _entries(document):
            main_file = document/"scenarios"/scenario/"main.yml"
            main = _load(main_file)
            if variant:
                main.update(_load(folder/"main.yml", {}))
            adjustable = "no_length_modification" not in main.get("flags", [])
            groups = defaultdict(list)
            for source, record in tables["objectives.yml"]:
                groups[record["player_faction"]].append((source, record))
            for level in ("classic", "normal", "easy", "hard"):
                extra = config["extra_turns_on_objectives"].get(level, 0) if adjustable else 0
                length = main["base_num_turns"] + (config["extra_turns_on_scenario_length"].get(level, 0) if adjustable else 0)
                for group in groups.values():
                    for source, record, model, _, shown in d2.visible_models(group, extra, length):
                        context = f"{source.relative_to(d.root).as_posix()}#{record['id']}; {(folder/'main.yml').relative_to(d.root).as_posix()}; {GAME_CONFIG}:22–27"
                        state = f"{level} 难度 · 关长 {length} · 目标附加回合 {extra}"
                        if model.type in ("take", "take_hold") and shown > 1:
                            view = OBJECTIVES + "186–190" if record["primary"] else SCORE + "138–142"
                            category = "turn_primary" if record["primary"] else "turn_extra"
                            by_key[category].setdefault((shown,), (context+"; "+view, state))
                        if record["primary"]:
                            continue
                        suffix = _description(record["model"], getattr(model, "turns", 0))
                        if suffix not in lines:
                            continue
                        if suffix in numeric:
                            args = (model.num,)
                        elif suffix in {"hold_until_turn", "take_hold_turns"}:
                            args = (model.hold,)
                        elif suffix == "take_by_hold_turns":
                            args = (model.turns, model.hold)
                        else:
                            args = (model.turns,)
                        evidence = context+f"; {OBJECTIVES}{lines[suffix]}"
                        by_key[suffix].setdefault(args, (evidence, state))
                        if scenario == "battle_for_bavaria" and record["id"] == 8 and not variant and level != "hard":
                            d.add("id_sheet_"+suffix, args, state, evidence, "resource",
                                  note="此目标资源期限为 0，显示模型将实际期限设为相应难度的关长。")
    for suffix, entries in sorted(by_key.items()):
        key = "id_sheet_" + ("turn" if suffix in {"turn_primary", "turn_extra"} else suffix)
        for args in sorted({min(entries), max(entries)}):
            context, state = entries[args]
            if suffix in numeric:
                threshold, = args
                d.add(key, [threshold, 0], f"{state} · 开局进度为零", context, "resource")
                for count in sorted({max(1, threshold - 1), threshold, threshold + 1}):
                    d.add(key, [threshold, count], f"官方阈值 {threshold}，计数状态 {count}", context,
                          note="目标阈值来自资源；所示计数为阈值邻域的模型样本。")
            else:
                d.add(key, args, state, context, "resource",
                      note="按 D2 layout_model 先调整正数 turns/hold；领土目标非正期限按关长；使用实际可见前八项。")
    for key, args, line, state in (
        ("loss_max_spec", [3, 2], 363, "配属分队损失小于三，当前二"),
        ("take_by_hold_1_turn", [4], 397, "四回合前占领，hold=0"),
    ):
        if not by_key[key]:
            d.add("id_sheet_"+key, args, state, OBJECTIVES+str(line), note="原版分支存在，语料里没有该组合。")
    for suffix, line in (("hold_until_turn",380), ("take_hold_turns",390)):
        if not by_key[suffix]:
            d.add("id_sheet_"+suffix, None, "专用说明存在；官方关卡模型在展示前已将该非正期限归一成关长",
                  f"{OBJECTIVES}{line}; lib/uoc2/state/entities_view/objective.pyc:33–37", "unresolved")
    d.bounds("id_sheet_total", (0, 100, 180), "关卡结算分数 {}", SCORE+"237")
    d.bounds("id_sheet_campaign_total", (0, 1234, 7000), "战役累计分数 {}", SCORE+"226")


def constants_and_cards(d):
    game = d.read(GAME_CONFIG)
    for path, field, key, line in ((TANK_HQ, "fixed_range", "id_this_hq_range_fixed", 2045),
                                   (POPOV_HQ, "fixed_movement", "id_this_hq_movement_fixed", 2054)):
        d.add(key, [d.read(path)[field]], "司令部模板的固定范围或移动力", f"{path}#{field}; {CAM}{line}", "resource")
    constants = d.read("base/config/constants.yml")["display"]
    d.add("id_wrn_aspect_ratio", [constants["min_aspect_ratio"], constants["max_aspect_ratio"]], "窗口宽高比超限",
          "base/config/constants.yml:7–8; lib/uoc2/main_screen/opt_ctrl.pyc:340–345", "resource")
    difficulty = {
        "extra_prestige": ("extra_prestige_on_conference_start", 2386), "turns_objectives": ("extra_turns_on_objectives", 2388),
        "turns_scenario": ("extra_turns_on_scenario_length", 2390), "hq_range": ("extra_trucks_on_scenario_start", 2392),
    }
    for key, (config, line) in difficulty.items():
        for level, value in sorted(game[config].items()):
            d.add("id_super_tooltip_difficulty_bullet_"+key, [value], f"{level} 难度的规则差额",
                  f"{GAME_CONFIG}#{config}; {MAIN}{line}; {MAIN}2417", "resource")
    for level, value in sorted(game["one_more_turn_initial_cost"].items()):
        d.add("id_one_more_turn_confirmation", [value], level+" 难度的首次延长费用",
              f"{GAME_CONFIG}:12–16; {WORLD}1101", "resource")
        d.add("id_one_more_turn_confirmation", [2*value], level+" 难度在一次请求后的再申请费用",
              f"{GAME_CONFIG}:12–16; {WORLD}1101", note="后续状态模拟，按已用次数翻倍。")
    cards = []
    for file in sorted((d.root / "base/data/entity_types/cards").glob("*.yml")):
        path = file.relative_to(d.root).as_posix()
        card = d.read(path)
        if isinstance(card, dict) and type(card.get("cost")) is int and type(card.get("recoup")) is int:
            cards.append((card["cost"], card["recoup"], path, card))
    priced = sorted(item for item in cards if item[0] > 0)
    for cost, recoup, path, _ in (priced[0], priced[-1]):
        d.add("id_super_tooltip_cost_text_store", [cost, recoup], "可购买卡牌的声望价格与回收价值",
              f"{path}#cost,recoup; lib/uoc2/common/deck_ctrl.pyc:781", "resource")
    recoup = sorted((r, p) for _, r, p, _ in cards if r > 0)
    for amount, path in (recoup[0], recoup[-1]):
        d.add("id_super_tooltip_cost_text", [amount], "已持有可回收卡牌",
              f"{path}#recoup; lib/uoc2/common/deck_ctrl.pyc:786", "resource")


def collect(env):
    """Return original argument lists and per-key evidence, including unresolved keys."""
    d = Domains(env)
    scenario_params(d)
    objective_params(d)
    constants_and_cards(d)
    p2_domain_combat.collect(d)
    p2_domain_editor.collect(d)
    p2_domain_misc.collect(d)
    seen = {r["key"] for r in d.rows}
    for key in sorted(d.wanted.keys() - seen):
        row = d.wanted[key][0]
        file = row.get("origin") or "E1 branches.csv"
        line = row.get("origin_line") or row.get("line") or "?"
        d.add(key, None, "未确定实际实参来源或边界", f"{file}:{line}", "unresolved")
    counts = defaultdict(set)
    for r in d.rows:
        counts[r["evidence"]].add(r["key"])
    return d.rows, dict(keys=len(d.wanted), branches=sum(map(len, d.wanted.values())), cases=len(d.rows),
                        cases_by_evidence=dict(Counter(r["evidence"] for r in d.rows)),
                        keys_by_evidence={kind: len(group) for kind, group in sorted(counts.items())},
                        unresolved=sorted(counts["unresolved"]),
                        sampled_keys=len(counts["resource"] | counts["model"]))
