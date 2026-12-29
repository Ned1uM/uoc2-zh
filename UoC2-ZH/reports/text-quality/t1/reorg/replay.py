"""复算 T1 整编消息和缺补单位卡条目。只读文件，结果写到标准输出。"""

from collections import Counter
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
T1 = HERE.parent
E1 = T1.parents[1] / "layout-e1"
sys.dont_write_bytecode = True
sys.path[:0] = [str(T1 / "tooltips"), str(T1 / "interface"), str(E1 / "phase2")]
from p2_shared import engine_get, yaml
from replay_supply import GAME, HQ, PINS, functions, require
from supply_probe import run as supply_probe


HQ_VIEW = "state/entities_view/hq.pyc"
STRAGGLERS = "state/game/actions/data_changes/stragglers_changes.pyc"
REORG_PINS = {
    HQ: PINS[HQ],
    HQ_VIEW: "d7a0d4c1f0ea2baf6b13f7fa49ae374fed95445e497a190885455b6401cc0761",
    STRAGGLERS: "94eec2057e9893a9fc8d2508e61aa8536b6d2a27a3ef8fcc840978692906f49d",
}
FREE_FLAG = ("force_pool", 3, "stragglers_free_reorg")
SUPPLY_KEY = "idp_sheet_out_of_supply_n_turns"


def stock_branch_flags(game):
    files = sorted((game / "_packages").glob("*/data/entity_types/hq_types/*.yml"))
    flags = Counter()
    for file in files:
        data = yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader)
        flags.update(tuple(entry) for entry in (data.get("branch_flags") or ()))
    require(len(files) == 213 and flags == {FREE_FLAG: 43}, "原版 HQ 模板或分支旗标已变化")
    return dict(templates=len(files), flag=list(FREE_FLAG), occurrences=flags[FREE_FLAG])


def automatic_reorg(bind):
    level = bind(HQ_VIEW, "HQMethodsMixin.branch_level")
    has_flag = bind(HQ, "HQState.has_branch_flag")
    step_cost = bind(HQ, "HQState.reorg_stragglers_step_cost")
    view_flag = bind(HQ_VIEW, "HQ.has_branch_flag")
    cap = bind(STRAGGLERS, "StragglersChanges.hq_max_steps_to_reorg")
    reorg = bind(HQ, "HQState.reorg_stragglers")
    summary = bind(STRAGGLERS, "_stragglers_collected_by_hqs")
    result = {}
    for label, active, flags in (("active_level_three", 3, [FREE_FLAG]),
                                 ("suppressed_to_level_two", 2, [FREE_FLAG]),
                                 ("no_flag", 3, []),
                                 ("mock_unstocked_flag", 3, [("force_pool", 3, "mock")])):
        added = []
        hq = NS(cp=3, branch_levels={"force_pool": NS(level=active, suppressed=3-active)},
                _template=NS(branch_flags=flags), action_branch_and_data=lambda _: ("force_pool", NS(level=1, cost=1)),
                force_pool=NS(add_steps=lambda *args, **kw: added.append(kw)))
        hq.branch_level = lambda branch: level(hq, branch)
        hq.has_branch_flag = lambda flag: has_flag(hq, flag)
        hq.reorg_stragglers_step_cost = lambda: step_cost(hq)
        game = NS(get_hq=lambda _: hq)
        capacity, cost = cap(NS(game=game, _hq_spend_cps={}), 1)
        reorg(hq, dict(nationality="test", equipment=0, equipment_q=0), 2, 1)
        value = summary(game, {1: 2})
        matches = view_flag(hq, "force_pool", active, None)
        reaches_free_key = bool(value and matches)
        require(added == [dict(steps=2, delay=1)], "整编预备兵力入池变化")
        result[label] = dict(max_steps=capacity, cost_per_step=cost, cp_before_after=[3, hq.cp],
                             message_input=value, view_branch_match=matches, reaches_free_key=reaches_free_key)
    require([r["reaches_free_key"] for r in result.values()] == [False, False, False, True], "免费整编通知条件变化")
    require([r["cp_before_after"] for r in result.values()] == [[3, 3], [3, 1], [3, 1], [3, 1]], "实际指挥点扣费变化")
    require([r["message_input"] for r in result.values()] == [None, {1: 2}, {1: 2}, {1: 2}], "费用汇总过滤条件变化")
    return result


def direct_pickup(bind):
    apply = bind(STRAGGLERS, "StragglersChangesReorg.apply_reorg_stragglers", unit_equipment_none=0)
    result = {}
    for original_hq in (1, 2):
        added = []
        hq = NS(cp=3, force_pool=NS(add=lambda name, **kw: added.append(dict(nationality=name, **kw))))
        removed = []
        game = NS(_remove_stragglers=lambda marker: removed.append(marker.st), get_hq=lambda _: hq,
                  set_supply_router=lambda: None)
        marker = NS(hq_id=original_hq, nationality="test", equipment=0, equipment_q=0, st=2)
        apply(NS(_reorged_stragglers=[marker]), game, 1)
        result[original_hq] = dict(fp_added=added, removed_steps=removed, cp_before_after=[3, hq.cp])
    require([row["cp_before_after"] for row in result.values()] == [[3, 3], [3, 3]], "直接收拢路径的费用变化")
    require([row["fp_added"][0]["delay"] for row in result.values()] == [2, 3], "直接收拢路径的到账延迟变化")
    return result


def supply_forms():
    manager = engine_get()
    forms = {"default": "default {}", "1": "exact 1 {}", "2": "exact 2 {}", "3": "exact 3 {}", "4": "exact 4 {}"}
    get = manager({SUPPLY_KEY: forms}, "chi")
    denials = supply_probe(GAME)
    actual = [get(SUPPLY_KEY, shown) for _, _, shown, _ in denials]
    string_probes = [get(SUPPLY_KEY, str(n)) for n in range(1, 5)]
    require(actual == ["default 1", "default 2", "default 3", "default 3"], "单位卡真实数值的简中分支变化")
    require(string_probes == [f"exact {n} {n}" for n in range(1, 5)], "简中字符串分支的探针结果变化")
    return dict(columns=["missed_turns", "supply", "display_arg", "steps"], rows=denials,
                native_lookup_with_integer_args=actual, negative_control_with_string_args=string_probes)


def main():
    bind = functions(GAME, REORG_PINS)
    result = dict(build="25892462", live_game_tested=False, stock_hq_templates=stock_branch_flags(GAME),
                  automatic_reorg=automatic_reorg(bind), direct_pickup=direct_pickup(bind), supply_forms=supply_forms())
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
