"""Build 25892462 的补给提示条件离线复现。默认只读，--record 可更新 supply-evidence.json。

只运行锁定的原生条件和数据分支。单位、移动路线、网络、指挥部接收方和失散官兵
容量由内存对象提供。验证回合、实参及候选格，不加载关卡或存档，不执行游戏动作。
"""

import argparse
from hashlib import sha256
from importlib.util import MAGIC_NUMBER
import json
import marshal
from pathlib import Path
import re
import sys
from types import CodeType, FunctionType, SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
BUILD = "25892462"
UNIT = "state/entities/unit.pyc"
HQ = "state/entities/hq.pyc"
MOVE = "state/game/actions/move.pyc"
CONSTANTS = "state/constants.pyc"
GAMELIKE = "state/gamelike/gamelike.pyc"
TURN = "state/game/actions/turn.pyc"
UNIT_ROUTER = "state/game/router_units.pyc"
PINS = {
    UNIT: "b821468cfa15fe666a2179ac9d834d28b0f2e139ef7172b3cfdaf687bc8eb8fa",
    HQ: "f1953576281ac6003341450793c8c47e5bbbe144915572c2d4182bb9df5940ef",
    MOVE: "573218e96875e8c158746904dc2e5ea9bcd19305b5ac624e3a164a58e2f97648",
    CONSTANTS: "e2349648ec7009018746a33ee96b74df17d1eaa5c1c3395b9c5f1337c4723fff",
    GAMELIKE: "2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    TURN: "c4b20b55b99a199e71b0da4b7a10e8bd050cc4a3475f5449ed720f7a1bd491af",
    UNIT_ROUTER: "efdc3f3d57eea3cef218810bfbdecd1994c9143fd5aecee245c83a67b1b3149a",
}


def require(condition, error):
    if not condition:
        raise ValueError(error)


def functions(game, pins=PINS):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(rf'"buildid"\s+"{BUILD}"', manifest), f"需要 Build {BUILD}")
    require(sys.version_info[:2] == (3, 14), "需 Python 3.14")

    def walk(code):
        yield code
        for child in code.co_consts:
            if isinstance(child, CodeType):
                yield from walk(child)

    files = {}
    for name, digest in pins.items():
        data = (game / "lib/uoc2" / name).read_bytes()
        require(data[:4] == MAGIC_NUMBER and sha256(data).hexdigest() == digest, f"字节码变化 {name}")
        files[name] = {code.co_qualname: code for code in walk(marshal.loads(data[16:]))}

    def bind(name, qualname, **scope):
        return FunctionType(files[name][qualname], scope)

    return bind


def unit_supply(bind):
    apply = bind(UNIT, "UnitState.apply_supply", unit_suppress_by_exp=(3, 2, 1, 1))
    mp_ap = bind(UNIT, "UnitState.apply_mp_ap", ap_full=3, ap_none=0)
    results = {}
    for exp, label in enumerate(("green", "regular", "veteran", "elite")):
        for with_spec in (False, True):
            shed = []
            spec = NS(active=True)
            u = NS(supply=3, exp=exp, act_st=4, sup_st=0, tot_act=5 if with_spec else 4,
                   calc_is_unit_supplied=lambda _: False, shed_stragglers=lambda _: shed.append(True),
                   kia=False, weak=False, specs={0: spec} if with_spec else {},
                   _gamelike=NS(), _loss_queue=[NS(spec_index=0)] if with_spec else [],
                   _type=NS(move=5))
            turns = []
            for _ in range(4):
                u.tot_act = u.act_st + int(with_spec and spec.active)
                apply(u, {}, None)
                u.tot_act = u.act_st + int(with_spec and spec.active)
                mp_ap(u)
                turns.append([u.supply, u.act_st, int(with_spec and spec.active), u.mp, u.ap, len(shed)])
            require([r[0] for r in turns] == [2, 1, 0, 0] and [r[5] for r in turns] == [0, 0, 0, 1],
                    f"缺补触发门槛变化 {label}")
            require([r[3:5] for r in turns] == [[5, 3], [5, 0], [4, 0], [4, 0]], f"MP/AP 门槛变化 {label}")
            require(turns[2][1:3] == [0, 0], f"第 3 回合未压制全部 {label}")
            require(turns[1][1:3] == [4 - (3, 2, 1, 1)[exp] + int(with_spec), 0], f"压制对象变化 {label}")
            results[label + (" / with specialist" if with_spec else " / steps only")] = turns
    return dict(columns=["supply", "active_steps", "active_specialist", "MP", "AP_status", "shed_calls"], rows=results)


def shedding(bind):
    run = bind(UNIT, "UnitState.shed_stragglers", max_stragglers=3)
    out = {}
    for space in (False, True):
        for size in (2, 4):
            losses, transitions = [], []
            game = NS(phase=0, can_place_stragglers=lambda _: space, get_stragglers_num_steps=lambda _: 2)
            u = NS(id=1, uv=(8, 8), _gamelike=game, tot_all=size, num_steps_in_loss_queue=lambda _: min(3, size),
                   apply_losses=lambda count, *_a, **_kw: losses.append(count), get_stragglers_data=lambda: ())
            dest = NS(move_on_uv=lambda phase, data, count, *_a, **_kw: transitions.append(count))
            run(u, dest)
            require(losses == [min(3, size)] and transitions == ([1] if space else []), "容量反例变化")
            out[f"units={size} space={space}"] = dict(loss=losses[0], new_stragglers=sum(transitions))
    return out


def recovery(bind):
    recover = bind(UNIT, "UnitState._fully_supply_unit", unit_recovery_by_exp=(1, 2, 3, 3))
    restore = bind(UNIT, "UnitState.apply_recovery_steps")
    routes = (("infantry", "plain"), ("infantry", "mountain"), ("mountain", "mountain"))
    out = {}
    for exp, standard in enumerate((1, 2, 3, 3)):
        for movement, terrain in routes:
            world = NS(vector_map=NS(T_MTN="mountain", terrain=NS(item=lambda _: terrain)))
            unit = NS(exp=exp, supply=2, uv=(1, 1), _type=NS(movement=movement), act_st=0, sup_st=4,
                      _loss_queue=[NS(active=False, spec_index=None) for _ in range(4)],
                      _gamelike=world, set_loss_queue=lambda: None)
            unit.apply_recovery_steps = lambda steps: restore(unit, steps)
            recover(unit, 0, False)
            expected = standard - int(movement != "mountain" and terrain == "mountain")
            # The game stops after decrementing k and only on equality to zero.
            if expected == 0:
                expected = 4
            require(unit.act_st == expected, "补给恢复的山地例外变化")
            out[f"exp={exp} movement={movement} terrain={terrain}"] = unit.act_st
    return out


def backup_supply(bind):
    supply = bind(UNIT, "UnitState.calc_is_unit_supplied")
    out = {}
    for has_dump in (False, True):
        router = NS(is_on_traffic=lambda _: False, get_disruption=lambda _: None)
        world = NS(_get_supply_router=lambda: router, has_supply_dump_flag=lambda _: has_dump,
                   remove_supply_dump_flag=lambda _: None)
        unit = NS(id=1, uv=(1, 1), _gamelike=world)
        data = dict(supply_dumped_units=[], not_supplied_disruption=[])
        out[str(has_dump)] = dict(supplied=bool(supply(unit, data)), spent=data["supply_dumped_units"])
    require(out == {"False": {"supplied": False, "spent": []}, "True": {"supplied": True, "spent": [1]}},
            "补给网络外使用储备的反例变化")
    return out


def hq_supply(bind):
    apply = bind(HQ, "HQState.apply_supply")
    turn = 7
    calls = []
    h = NS(disbanded=False, uv=(4, 4), supply=3, _gamelike=NS(in_supply_range=lambda _: False),
           _get_supp_branches=lambda branch: branch, _set_supp_branches=lambda _: None,
           _reorg=lambda start_turn: calls.append(start_turn))
    states = []
    for _ in range(4):
        _, steps_to_shed = apply(h)
        states.append((h.supply, steps_to_shed, list(calls)))
    require(states == [(2, 0, []), (1, 0, []), (0, -1, []), (0, -1, [True])], "HQ 缺补门槛变化")

    disband = bind(HQ, "HQState._reorg", branches_levels_schema=lambda *_a: dict)
    rebuild = []
    unit = NS(cp=0, max_cp=5, trucks=0, _template=NS(init_levels={}, trucks=2),
              _gamelike=NS(turn=turn, disband_hq=lambda self: rebuild.append(True)), force_pool=NS(clear=lambda: None))
    disband(unit, start_turn=True)
    require(unit.turn_disbanded == turn - 1 and rebuild == [True], "可同回合再部署的时间标记变化")
    return dict(columns=["supply", "force_pool_shed_flag", "reorg_calls"], rows=states,
                turn=turn, turn_disbanded=unit.turn_disbanded)


class StopAtOwnership(Exception):
    pass


def capture_inputs(bind):
    move = bind(MOVE, "Move._check_move_action")
    route = [(1, 1), (2, 1), (3, 1)]
    captured = {}

    def observe(game, tiles, *, new_enemy):
        raise StopAtOwnership(sorted(tiles))

    for supply in (0, 1, 3):
        for recon in (False, True):
            actor = NS(_unit=NS(supply=supply, specs_has_flag=lambda _: recon), route=route,
                       _get_uvs_ownership_change=observe, _possible_intel_markers=[])
            game = NS(positionable_neighbours_uvts=lambda _: ())
            try:
                move(actor, game, "move", [], None, False, set(), recon)
            except StopAtOwnership as stop:
                tiles = stop.args[0]
                require(tiles == (route[-1:] if supply == 0 else route[1:]), "所有权候选格变化")
                captured[f"supply={supply} recon={recon}"] = tiles
            else:
                raise ValueError("未进入所有权候选格回调")
    return captured


def recon_bounds(bind):
    # The HQState class assignment sets the native defaults to ('mobile', 2).
    position = bind(HQ, "HQState._is_recon_in_force_pos")
    destinations = bind(HQ, "HQState._get_unit_recon_in_force_pos", W_SNOW="snow")
    coords = [(2, 1), (3, 1), (4, 1)]
    out = {}
    for has_recon, weather in ((True, "dry"), (False, "snow"), (False, "dry")):
        costs = []

        def cost(unit, tile, *, movement, **kwargs):
            costs.append(movement)
            return tile[0]

        game = NS(own=NS(item=lambda _: 1), phase=0, has_unit_at=lambda _: False,
                  has_supply_source_at=lambda _: False, get_unit_move_cost_to_pos=cost,
                  positionable_neighbours=lambda _: coords, weather=NS(item=lambda _: weather))
        hq = NS(_gamelike=game)
        hq._is_recon_in_force_pos = lambda unit, tile, mode="mobile", limit=2: position(hq, unit, tile, mode, limit)
        unit = NS(uv=(1, 1), armor_mobile=False, ap_used=False, specs_has_flag=lambda _: has_recon)
        accepted = list(destinations(hq, unit))
        out[f"recon={has_recon}, weather={weather}"] = dict(cost_basis=sorted(set(costs)), accepted_costs=[t[0] for t in accepted])
    require(out == {"recon=True, weather=dry": dict(cost_basis=["mobile"], accepted_costs=[2]),
                    "recon=False, weather=snow": dict(cost_basis=["infantry"], accepted_costs=[2, 3]),
                    "recon=False, weather=dry": dict(cost_basis=[], accepted_costs=[])}, "武力侦察费用上限变化")
    return out


def trucks_after_capture(bind):
    get = bind(GAMELIKE, "Gamelike.get_available_trucks")
    set_count = bind(GAMELIKE, "Gamelike._set_available_trucks")
    add = bind(GAMELIKE, "Gamelike.add_available_trucks")
    delay = bind(GAMELIKE, "Gamelike.hub_reorg_basic_delay")
    advance_queue = bind(GAMELIKE, "Gamelike.move_available_trucks_queue")
    end_turn = bind(TURN, "EndTurn.apply")
    result = {}
    for owner in (0, 1):
        game = NS(phase=1 - owner, turn=5, num_turns=20, turn_seq=[0, 1], save_archive_ar_list=lambda: None,
                  supply=[NS(trucks=[0]), NS(trucks=[0])])
        game.get_available_trucks = lambda *, phase, delay: get(game, phase, delay)
        game._set_available_trucks = lambda phase, at, count: set_count(game, phase, at, count)
        game.hub_reorg_basic_delay = lambda uv, phase, overrun: delay(game, uv, phase, overrun)
        # Move._apply_move:187–192 schedules the trucks for the losing owner.
        add(game, owner, None, 2, (1, 1), True)
        initial_queue = game.supply[owner].trucks.copy()
        starts = []
        for _ in range(9):
            end_turn(None, game)
            # StartTurn.apply:106–107 advances only the current faction's queue.
            advance_queue(game)
            if game.phase == owner:
                starts.append([game.turn, get(game, owner, 0)])
                if starts[-1][1]:
                    break
        result[owner] = dict(initial_queue=initial_queue, owner_turn_starts=starts)
    require(result == {0: dict(initial_queue=[0, 0, 0, 0, 2], owner_turn_starts=[[6, 0], [7, 0], [8, 0], [9, 2]]),
                       1: dict(initial_queue=[0, 0, 0, 2], owner_turn_starts=[[5, 0], [6, 0], [7, 2]])},
            "枢纽被占后卡车归还时点变化")
    return result


def min_three_terrain(bind):
    create_cost = bind(UNIT_ROUTER, "unit_move_cost", W_MUD="mud", W_SNOW="snow")
    source, target = (1, 1), (2, 1)
    result = {}
    for base in (1, 4, "A", None):
        scenarios = {}
        for block in ("clear", "enemy_hq", "stragglers"):
            vector = NS(river_type_between_no_wadi_r=lambda _: 0, get_traffic_between=lambda _: 0,
                        hexmap=NS(neighbours_to_uvt=lambda *args: None), T_ALP="ALP", T_MTN="MTN")
            game = NS(vector_map=vector, phase=0, own=NS(item=lambda uv: int(uv == target)),
                      terrain=NS(item=lambda _: "test"), weather=NS(item=lambda _: "dry"),
                      terrain_types=NS(get_unit_movements=lambda _: {("test", "dry"): base}), get_visible_zocs=lambda: (),
                      has_hq_at=lambda _: block == "enemy_hq", get_blocking_stragglers_faction=lambda _: block == "stragglers",
                      get_stragglers_num_steps=lambda _: 3 if block == "stragglers" else 0)
            route_cost = create_cost(None, None, None, "infantry", game, False, True)
            cost = route_cost(source, target)
            scenarios[block] = cost[0] if cost else None
        result[str(base)] = scenarios
    require(result == {
        "1": dict(clear=1, enemy_hq=3, stragglers=3),
        "4": dict(clear=4, enemy_hq=3, stragglers=3),
        "A": dict(clear="A", enemy_hq="A", stragglers="A"),
        "None": dict(clear=None, enemy_hq=None, stragglers=None),
    }, f"敌方司令部或失散官兵对入格成本的计算变化 {result}")
    return result


def replay(game):
    bind = functions(game)
    return dict(build=BUILD, live_game_tested=False, native_sha256=PINS, unit_supply=unit_supply(bind),
                shedding=shedding(bind), movement=capture_inputs(bind), hq=hq_supply(bind),
                recovery=recovery(bind), backup_supply=backup_supply(bind), recon_bounds=recon_bounds(bind),
                trucks_after_capture=trucks_after_capture(bind), min_three_terrain=min_three_terrain(bind))


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    report = json.dumps(replay(args.game.resolve()), ensure_ascii=False, indent=2) + "\n"
    output = HERE / "supply-evidence.json"
    if args.record:
        output.write_text(report, encoding="utf8", newline="\n")
    elif output.read_text(encoding="utf8") != report:
        raise ValueError("复算与已记录补给证据不同")
    print("补给、所有权变化和武力侦察回放吻合")


if __name__ == "__main__":
    main()
