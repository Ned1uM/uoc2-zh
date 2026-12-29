"""T1 交叉旁证。只复算局部条件，不打开窗口或读玩家数据。"""
import argparse
import csv
from functools import wraps
from collections import defaultdict, deque
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import BytesIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("t1_experience", HERE.parent / "experience/replay.py")
e = module_from_spec(spec)
spec.loader.exec_module(e)
check = e.check
FILES = {
    "lib/uoc2/state/game/router_supply.pyc": "12c6b85f1a8e89fdd1ac32198b5cba692a340f9e9ecc9910fe7ecfd4b1037462",
    "lib/uoc2/state/campaign/conference_actions.pyc": "9ad9539dbeb6d7718318f9ef54bffebf9e6f20158a000f13cb524388a6bfba15",
    "lib/uoc2/state/campaign/campaign.pyc": "0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    "lib/uoc2/state/entities/objective.pyc": "d82974d5c4864e1a0bcf2942aae3884f91ac4f825f40792c5d77f90c1e5eaf2c",
    "lib/uoc2/state/entities/objective_models.pyc": "cae7be7a5c90d1b3744e5c81d16b2124652602854058206dc58d5842cc4220ff",
    "lib/uoc2/state/entities/objective_rewards.pyc": "52bc3f860008d5f4f40bd9384b642a564ecdac1137511eb4e4b56a5d5403aabb",
    "lib/uoc2/state/game/actions/hq_action.pyc": "b533fd7b15d0a83ac66ee0fee0233c0bde7cc2e5ed68fcf7947a14613347d9da",
    "lib/uoc2/state/entities/hq.pyc": "f1953576281ac6003341450793c8c47e5bbbe144915572c2d4182bb9df5940ef",
    "lib/uoc2/state/game/actions/data_changes/stragglers_changes.pyc": "94eec2057e9893a9fc8d2508e61aa8536b6d2a27a3ef8fcc840978692906f49d",
    "lib/uoc2/main_screen/campaign_ctrl.pyc": "9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
    "lib/uoc2/common/gamelike_view.pyc": "5d9b2b779b73b845cd7b5a338f89498118570e9a8a07b7c7eebe7f15d34f5104",
    "lib/tools/map/hexmap.pyc": "433bba0b5c7bb027b9badf61bb069cdaa7c0351f2c5eb6d1d78e3605e8af3aff",
    "_packages/base/config/tutorials/tutorial_92.yml": "03d2cbbfcd8b640bae67604449a533d1838eccd7ec460e20ac677a2f42d2ec16",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/main.yml": "0a3b5ed7c9f53ebec603342513d923181f857529db3c7dfef64db8515df4ea14",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/own.npz": "d5ee1f071a98e0c441e49bd08e6ccbc0c1c8d57e766d6210d9f3c9ea62f13b92",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/units.yml": "4e1de47bf20fdf5e42832182a25ae825cb2638e97f114c0715f9e65496cb63e1",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/supply_sources.yml": "c6a786fbeddbcdf6eeee4a99c4287f21f337809ede48eea27b14197584479344",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/bridges.yml": "2d9018f772200d90e56ab1ea2d6eee8eecb543bcf7be9a40df7cc0a679016da8",
    "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/objectives.yml": "405e2b3428d6b11c6d24b9a69a58b08cf4adb0cc7418f4a9ea51a74171b7485d",
    "_packages/base/data/maps/louisiana/game_data/rivers.npz": "e0253a6adad80d215735903c749af698fb3d86ac2430487c24f88e9ab83d15ba",
    "_packages/base/data/maps/louisiana/game_data/rail.npz": "d75a7fc6b2516c2ff03d874307c6d008aa2decb807fdc55917e3ebe680505f07",
    "_packages/base/data/maps/louisiana/game_data/roads.npz": "69a281dd78cc6aa70a54317aacf489c0a77bfd90ecee5912adecd1ebd2f92f24",
    "_packages/base/data/maps/louisiana/game_data/terrain.npz": "5e0920e04767fad27c629ec301a0ea6e6ec3cd2380c2d0d3bad61b791f5f5999",
    "_packages/base/config/terrain/t_CLR.yml": "b48a2e256b560c094b483898f1f8effc1de2baaf146f61a21361bfabf77e936e",
    "_packages/base/config/terrain/t_SWP.yml": "d091595248b99ee126e2e6b013cac877d64093fa2e16e4d830474f700da7c723",
    "_packages/base/config/terrain/t_FOR.yml": "266f73f575c8486710d585f19a0935a9ac020cbdaf5cb4de02561cca858885ea",
    "_packages/base/config/terrain/t_CTY.yml": "9ebe6b8f8561ce44f4e98f298ffd2bd9003967a0b19ddc693317b5f578cc4af6"
}
SCENE = "_packages/base/data/scenarios/tutorial_92.usc/scenarios/tutorial_92/"
MAP = "_packages/base/data/maps/louisiana/game_data/"
ROUTER = "state/game/router_supply"
HQ = "state/entities/hq"
STRAG = "state/game/actions/data_changes/stragglers_changes"
UP = "state/game/actions/hq_action"
BOARD = "state/campaign/conference_actions"


def raw(key):
    data = (e.GAME/key).read_bytes()
    check(sha256(data).hexdigest() == FILES[key], key)
    return data


def yml(key):
    return e.yaml.load(raw(key), Loader=e.yaml.CSafeLoader)


def module(name):
    return e.probe.read_code(raw("lib/uoc2/" + name + ".pyc"))


def array(key, name, shape):
    with ZipFile(BytesIO(raw(key))) as z:
        data = z.read(name + ".npy")
    size = int.from_bytes(data[8:10], "little")
    head = data[10:10+size]
    check(data.startswith(b"\x93NUMPY\x01\x00") and b"'descr': '|u1'" in head
          and b"'fortran_order': False" in head and str(shape).encode() in head, name)
    return data[10+size:]


class RouterSupply:
    def __init__(self, uv, mode, disruption):
        self._rail = {uv: 10} if mode == "rail" else {}
        self._supply_hubs = {uv: NS()} if mode == "hub" else {}
        self._active_supply_sources = {uv: NS()} if mode == "source" else {}
        self.field = {uv: (3, disruption)} if disruption is not None else {}
        self.game_supply_hubs, self.phase = (), 0
        self.game = NS(get_supply_sources_phase_all=lambda _: (), get_ruined_cities=lambda: (),
                       get_pontoon_bridges=lambda: (), hexmap=NS(hex_center_coordinate=None),
                       vector_map=NS(river_type_between_ns=None))
        self.get_own_uvs = lambda: {uv}

    def _calc_field(self):
        return self.field


def supply():
    e.bind(RouterSupply, module(ROUTER), "is_on_traffic get_disruption get_supply_values",
           dict(set=set), {"get_supply_values": (False, None, None)})
    flags = e.code("gamelike/gamelike")
    has = e.fn(flags, "Gamelike.has_supply_dump_flag", {})
    remove = e.fn(flags, "Gamelike.remove_supply_dump_flag", {})
    uv = (42, 41)
    rows = []
    for rate, xp, supply_level, mode in ([(30, xp, n, "open") for xp in (0, 299, 300, 399) for n in (3, 2, 1, 0)]
            + [(10, 300, 3, "open"), (15, 300, 2, "open"), (0, 0, 3, "open"),
               (None, 300, 0, "open"), (None, 0, 3, "open")]
            + [(30, 0, 3, x) for x in ("source", "rail", "hub")]):
        g = e.Game()
        g.has_supply_dump_flag = lambda uid: has(g, uid)
        g.remove_supply_dump_flag = lambda uid: remove(g, uid)
        router = g.router = RouterSupply(uv, mode, rate)
        u = e.UnitState(g, 1, "ger_inf_42", xp, 4, supply=supply_level, uv=uv)
        if mode == "open":
            proxy = NS(get_unit_at=lambda x: u)
            view = router.get_supply_values(proxy)
            if rate is not None:
                check(view["uvs"][uv][1] == rate, "图中受阻值并非原始格值")
            else:
                check(view["out_of_supply_units"][uv] == supply_level, "网络外标记应与库存无关")
        expected = 100 if rate is None else max(0, rate - 10*(xp >= 300) - 5*(3-supply_level))
        if mode != "open":
            expected = 0
        for dump in (False, True):
            failed, consumed = [], []
            for roll in range(1, 101):
                e.Game.roll100 = roll
                g.supply_dump_units = {1} if dump else set()
                report = dict(supply_dumped_units=[], not_supplied_disruption=[])
                if not u.calc_is_unit_supplied(report):
                    failed.append(roll)
                if report["supply_dumped_units"]:
                    check(dump and not g.supply_dump_units, "补给未扣除")
                    consumed.append(roll)
            boundary = list(range(1, expected+1))
            check((failed, consumed) == (([], boundary) if dump else (boundary, [])), "补给判定边界漂移")
            rows.append(dict(input=mode, raw=rate, xp=xp, supply=supply_level, stock=dump,
                             failed=len(failed), consumed=len(consumed)))
    return rows


def tutorial():
    cfg = yml(SCENE + "main.yml")
    own = array(SCENE+"own.npz", "own", (80, 69))
    objective, = [r for r in yml(SCENE+"objectives.yml") if r.get("reward") and r["reward"]["type"] == "supply"]
    check(objective["model"]["uv"] == [41, 37] and cfg["deployment"] == [False, False], "开局条件变化")
    model = module("state/entities/objective_models")
    obj = module("state/entities/objective")
    reward = module("state/entities/objective_rewards")
    scope = dict(STATUS_NOT_DECIDED=0, STATUS_FAILED_FINAL=2, STATUS_CAPTURED=3, STATUS_CAPTURED_FINAL=4)
    # 只追踪本教程开局影响战区补给值的奖励。不涉及截止、失守和最终目标判定。
    class TakeAndHold:
        get_state_start_game = e.fn(model, "_ObjectiveOwn.get_state_start_game", scope)
        _state_by_own_faction = e.fn(model, "_ObjectiveOwn._state_by_own_faction", scope)

    class ObjectiveState:
        captured = property(e.fn(obj, "ObjectiveState.<lambda>", {}, line=57))
        calc_earned_prestige_score = lambda self: (0, 0)

    class Campaign:
        standalone_scenario, prestige, _current_game = True, 0, None
        increase_supply_value = e.fn(module("state/campaign/campaign"), "Campaign.increase_supply_value", {})

    class Supply:
        give_reward = e.fn(reward, "Supply.give_reward", {})

    e.bind(TakeAndHold, model, "_state_by_own get_state _set_captured", scope)
    e.bind(ObjectiveState, obj, "set_state_start_game _set_captured", scope)
    g = NS(campaign=Campaign(), turn=1, own=NS(item=lambda uv: own[uv[0]*69+uv[1]]),
           supply=[NS(**s) for s in cfg["supply"]], turn_seq=cfg["turn_seq"], add_score=lambda *_: None)
    o = ObjectiveState()
    o.__dict__.update(objective, _gamelike=g, _reward=Supply(), _model=TakeAndHold())
    o._model.__dict__.update(objective["model"])
    start = g.supply[0].supply_value
    o.set_state_start_game()
    end = g.supply[0].supply_value
    check((start, end) == (90, 100), "补给奖励变化")
    source, = [r for r in yml(SCENE + "supply_sources.yml") if r["id"] == 1]
    unit, = [r for r in yml(SCENE+"units.yml") if r["id"] == 1]
    return dict(raw_supply=start, controlled=own[41*69+37], start_after_reward=end,
                initial_unit=dict(xp=unit["xp"], supply=unit["supply"]),
                hub=hub_area(source, own, end), counterfactual=connected(start))


def connected(value):
    # 源和直连铁路枢纽的初始受阻值。铁路连接本身由地图独立核验，省略寻路。
    uv, dest = (58, 50), (50, 45)
    src = NS(type="rail", uv=uv, disruption=0)
    game = NS(get_phase_supply_value=lambda phase: value, get_supply_sources_phase=lambda _: [src],
              own=NS(item=lambda _: 0), _constants=e.Game._constants, is_city_in_ruins=lambda _: False,
              playable=NS(item=lambda x: x == dest))
    router = NS(game=game, phase=0, _supply_sources=defaultdict(list), supply_source_mp=1,
                _remove_bridges=None, _add_bridges=None, _supply_hubs={},
                game_supply_hubs=[NS(uv=dest, trucks=1, range=5, disruption=0)])
    def rail(_game, cost, nodes, **kw):
        node, = nodes
        return NS(positions={dest: NS(position=dest, disruption=node.disruption, distance=9)})
    f = e.fn(module(ROUTER), "RouterSupply._find_connected_supplies",
             dict(calculate_route=rail, supply_traffic_cost=lambda _: None,
                  traffic_neighbors=lambda *a, **kw: None,
                  SupplyTrafficNode=lambda d, *_: NS(disruption=d)))
    f(router)
    check(router._supply_hubs[dest].disruption == 100-value, "铁路枢纽初始受阻变化")
    return router._supply_hubs[dest].disruption


def hub_area(source, own, supply):
    """以实际地图、初始控制区和干燥假设，逐边调用原生费用。忽略后续战况变化。"""
    check(source["uv"] == [58, 50] and source["type"] == "rail" and source["value"] == 100,
          "铁路源变化")
    check(yml(SCENE+"main.yml")["weather_hint"] == "dry", "天气提示变化")
    rail = array(MAP+"rail.npz", "rail_type", (80, 69, 3))
    roads = array(MAP+"roads.npz", "roads_type", (80, 69, 3))
    rivers = array(MAP+"rivers.npz", "river_types", (80, 69, 3))
    tiles = array(MAP+"terrain.npz", "terrain", (80, 69))
    ruined = {tuple(edge) for edge, _ in yml(SCENE+"bridges.yml")["map"]}
    hv = e.probe.read_code(raw("lib/tools/map/hexmap.pyc"))
    meta, = [c for c in e.probe.codes(hv) if c.co_name == "HexMap"]

    class HexMap:
        pass
    for name, values in (
        ("_mv_jmptbl_odd", ((0,-1),(1,0),(1,1),(0,1),(-1,1),(-1,0))),
        ("_mv_jmptbl_even", ((0,-1),(1,-1),(1,0),(0,1),(-1,0),(-1,-1))),
        ("odd_uvdir_jumptable", ((-1,0,0),(0,0,2),(0,0,1),(-1,1,0),(-1,1,2),(-1,0,1))),
        ("even_uvdir_jumptable", ((-1,-1,0),(0,0,2),(0,0,1),(-1,0,0),(-1,0,2),(-1,-1,1)))):
        check(values in meta.co_consts, "六角格映射有变")
        setattr(HexMap, name, values)
    for name in ("hex_neighbours", "hex_side_to_uvt", "neighbours_to_uvt"):
        func = e.fn(hv, "HexMap."+name, dict(HexMap=HexMap, tuple=tuple))
        setattr(HexMap, name, (classmethod if func.__code__.co_varnames[0] == "cls" else staticmethod)(func))

    def idx(uv):
        return uv[0]*69 + uv[1]

    def pos(edge):
        return 3*idx(edge) + edge[2]

    def nearby(uv):
        for end in HexMap.hex_neighbours(uv):
            if own[idx(end)] == 0:
                yield end, HexMap.neighbours_to_uvt(uv, end)

    goal = (50, 45)
    paths = {tuple(source["uv"]): []}
    queue = deque(paths)
    while queue:
        uv = queue.popleft()
        for end, edge in nearby(uv):
            if end not in paths and rail[pos(edge)] and edge not in ruined and not rivers[pos(edge)]:
                paths[end] = paths[uv] + [end]
                queue.append(end)
    check(goal in paths and len(paths[goal]) == 9, "初始铁路不能直达新枢纽")
    g = e.Game()
    move = {g.tiles[n]: yml(e.BASE+"config/terrain/t_"+n+".yml")["movement"]["supply"]
            for n in ("CLR", "SWP", "FOR", "CTY")}
    g.terrain_types = NS(get_supply_movement=lambda: move)
    g.terrain.item = lambda uv: tiles[idx(uv)]
    g.hexmap = HexMap
    g.is_city_in_ruins = g.get_blocking_stragglers_faction = g.are_stragglers_blocking = g.no
    g.vector_map.river_type_between_no_wadi_r = lambda edge: rivers[pos(edge)]
    g.vector_map.get_traffic_between = lambda edge: 1 if rail[pos(edge)] or roads[pos(edge)] else 0
    g.bridge_between = lambda edge: int(edge not in ruined and g.vector_map.get_traffic_between(edge) > 0)
    cost = e.fn(module(ROUTER), "supply_cost", dict(W_MUD="mud", W_SNOW="snow", isinstance=isinstance))
    step = cost(g, True, None, None)
    check(connected(supply) == 0, "枢纽初始受阻变化")
    # 对相同坐标及剩余移动力取最小累计受阻值，多路径到达时保留更优选项。
    areas = []
    for trucks in (1, 2):
        mp = g._constants.supply_hubs_ranges[trucks-1]
        queue = deque([(goal, mp, 0)])
        labels, best = {}, {}
        while queue:
            start, left, accumulated = queue.popleft()
            if labels.get((start, left), 101) <= accumulated:
                continue
            labels[start, left] = accumulated
            best[start] = min(best.get(start, 101), accumulated)
            if not left:
                continue
            for end, edge in nearby(start):
                pair = step(start, end)
                if pair is None:
                    continue
                points, plus = pair
                if points in ("A", "A3"):
                    if left < 3:
                        continue
                    points = left
                if points <= left:
                    queue.append((end, left-points, min(100, accumulated+plus)))
        areas.append(dict(trucks=trucks, mp=mp, estimated_cells=len(best),
                          nonzero=[(k, v) for k, v in sorted(best.items()) if v]))
    return dict(connected_path=paths[goal], dry_cost_model=areas)


class HQState:
    id, phase, faction, uv = 1, 0, "allies", (0, 0)
    disbanded = moved = overrun = False
    supply, max_cp, cp, trucks = 1, 6, 6, 2
    xp, xp_target = 95, 100

    def __init__(self):
        self._gamelike = NS(IS_GAME=True, hq_upgrades={}, _constants=e.Game._constants, prestige=1000,
                            in_supply_range=lambda _: False)
        self.branch_levels = {"operations": NS(level=1)}
        self.branches = {"operations": [NS(action=name, sp_used=0, sp_avail=2, cost=3)
                                        for name in ("pindown", "set_piece_attack")]}

    def _find_random_specialization(self, branches, used, paid):
        return "pindown" if paid else "set_piece_attack"

    def get_view_object(self):
        return NS(cp=self.cp, max_cp=self.max_cp)

    def can_add_branch_level(self, name):
        return self.branch_levels[name].level < 3

    def _get_supp_branches(self, name):
        return {}

    def _set_supp_branches(self, changes):
        pass


def upgrades():
    conference, game_action = module(BOARD), module(UP)
    scope = dict(ConferenceActionNotPossibleError=ValueError, ActionNotPossibleError=ValueError,
                 vars=vars, hasattr=hasattr)
    # 复用真正的战役入口装饰器，拦截写入动作列表之前的请求对象。
    campaign = module("state/campaign/campaign")
    decorate = e.fn(campaign, "conference_action", {"wraps": wraps, **scope})
    gates = {}
    for name, args in (("action_add_truck", (1,)), ("action_add_branch_level", (1, "operations")),
                       ("action_buy_card", (1, 2))):
        action = decorate(e.fn(campaign, "Campaign."+name, scope))
        states = []
        for standalone, available in ((True, True), (False, False), (False, True)):
            obj = NS(in_state_conference=available, is_standalone=lambda: standalone,
                     add=lambda r: r, _get_action_object=lambda r: r)
            try:
                event = action(obj, *args)
                states.append(event.ar_type)
            except ValueError as exc:
                states.append(str(exc))
        check("standalone" in states[0] and "conference" in states[1] and states[2] == name[7:],
              "会议许可变动 " + name)
        gates[name] = states
    h = HQState()
    c = NS(hqs={1: h}, prestige=1000, get_hq_range_upgrades=lambda _: [10, 20, 30, 40, 50],
           get_hq_branch_upgrades=lambda *_: [10, 20, 30],
           conference_start_state=NS(hq_trucks=lambda *_: None, hq_branch_levels=lambda *_: None,
                                     store_cards=lambda *_: None),
           card_store={1: NS(unit_id=None, card_type="test", is_free=False)}, card_deck={},
           get_card_deck_limit=lambda: 3, card_types=NS(get_type=lambda _: NS(cost=10)))
    c.add_card = lambda name, **kw: c.card_deck.setdefault(kw["position"], name)
    for name in ("AddBranchLevel", "AddTruck", "BuyCard"):
        action = NS(hq_id=1, branch_name="operations", store_position=1, deck_position=2)
        action._check_prestige = lambda campaign: e.fn(conference, "_ConferenceAction._check_prestige",
                                                        scope)(action, campaign)
        check(e.fn(conference, name+".can_perform", scope)(action, c), name)
        e.fn(conference, name+".do", scope)(action, c)
    check((h.branch_levels["operations"].level, h.trucks, h.max_cp, c.card_deck) == (2, 3, 6, {2: "test"}),
          "会议动作有变")
    results = {}
    for desc in ("cp_upgrade", "paid_specialization", "free_specialization"):
        hq = HQState()
        game = hq._gamelike
        game.campaign = NS(prestige=game.prestige)
        check(hq.add_xp(4) is None and hq.xp == 99, "经验未满就触发升级")
        pending = hq.add_xp(1)
        check(pending and hq.xp == 0, "经验达标未触发升级")
        options = hq.next_hq_upgrade(pending)
        game.get_next_hq_upgrade = lambda *args, **kw: (options, pending)
        game.pop_hq_upgrade = lambda i: game.hq_upgrades[i].pop()
        op = NS(_find_and_check_hq=lambda _: None, _hq=hq, hq_id=1, _ar=NS(), desc=desc, _complete=False)
        e.fn(game_action, "HQUpgrade.check_action", scope)(op, game)
        e.fn(game_action, "HQUpgrade.apply", scope)(op, game)
        costs = [a.cost for a in hq.branches["operations"]]
        results[desc] = dict(max_cp=hq.max_cp, cp=hq.cp, costs=costs, prestige_spent=1000-game.campaign.prestige,
                             branch=hq.branch_levels["operations"].level, trucks=hq.trucks)
        check(hq.trucks == 2 and hq.branch_levels["operations"].level == 1, "局内升级改变了分支或范围")
        check((hq.cp, hq.max_cp, costs) == {"cp_upgrade": (7, 7, [3, 3]),
              "paid_specialization": (6, 6, [2, 3]), "free_specialization": (6, 6, [3, 2])}[desc], desc)
    h._references_campaing = False
    h._template = NS(fixed_range=None)
    radius = e.fn(module(HQ), "HQState.mp_range", {})
    h.trucks = 2
    before = radius(h)
    h.trucks = 3
    after = radius(h)
    h._template.fixed_range = 9
    check(before < after and radius(h) == 9, "范围边界变化")
    return dict(gates=gates, conference=dict(branch=2, trucks=3, max_cp=6, deck_size=len(c.card_deck),
                                            variable_range=[before, after], fixed_range=9), in_game=results)


class StragglersChanges:
    from_ar = None

    def __init__(self, places):
        home = HQState.uv
        cells = {(k+1, 0): n for k, n in enumerate(places)}
        self._hq_lost_steps, self._changes, self._stragglers_diff, self._ownership_uvs_change = {}, [], {}, {}
        self.game = NS(_constants=e.Game._constants, get_faction_phase=lambda _: 0,
                       get_stragglers_num_steps=lambda uv: cells.get(uv, 0), own=NS(item=lambda _: 0),
                       has_prepositioned_asset_at=lambda _: False,
                       ownership_methods=NS(get_front_line_distance=lambda _: {}))
        self.routes = NS(positions={uv: NS(distance=i+1) for i, uv in enumerate(cells)},
                         route_to=lambda uv: [home, uv])

    def get_force_field(self, phase):
        return {}

    def _is_hub_method(self, phase):
        return lambda _: False


def stragglers():
    class Pool:
        def __init__(self):
            self.data = [NS(spec="test", quantity=1), NS(equipment="armor", quantity=2),
                         NS(equipment="infantry", quantity=5, nationality="us")]

        def clear(self):
            self.data.clear()

    def route(game, *args, **kw):
        return context.routes

    scope = dict(max_stragglers=3, stragglers_cost=lambda _: None, BFSNodeDistance=lambda *a: None,
                 own_neighbors=lambda *a: None, calculate_route=route)
    e.bind(StragglersChanges, module(STRAG), """get_num_steps set_hq_start_turn combat_from_uv
           is_from_ar _new_stragglers _add_change get_own move_on_uv set_on_uvs_routes""", scope,
           {"_add_change": (None, None, None, None, False, True), "move_on_uv": (None, None, True),
            "set_on_uvs_routes": (None, None), "combat_from_uv": (None, None, None)})
    examples = []
    for occupied in ([], [0], [2], [3], [0, 0], [1, 2], [3, 3], [0, 0, 0]):
        hq = HQState()
        hq.force_pool = Pool()
        context = StragglersChanges(occupied)
        g = context.game
        g.hqs, g.phasing_faction = {1: hq}, "allies"
        e.fn(e.code("game/game"), "Game.set_hqs_data", {})(g, context)
        placed = [c.num_steps for c in context._changes]
        check(not hq.force_pool.data and hq.supply == 0 and hq.cp == 0, "第3次缺补未清池或未压制全部指挥点")
        check(sum(placed) == min(5, sum(3-n for n in occupied))
              and all(c.stragglers_data["equipment"] is None for c in context._changes),
              "生成数量与可用容量不符")
        examples.append(dict(occupied=occupied, regular=5, armor=2, specialist=1,
                             placed=placed, total=sum(placed), pool_cleared=not hq.force_pool.data))
    return examples


def bind():
    e.bind_all()
    scope = dict(unit_equipment_none="infantry", hasattr=hasattr, filter=filter, reversed=reversed,
                 hq_max_cp=9, divmod=divmod, set=set)
    hq = module(HQ)
    e.bind(HQState, hq, """_fp_2_stragglers_data _iterate_shed_stragglers apply_supply
           remove_from_the_force_pool add_xp next_hq_upgrade create_hq_upgrade_data
           _find_action_data add_specialization""", scope)
    HQState.supp_max_cp = property(e.fn(hq, "HQState.supp_max_cp", scope))
    HQState.current_max_cp = property(e.fn(hq, "HQState.<lambda>", scope, line=140))


def run():
    check(sys.dont_write_bytecode and e.probe.require_build() == "25892462", "运行环境变化")
    for key in FILES:
        raw(key)
    bind()
    with (e.ZH.parent / "UoC2-phase1/samples.csv").open(encoding="utf-8-sig", newline="") as stream:
        protected = list(csv.DictReader(stream))[30]
    key = "id_super_tooltip_sheet_items_supply_legend_supplied_hqs_bullet_2_3"
    check(protected["词条 ID"] == key and protected["精校译文"] == e.yml(e.WORK)[key], "第 31 条保护样本变化")
    rates, scenario, courses, caps = supply(), tutorial(), upgrades(), stragglers()
    check(len(rates) == 48 and not scenario["hub"]["dry_cost_model"][0]["nonzero"], "补给反例变化")
    return dict(sha256=FILES, build=25892462, live_game=False, protected_sample=31,
                shared_inputs=e.PINS, support_sha256=sha256(Path(e.__file__).read_bytes()).hexdigest(),
                unit_rolls=rates, tutorial92=scenario, hq_upgrades=courses, hq_pool=caps)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="仅更新本目录 cross.json")
    opt = parser.parse_args()
    result = run()
    output = HERE / "cross.json"
    blob = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    if opt.record:
        output.write_bytes(blob)
    check(output.read_bytes() == blob, "交叉验证结果不一致")
    print("cross.json", len(result["unit_rolls"])*100, "rolls", len(result["hq_pool"]), "HQ cases",
          sha256(blob).hexdigest())
