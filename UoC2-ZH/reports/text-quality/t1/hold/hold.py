"""T1 旁证。只读重放 No Retreat 的命令、战斗、退路和消息条件。"""
import argparse
from collections import namedtuple
from hashlib import sha256
import heapq
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "experience/replay.py"
FIXTURE_HASH = "764a7927093bee00e434b054b5a517a600a8bb92bb56ace56a7cad4df0215d35"
if sha256(FIXTURE.read_bytes()).hexdigest() != FIXTURE_HASH:
    raise ValueError("经验组公共夹具已变，请重审")
spec = spec_from_file_location("experience_for_hold", FIXTURE)
e = module_from_spec(spec)
spec.loader.exec_module(e)
check = e.check
PINS = {
    "state/game/route_positions": "301a9955e18e31e3bfdc109e2249eb2c207670923e6efe132beea40927720a8a",
    "state/game/router_units": "efdc3f3d57eea3cef218810bfbdecd1994c9143fd5aecee245c83a67b1b3149a",
    "state/game/actions/action": "a1f18dc7445151c4e97633c399a27562f764e7cf576fbfd98be2f40184d5a8d6",
    "state/entity_types/specialist_types": "670749aca80ddac52cd555cd2fca1cb76bc64b4baf7a2d98b02c0a4615af5f45",
    "common/sheets/unit_sheet": "af87b3afad34a94f80ebafeb43761aaef3ee08ed6efaa00dc9a17ab907feadb6",
    "common/sheets/combat_sheet": "5ff51d1cc952bdfcfe841c671fd437bff861e930048692046dbad9c63cfbafab",
    "common/animations/combat": "6e09d391798b9149f599e328aa1204189dc137c60e7c069387c508796fa8685f",
    "common/animations/common": "4841fe44883c86cf9bc6a798d40b9ac30849f23f51a3df0d9ceb65144c972250",
}
SPEC_HASH = "bc9a24688cbc4abf32f15443ac62d56f83ade064396a653fa19150a3ba49feb5"
ORDER = "id_msg_combat_no_retreat"
CORNERED = "id_msg_combat_cornered"


def get(name):
    raw = (e.GAME / "lib/uoc2" / (name+".pyc")).read_bytes()
    check(sha256(raw).hexdigest() == PINS[name], name)
    return e.probe.read_code(raw)


class BFSNodeDistance(namedtuple("Node", "distance route_length position came_from max_distance")):
    # 复现 route_positions.pyc 第45–46行的构造顺序，其余操作绑定原方法。
    def __new__(cls, position, came_from, max_distance, distance=0, route_length=0):
        return super().__new__(cls, distance, route_length, position, came_from, max_distance)


class RoutePositions:
    pass


class _SetPieceAttack(e._Combat):
    combat_type = "set_piece_attack"


def bind():
    e.bind_all()
    combat = e.code("game/combat")
    dice = dict(random=lambda: e.Game.roll)
    dice["_roll"] = e.fn(combat, "_roll", dice)
    e._Combat.roll = e.fn(combat, "_Combat.roll", dice, defaults=(1,))
    e.bind(_SetPieceAttack, combat, """_get_att_killed _set_att_suppression_k0 _get_dfe_killed
           _get_dfe_suppressed _dfe_entrenchment_removal _add_additional_shifts""", dice)
    e.properties(_SetPieceAttack, combat, {1256: "_city_ruin_chance"}, dice)
    nodes, path = get("state/game/route_positions"), get("state/game/router_units")
    scope = dict(set=set, filter=filter, heapq=heapq, reversed=reversed, enumerate=enumerate,
                 BFSNodeDistance=BFSNodeDistance, RoutePositions=RoutePositions,
                 random=NS(choice=lambda values: values[0]), W_MUD="mud", ActionNotPossibleError=ValueError)
    e.bind(RoutePositions, nodes, "__init__ __contains__ set get route_to route_to_nodes", scope)
    e.bind(BFSNodeDistance, nodes, "make_a_move better_or_equal", scope)
    e.properties(BFSNodeDistance, nodes, {48: "is_end_position"}, scope)
    for name in ("calculate_route", "own_neighbors"):
        scope[name] = e.fn(nodes, name, scope)
    for name in ("retreat_cost", "can_move_on_method", "retreat_route"):
        scope[name] = e.fn(path, name, scope, defaults=(False,) if name == "retreat_route" else ())
    # 替换公共经验样例的定值退路，此处由原生搜索实际算出。
    e.bind(e.Combat, e.code("game/actions/combat"),
           "_check_action_find_data _check_action_create_ar _changes_combat",
           scope, {"_check_action_find_data": (None,)*3})
    e.Combat._retreat_visible_route = e.fn(get("state/game/actions/action"), "GameAction._retreat_visible_route", scope)
    e.bind(e.Game, e.code("game/game"), "start_turn_clear _remove_units_from_set", scope)
    for name in ("has_any_defense_flag", "remove_defense_flag", "set_no_retreat_flag",
                 "remove_no_retreat_flag", "has_no_retreat_flag", "impassable_hexside"):
        setattr(e.Game, name, e.fn(e.code("gamelike/gamelike"), "Gamelike."+name, scope))
    for name in ("active_specs", "specs_has_flag", "specs_attack", "specs_defense", "specs_number_of_flag"):
        setattr(e.UnitState, name, e.fn(e.code("entities/unit"), "UnitState."+name, scope, defaults=(False,)))
    e.UnitState.can_make_no_retreat = e.fn(e.code("entities_view/unit"), "UnitMethodsMixin.can_make_no_retreat", {})
    e.UnitState.get_view_object = lambda u, **kwargs: NS(id=u.id, uv=u.uv, hq_id=u.hq_id, exp=u.exp, kia=u.kia)


def setup(edge="clear", terrain_cost=1):
    g = e.Game(phase=1)
    g.no_retreat_units, g.rearguard_units, g.elastic_defense_units, g.entrenched_units = set(), set(), set(), set()
    g.elastic = False
    g.get_unit = lambda i: next(u for u in g.units if u.id == i)
    g.has_unit = lambda i: any(u.id == i and not u.kia for u in g.units)
    # 进攻 (1,0) → 防守 (2,0)。只有 (3,0) 可作为退路，变动其所有权、格边和占用情况。
    g.positionable_neighbours = lambda uv: [(3, 0)] if uv == (2, 0) else []
    g.own = NS(item=lambda uv: 0 if edge == "enemy" else 1)
    g.has_unit_at = lambda uv: uv == (2, 0) or edge == "occupied"
    g.has_prepositioned_asset_at = lambda uv: edge == "blocked"
    g.get_nonphasing_front_line_positions = lambda: {(3, 0)} if edge == "front" else set()
    g.terrain_types = NS(get_unit_movements=lambda _: {(g.tiles["CLR"], "dry"): terrain_cost})
    g.vector_map.river_type_between_no_wadi = lambda _: {"river": 1, "bridge": 1, "wall": 4}.get(edge, 0)
    g.vector_map.get_traffic_between = lambda _: 1 if edge == "road" else 0
    g.bridge_between = lambda _: edge == "bridge"
    g.get_blocking_stragglers_faction = g.no
    return g


def order(g, unit):
    command = NS(unit_id=unit.id, _unit=unit)
    root = e.code("game/actions/hq_unit")
    e.fn(root, "NoRetreat._check_action", {"ActionNotPossibleError": ValueError})(command, g)
    e.fn(root, "NoRetreat._apply", {"ap_none": 0})(command, g)
    check(g.has_no_retreat_flag(unit.id) and (unit.ap, unit.mp) == (0, 0), "命令未生效")


def notification_defense(ar, changes):
    # 截获原生通知入口的首个请求，触达守方显示参数即停。没有窗口或渲染器。
    class Captured(Exception):
        pass

    def capture(*args, **kwargs):
        raise Captured(kwargs["hq_defense"])

    origin = changes.combat
    view = NS(hex_objects={u.uv: NS(unit_obj3d=NS(unit=u)) for u in (origin.att_orig, origin.dfe_orig)})
    changes.destroyed_map_objects = None
    call = e.fn(get("common/animations/combat"), "CombatAnimation.__init__",
                dict(app=NS(time=NS(msec=0)), UnitDamageAnimation=capture))
    try:
        call(NS(T_START=0, T_DFE_STATUS=0), view, changes, ar, 0, 0, False)
    except Captured as request:
        return request.args[0]
    raise ValueError("未到达守方通知入口")


def messages(ar, defense, orig, current):
    # 仅收集消息键。原生函数的显示、时间和动画对象均为内存替身。
    entries = []

    class Message:
        duration = 1

        def __init__(self, text, *args):
            self.text = text

    app = NS(locale=NS(get=lambda key, *args: key), rndr_3d=NS(get_pixel_h=lambda: 1))
    generate = e.fn(get("common/animations/common"), "UnitDamageAnimation._spawn_messages",
                    dict(app=app, MessageAnimation=Message, DT_MESSAGE_INTERVAL=1))
    unit = NS(kia=current.kia, uv=orig.uv)
    anim = NS(view=NS(add_animation=lambda msg: entries.append(msg.text)), start_time=0, unit_top_pos=None, ar=ar)
    generate(anim, unit, ar.dfe_killed, ar.dfe_suppressed, defense, None)
    return entries


def battle(roll=.05, edge="clear", cost=1, hold=True, power=300, prior=1, active=5,
           static=None, forecast=False, set_piece=False):
    e.Game.roll = roll
    g = setup(edge, cost)
    attacker = e.UnitState(g, 1, "ger_inf_42", power, 6)
    specs = {}
    if static is not None:
        # 原版没有配置这种分队。仅改变旗标，属性取零。
        typ = NS(attack=0, defense=0, flags=("no_retreat",), att_idx=5, dfe_idx=5)
        specs[0] = NS(type="test", active=static, flags=typ.flags, _type=typ, armor=0, artillery=0)
    defender = e.UnitState(g, 2, "us_inf_42", 100, active, specs=specs)
    g.units = [attacker, defender]
    if hold:
        order(g, defender)
    g.phase, g.phasing_faction = 0, "axis"
    g.start_turn_clear()
    check(g.has_no_retreat_flag(2) == hold, "敌回合开始时防御标志变化")
    g.set_unit_loss_queues()
    defender.losses = prior
    if forecast:
        defender.hidden_defense = True
        x = e._Combat(attacker, defender)
        x.run(random=False)
        return dict(loss=x.dfe_loss_shifts, retreat=x.retreat_shifts)
    action = e.Combat()
    action._check_action_find_data(g, _SetPieceAttack if set_piece else None, attacker, defender)
    result = action._check_action_create_ar()
    x = action.combat
    action._apply_combat(g)
    changed = NS(get_viewer_fow_method=lambda: g.no, events={}, _game_proxy=None)
    action._changes_combat(g, changed, True)
    display = notification_defense(result, changed)
    keys = messages(result, display, action.orig_dfe, defender)
    left = g.has_no_retreat_flag(2)
    g.phase, g.phasing_faction = 1, "allies"
    g.start_turn_clear()
    check(not g.has_no_retreat_flag(2), "己方下回合没有到期")
    return dict(order=hold, set_piece=set_piece, edge=edge, cost=cost, attack_xp=power, prior=prior, active=active,
                static=static, roll=roll, loss_shift=x.dfe_loss_shifts, retreat_shift=x.retreat_shifts,
                probability=x.retreat_prob, rolled=x.retreat, overrun=x.overrun, actual=result.retreat,
                route=result.retreat_route, cornered=result.cornered, losses=x.dfe_killed,
                suppressed=x.dfe_suppressed, remaining=[defender.act_st, defender.sup_st],
                weak=defender.weak, final_uv=defender.uv, flag_after=left, messages=keys)


def specialist_inventory():
    root = e.GAME / "_packages"
    files = sorted(root.glob("*/data/entity_types/specialists/*.yml"))
    digest = sha256()
    hits = []
    for f in files:
        data = f.read_bytes()
        path = f.relative_to(root).as_posix()
        digest.update(path.encode() + b"\0" + sha256(data).digest())
        if "no_retreat" in (e.yaml.load(data, Loader=e.yaml.CSafeLoader).get("flags") or []):
            hits.append(path)
    flags, = [t for t in get("state/entity_types/specialist_types").co_consts
              if isinstance(t, tuple) and "no_retreat" in t]
    check(len(files) == 375 and not hits and digest.hexdigest() == SPEC_HASH, "分队实际旗标范围变化")
    return dict(definitions=len(files), hash=digest.hexdigest(), allowed=flags, matching=hits)


def eligibility():
    results = {}
    for case in ("regular", "green", "weak", "supply", "other_order"):
        g = setup()
        d = e.UnitState(g, 2, "us_inf_42", 99 if case == "green" else 100, 2 if case == "weak" else 3,
                        supply=2 if case == "supply" else 3)
        if case == "other_order":
            g.rearguard_units.add(d.id)
        allowed = d.can_make_no_retreat()
        check(allowed == (case == "regular"), case)
        results[case] = bool(allowed)
    return results


def run():
    check(sys.dont_write_bytecode and e.probe.require_build() == "25892462", "需要匹配版本和 -B")
    for name in PINS:
        get(name)
    bind()
    path_cases = {}
    for edge in ("clear", "front", "occupied", "enemy", "blocked", "wall", "river", "bridge", "rough", "road"):
        row = battle(edge=edge, cost=3 if edge in ("road", "rough") else 1)
        expected = edge in ("clear", "front", "bridge", "road")
        check(row["probability"] == .1 and row["rolled"] and row["actual"] == expected, edge)
        check(row["cornered"] != expected and not row["flag_after"], edge)
        check(row["loss_shift"] == {"no_retreat": 1} and row["retreat_shift"] == {"no_retreat": -2}, edge)
        check(row["final_uv"] == ((3, 0) if expected else (2, 0)), edge)
        check(row["remaining"] == ([3, 0] if expected else [0, 3]), edge)
        check((CORNERED in row["messages"]) != expected and ORDER not in row["messages"], edge)
        path_cases[edge] = row

    cases = dict(no_order=battle(hold=False), prior_zero=battle(hold=False, prior=0),
                 no_order_blocked=battle(hold=False, edge="river"),
                 protected_zero=battle(prior=0), equal=battle(roll=.1),
                 damage_without=battle(hold=False, prior=0, power=200, roll=.95),
                 damage_with=battle(hold=True, prior=0, power=200, roll=.95),
                 weakened=battle(active=4, roll=.95), suppressed=battle(set_piece=True, roll=.95),
                 suppressed_weak=battle(set_piece=True, roll=.95, prior=0, active=4),
                 suppressed_retreat=battle(set_piece=True, roll=.05), flag_only=battle(hold=False, static=True),
                 inactive_flag=battle(hold=False, static=False), flag_stay=battle(hold=False, static=True, roll=.1))
    check([cases[k]["probability"] for k in ("prior_zero", "no_order", "protected_zero", "equal")]
          == [.5, .7, .1, .1], "判定未排除先前损失")
    check(cases["no_order_blocked"]["cornered"] and not cases["no_order_blocked"]["actual"], "无命令仍可受困")
    check(not cases["equal"]["rolled"] and cases["equal"]["flag_after"] and ORDER in cases["equal"]["messages"],
          "抽值等于阈值时应保留命令")
    check([cases[k]["losses"] for k in ("damage_without", "damage_with")] == [1, 2], "损失偏移")
    for k in ("weakened", "suppressed_weak"):
        r = cases[k]
        check(r["weak"] and not r["rolled"] and not r["flag_after"], k)
    check(cases["suppressed_weak"]["suppressed"] == 3 and not cases["suppressed_weak"]["losses"]
          and cases["suppressed"]["suppressed"] == 2 and cases["suppressed"]["flag_after"]
          and cases["suppressed_retreat"]["actual"], "压制与撤退")
    check(cases["flag_only"]["actual"] and cases["flag_only"]["probability"] == .1
          and cases["inactive_flag"]["probability"] == .7
          and ORDER not in cases["flag_stay"]["messages"], "静态分队标志与命令混淆")
    hidden = dict(hq=battle(forecast=True), specialist=battle(hold=False, static=True, forecast=True))
    check(hidden["hq"]["retreat"] == {"losses": 1}
          and hidden["specialist"]["retreat"] == {"no_retreat": -2}, "隐藏防御预估分支发生变化")
    # 独立注入冲突消息字段，只验证显示函数能否串接。正式战斗链不使用这组值。
    both = messages(NS(cornered=True, dfe_killed=0, dfe_suppressed=0), "no_retreat", NS(uv=(2, 0)), NS(kia=False))
    check(both == [ORDER, CORNERED], "消息层不再独立接收两种标志")
    return dict(build=25892462, live_game=False, inputs=PINS, shared_fixture_sha256=FIXTURE_HASH,
                eligibility=eligibility(), routes=path_cases, controls=cases, synthetic_messages=both,
                hidden_forecast=hidden, specialists=specialist_inventory())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="仅更新本目录 hold.json")
    options = parser.parse_args()
    result = run()
    evidence = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    path = HERE / "hold.json"
    if options.record:
        path.write_bytes(evidence)
    check(path.read_bytes() == evidence, "hold.json 与复算结果不符")
    print(path.name, len(result["routes"]), "routes", len(result["controls"]), "controls",
          sha256(evidence).hexdigest())
