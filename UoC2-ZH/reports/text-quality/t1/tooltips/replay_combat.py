"""离线复核战斗提示、战俘计数及目标阈值，默认只读。"""

import argparse
import json
from pathlib import Path
from types import SimpleNamespace as NS

from collect import read_yaml
from replay_supply import BUILD, GAME, HERE, PINS, UNIT, HQ, functions, require


COMBAT = "state/game/combat.pyc"
OBJECTIVES = "state/entities/objective_models.pyc"
CAMPAIGN = "state/campaign/campaign.pyc"
REWARDS = "state/entities/objective_rewards.pyc"
PROXY = "state/proxy/game_proxy.pyc"
THEATER_ATTACKS = "state/game/actions/theater_asset_attacks.pyc"
UNIT_VIEW = "state/entities_view/unit.pyc"
COMBAT_PINS = {
    UNIT: PINS[UNIT],
    HQ: PINS[HQ],
    COMBAT: "732610916d66bf468b484783284e3683e8d135a804a0be5f179db6f0050eea84",
    OBJECTIVES: "cae7be7a5c90d1b3744e5c81d16b2124652602854058206dc58d5842cc4220ff",
    CAMPAIGN: "0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    REWARDS: "52bc3f860008d5f4f40bd9384b642a564ecdac1137511eb4e4b56a5d5403aabb",
    PROXY: "ab385050ab961f0f690c3e329fc26599080e9355439bc2ecbd9a8253b479f6dd",
    THEATER_ATTACKS: "faaef5fef1b5fedd4b8300fb297071c94c55f1e6a110ecc2e57fbd14326cdb84",
    UNIT_VIEW: "6df9ef8d0d0e74399e03647bb3464b010ac72d6cf8501a352b78c7fd4d6d7434",
}
TERRAIN = NS(**{f"T_{name}": name for name in ("CLR", "MTN", "CTY", "FOR", "BOC", "TUN", "SWP")})


def losses(bind):
    count = bind(UNIT, "UnitState.num_steps_in_loss_queue")
    run = bind(COMBAT, "_unit_losses", _roll=lambda random, p, *, n: n)
    game = NS(faction_types=NS(get_type=lambda _: NS(straggler_percentage=1)))
    result = {}
    for label, order in {"step": [None], "specialist": [0], "mixed": [None, 0]}.items():
        unit = NS(tot_all=len(order), tot_act=len(order), faction="test")
        unit._loss_queue = [NS(spec_index=x) for x in order]
        unit.num_steps_in_loss_queue = lambda k: count(unit, k)
        result[label] = list(run(unit, len(order), 0, False, game))
    require(result == {"step": [1, 0, 1], "specialist": [1, 0, 0], "mixed": [2, 0, 1]}, "战斗失散官兵计数变化")
    return result


def bombardment_inputs(bind):
    class CapturedInput(Exception):
        pass

    def capture_run(_unit, attack_type, *, attack_neighbours):
        raise CapturedInput(attack_type, attack_neighbours)

    preview = bind(PROXY, "GameProxy.get_naval_bombardment_shift", air_attacks_odds=lambda _, attack_type: attack_type)
    checked_action = bind(THEATER_ATTACKS, "NavalBombardment._check_action", air_attacks_run=capture_run)
    unit = NS(uv=(1, 1), get_view_object=lambda: None)
    preview_type = preview(NS(_game=NS(get_naval_bombardment_unit=lambda _: unit)), unit.uv)
    try:
        checked_action(NS(dfe_id=1, _complete=False), NS(get_unit=lambda _: unit, get_coast_playable=lambda: {unit.uv}))
    except CapturedInput as captured:
        action_type, attack_neighbours = captured.args
    else:
        raise ValueError("舰炮行动未进入原生战区打击入口")
    require(preview_type == action_type == "saturation_strike" and attack_neighbours is False, "舰炮入口实参变化")
    return dict(preview_type=preview_type, action_type=action_type, attack_neighbours=attack_neighbours)


def strike_shifts(bind, consts, naval_inputs):
    run = bind(COMBAT, "_Air.get_odds", W_MUD="mud", W_SNOW="snow", exp_green=0)
    result = {}
    for kind in ("air_attack", "saturation_strike", "naval_bombardment", "flying_artillery"):
        attack_type = naval_inputs["action_type"] if kind == "naval_bombardment" else kind
        row = {}
        for ground, entr in (("CLR", 0), ("CLR", 1), ("MTN", 0), ("FOR", 0), ("CTY", 0), ("TUN", 0), ("SWP", 0)):
            game = NS(vector_map=TERRAIN, _constants=consts, weather=NS(item=lambda _: "dry"),
                      terrain=NS(item=lambda _: ground))
            row[f"{ground}/{entr}"] = run(NS(game=game, dfe=NS(uv=(1, 1), exp=1, entr=entr), attack_type=attack_type))
        require(row == {"CLR/0": 0, "CLR/1": 0 if attack_type == "saturation_strike" else -1,
                        "MTN/0": -1, "FOR/0": -1, "CTY/0": -1, "TUN/0": -1, "SWP/0": 0}, "战区打击地形偏移变化")
        result[kind] = row
    return result


def hq_action_requirements(bind):
    set_piece = bind(UNIT, "UnitState.conditions_set_piece_attack")
    suppress = bind(UNIT_VIEW, "UnitMethodsMixin.can_make_suppressive_fire")
    cross = bind(UNIT, "UnitState.can_make_river_crossing")
    assault = bind(UNIT, "UnitState.can_make_assault_crossing", ap_full=3)
    questions = {}
    for flag, enabled in (("arty", False), ("engineers", False), ("engineers", True)):
        hq = NS(has_action_flag=lambda name, feature: enabled)
        unit = NS(specs_has_flag=lambda name: name == flag, hq_id=1, _gamelike=NS(get_hq=lambda _: hq),
                  moved=False, equipment=0, weak=False, exp=1)
        causes = []
        set_piece(unit, NS(add_condition=lambda name: causes.append(name)))
        questions[f"set_piece_{flag}_{enabled}"] = causes
    for weak, exp, ap_used in ((True, 1, False), (False, 0, False), (False, 1, True)):
        unit = NS(weak=weak, exp=exp, ap_used=ap_used, specs_has_flag=lambda name: name == "arty")
        questions[f"suppress_weak={weak}_exp={exp}_ap_used={ap_used}"] = suppress(unit)
    for ap in (0, 3):
        unit = NS(equipment=0, moved=False, exp=1, weak=False, ap=ap)
        questions[f"cross_and_assault_ap={ap}"] = [cross(unit), assault(unit)]
    require(list(questions.values()) == [[], ["requires_active_artillery_specialists"], [], True, False, False,
                                          [True, False], [True, True]], "司令部行动门槛变化")
    return questions


def suppression(bind, consts):
    feint = bind(COMBAT, "_PinDown.run", W_SNOW="snow")
    fire = bind(COMBAT, "_SuppressiveFire.run", W_SNOW="snow")
    result = {}
    for ground, weather, entr, ruined in (("CLR", "dry", 0, False), ("TUN", "dry", 0, False),
                                          ("TUN", "dry", 1, False), ("SWP", "dry", 1, False),
                                          ("SWP", "snow", 1, False), ("MTN", "dry", 0, False),
                                          ("CTY", "dry", 0, True), ("CTY", "dry", 1, True)):
        game = NS(vector_map=NS(**vars(TERRAIN), river_type_between=lambda _: 0), _constants=consts,
                  weather=NS(item=lambda _: weather), terrain=NS(item=lambda _: ground),
                  hexmap=NS(neighbours_to_uvt=lambda *args: None), get_fort_description=lambda _: "",
                  is_city_in_ruins=lambda _: ruined, has_rearguard_flag=lambda _: False)
        combat = NS(game=game, dfe=NS(uv=(2, 1), entr=entr, tot_act=4, id=1, hidden_defense=False),
                    att=NS(uv=(1, 1), tot_act=4, active_specs=lambda *args: []),
                    roll=lambda *args, **kw: 1, _calc_gained_xp=lambda: None, _arty_shift=0, _armor_shift=0,
                    decision=lambda p: False)
        feint(combat, None, True)
        feint_sup = combat.dfe_suppressed
        fire(combat, None, True)
        result[f"{ground}/{weather}/entr={entr}/ruined={ruined}"] = [feint_sup, combat.suppressive_fire_chance]
    require(list(result.values()) == [[2, .5], [1, .5], [1, .4], [1, .4], [1, .5], [1, .35], [1, .35], [1, .4]],
            "佯攻或火力压制触发条件变化")
    return result


def thresholds(bind, consts):
    scope = dict(STATUS_FAILED_FINAL="fail", STATUS_NOT_DECIDED="open", STATUS_CAPTURED_FINAL="success")
    loss = bind(OBJECTIVES, "_ObjectiveFulfilled.get_state", **scope)
    destroy = bind(OBJECTIVES, "DestroyMax.get_state", **scope)
    take_prisoners = bind(OBJECTIVES, "_ObjectiveNotFulfilled.get_state", **scope)
    model = NS(num=3, _next_count=lambda objective, value: value)
    objectives = {label: [method(model, None, n) for n in (2, 3, 4)] for label, method in
                  (("loss", loss), ("destroy", destroy), ("prisoners", take_prisoners))}
    require(objectives == {"loss": ["open", "fail", "fail"], "destroy": ["open", "fail", "fail"],
                           "prisoners": ["open", "success", "success"]}, "目标阈值变化")
    add_prisoners = bind(HQ, "HQState.add_prisoners")
    intel = {}
    for level in range(1, 4):
        hq = NS(branch_levels={"intel": NS(level=level)}, prisoners=0, intels_revealed=0,
                _gamelike=NS(_constants=consts))
        intel[level] = [add_prisoners(hq, 1) for _ in range(3)]
    require(intel == {1: [0, 0, 1], 2: [0, 1, 0], 3: [1, 1, 1]}, "情报战俘阈值变化")
    return objectives, intel


def rewards(bind):
    increase = bind(CAMPAIGN, "Campaign.increase_supply_value")
    give = bind(REWARDS, "Supply.give_reward")
    result = {}
    for before in (40, 96):
        stock = NS(supply_value=before)
        game = NS(supply=[stock])
        campaign = NS(_current_game=game, standalone_scenario=True)
        campaign.increase_supply_value = lambda n, current_game: increase(campaign, n, current_game)
        effect = NS()
        give(effect, NS(campaign=campaign), None)
        result[before] = [effect.orig_supply, stock.supply_value]
    require(result[40] == [40, 50], "补给奖励不再是加 10 点")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    game = args.game.resolve()
    bind = functions(game, COMBAT_PINS)
    consts = NS(**read_yaml(game / "_packages/base/config/game.yml"))
    objectives, intel = thresholds(bind, consts)
    naval_inputs = bombardment_inputs(bind)
    data = dict(build=BUILD, live_game_tested=False, native_sha256=COMBAT_PINS,
                losses_kia_sup_stragglers=losses(bind), naval_bombardment_inputs=naval_inputs,
                strike_shifts=strike_shifts(bind, consts, naval_inputs), hq_action_requirements=hq_action_requirements(bind),
                feint_sup_and_suppressive_fire_chance=suppression(bind, consts), objective_thresholds=objectives,
                intel_per_prisoner_counts=intel, supply_rewards_before_after=rewards(bind))
    report = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    output = HERE / "combat-evidence.json"
    if args.record:
        output.write_text(report, encoding="utf8", newline="\n")
    elif output.read_text(encoding="utf8") != report:
        raise ValueError("复算与已记录战斗证据不同")
    print("战斗、战俘和目标阈值回放吻合")


if __name__ == "__main__":
    main()
