"""T1 · 仅 #8344 与 #8345。绑定原版已核指纹的计算函数，不导入游戏或读取玩家状态。"""
import argparse
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import sys
from types import FunctionType, SimpleNamespace as NS
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ZH = HERE.parents[3]
sys.path[:0] = [str(ZH.parent / "UoC2-phase1/vendor"), str(ZH / "reports/localization-trace")]
import yaml
import probe

GAME = probe.GAME
OUTPUT = HERE / "evidence.json"
STATE = "lib/uoc2/state/"
BASE = "_packages/base/"
TYPES = BASE + "data/entity_types/"
YUG = "_packages/dlc1/data/campaigns/blitzkrieg.usc/"
SCENE = YUG + "scenarios/unternehmen_25/"
TERRAIN = BASE + "data/maps/europe_10/game_data/terrain.npz"
WORK = "working/localization/chi/strings.yml"
PINS = {
    WORK: "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    STATE+"game/actions/combat.pyc": "c16cbd77067e4368a2d80e3b7bf9658c3e0dbb61c41ea83c798e7cb6306e4a5b",
    STATE+"game/combat.pyc": "732610916d66bf468b484783284e3683e8d135a804a0be5f179db6f0050eea84",
    STATE+"game/game.pyc": "5786c31e62d79e3f9096ecaf7bbbe1ef0826911204aa3e8f8e7f7fed7af40e21",
    STATE+"entities/unit.pyc": "b821468cfa15fe666a2179ac9d834d28b0f2e139ef7172b3cfdaf687bc8eb8fa",
    STATE+"gamelike/gamelike.pyc": "2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    STATE+"entities_view/unit.pyc": "6df9ef8d0d0e74399e03647bb3464b010ac72d6cf8501a352b78c7fd4d6d7434",
    TYPES+"unit_types/us_arm_42.yml": "f8300ebe6a1c903c5aabd1cca0f3593970b2a97073c0c32656b253acc4062432",
    STATE+"game/actions/hq_unit.pyc": "aa2482cda2cc5548e91dc79c84a2af0392f2536738a4d082656def148939d831",
    STATE+"game/actions/theater_assets.pyc": "1f11cdcc4ff492808a81a4ddec421e4596b9d6327981d3b5f859d47c56d0c893",
    STATE+"game/actions/move.pyc": "573218e96875e8c158746904dc2e5ea9bcd19305b5ac624e3a164a58e2f97648",
    STATE+"game/actions/turn.pyc": "c4b20b55b99a199e71b0da4b7a10e8bd050cc4a3475f5449ed720f7a1bd491af",
    STATE+"constants.pyc": "e2349648ec7009018746a33ee96b74df17d1eaa5c1c3395b9c5f1337c4723fff",
    "lib/uoc2/common/tooltips.pyc": "35ff21e5d04735722b006a86d89a0f506cece2540185d895ed03b5415eefb615",
    "lib/uoc2/game_world/ctrl.pyc": "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    BASE+"config/ui/yml/tooltip_sheet.yml": "a0525d2bf54c8b742b8a98842bcf4eb7016169341c6e9ace6bb13a5267b8f4cd",
    BASE+"config/terrain/terrain.yml": "97298ae3aa1cf279a3f637acf3a19e933aa8497953f728653b286dfb9eee44f3",
    BASE+"config/game.yml": "acbb649e7153dddb2510e8b2a329c3bac76463d636e29d1dcfcab18a77ee6e72",
    BASE+"localization/eng/tooltips.yml": "c8d3772495e4b568d5ae7eebd366ef00fa55802df15dd9b105985d67b7ad54a2",
    TYPES+"factions.yml": "4500a9fdc1d252d51f7150864527b4fc69da74728bf8847021a5158da19c7118",
    TYPES+"unit_types/yug_inf_41.yml": "c1d85bbc46e71d4cf7afbb6915f0391a859383ba83bbc41ec15b165d509cb0c5",
    TYPES+"unit_types/ger_geb_41.yml": "72f48262e4fb2e0a3d029179860f15b063d2be133d7fdca9df59e064d0922bb7",
    TYPES+"unit_types/ger_inf_42.yml": "37cb3aaac1864c2a438e7a1bdbba7cc389c824134e5e2ec603329532d54aa8d1",
    TYPES+"unit_types/us_inf_42.yml": "e1f0c91fc5f763f583aa2bd77b976f868cfa333896b2447f8e500ff023fcfad6",
    SCENE+"units.yml": "924d81a5609beafbdf59351db73023fd9e50a2c83d9c6dfc43271aac9961b973",
    SCENE+"main.yml": "a4172be3c69c54096ae36f95fd6dfb250909638b4e897461a208e3e15c47ae8b",
    YUG+"units.yml": "449f82424b4c3ad1bf05ff2ef5b19e1196d1d2b2cb4cb8b2f299ecb1860a9062",
    TERRAIN: "f748df703af7b270425884c6bf81d3936647b66cac1ed0f75bf99ba307eb7cf0",
}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def read(name):
    raw = ((ZH if name == WORK else GAME) / name).read_bytes()
    check(sha256(raw).hexdigest() == PINS[name], "输入变化 " + name)
    return raw


def yml(name):
    return yaml.load(read(name), Loader=yaml.CSafeLoader)


def code(name):
    return probe.read_code(read(STATE + name + ".pyc"))


def fn(root, name, scope, *, line=None, defaults=()):
    item, = [c for c in probe.codes(root) if c.co_qualname == name
             and (line is None or c.co_firstlineno == line)]
    safe = dict(min=min, max=max, int=int, len=len, sum=sum, abs=abs, range=range, round=round,
                list=list, dict=dict, sorted=sorted, getattr=getattr, any=any, bool=bool)
    return FunctionType(item, {"__builtins__": safe, "SimpleNamespace": NS, **scope}, argdefs=defaults)


def bind(cls, root, names, scope, defaults=None):
    for name in names.split():
        setattr(cls, name, fn(root, cls.__name__ + "." + name, scope,
                              defaults=(defaults or {}).get(name, ())))


def properties(cls, root, names, scope):
    for line, name in names.items():
        setattr(cls, name, property(fn(root, cls.__name__ + ".<lambda>", scope, line=line)))


class UnitState:
    def __init__(self, game, uid, kind, xp, active, suppressed=0, *, uv=None, supply=3, specs=None):
        self._gamelike, self.id, self.hq_id = game, uid, uid
        self._type = NS(**({"armor_def": False} | game.types[kind]))
        self.uv, self.xp = uv or (uid, 0), xp
        self.act_st, self.sup_st = active, suppressed
        self.specs = specs or {}
        self.supply, self.supplied_by = supply, 0
        self.losses = self.retreated = self.entr = 0
        self.in_hq_range = self.hidden_defense = False
        self.ap = self.mp = 3
        self.set_loss_queue()

    # 战斗夹具只使用无配属分队的单位。带分队的补给夹具不走以下战斗接口。
    def items(self, *args, **kwargs):
        check(not self.specs, "战斗夹具不可带配属分队")
        return ()

    def count(self, *args, **kwargs):
        return len(self.items())

    specs_number_of_flag = specs_attack = specs_defense = specs_has_flag = count
    specs_with_flags = active_specs = items

    def get_view_object(self):
        return NS(hq_id=self.hq_id, uv=self.uv, exp=self.exp)


class Game:
    def __init__(self, *, phase=0, turn=2, terrain="CLR", supplied=True):
        self.IS_GAME, self.phase, self.turn = True, phase, turn
        self.phasing_faction = ("axis", "allies")[phase]
        self.vector_map = NS(**{"T_"+k: v for k, v in self.tiles.items()},
                             river_type_between=lambda _: 0,
                             terrain_types=NS(string_name=lambda _: terrain))
        self.vector_map.terrain = self.terrain = NS(item=lambda _: self.tiles[terrain])
        self.weather = NS(item=lambda _: "dry")
        self.hexmap = NS(neighbours_to_uvt=lambda a, b: (*a, 0), are_hexes_adj=lambda a, b: b == (a[0]+1, a[1]))
        self._info_lost_hq_xp = defaultdict(int)
        self.campaign = NS(level="normal", card_deck={})
        self.faction_types = NS(get_type=lambda faction: NS(**self.factions[faction]))
        self.tow_sup, self.units, self.moved = [], [], []
        self.router = NS(is_on_traffic=lambda _: False,
                         get_disruption=lambda _: 0 if supplied else None)

    def get_faction_phase(self, faction):
        return ("axis", "allies").index(faction)

    def is_unit_phasing(self, unit):
        return unit.faction == self.phasing_faction

    def get_alive_units(self):
        return self.units

    def _get_supply_router(self):
        return self.router

    def move_unit(self, unit, uv):
        self.moved.append(unit.id)
        unit.uv = uv

    def noop(self, *args):
        return None

    def no(self, *args):
        return False

    def has_elastic_defense_flag(self, uid):
        return self.elastic

    remove_defense_flag = remove_rearguard_flag = get_fort_description = noop
    unit_deactivate_specs = find_zocs = noop
    get_naval_defensive_fire = has_no_retreat_flag = has_rearguard_flag = no

    has_any_defense_flag = no
    kill_unit = add_score = noop

    def get_hq(self, uid):
        return NS(xp=0, get_view_object=lambda: None, add_losses=self.noop)

    dump = False
    tow = ()
    roll100 = 100

    def get_unit_tow_sup_idxs(self, uid):
        return self.tow

    def has_supply_dump_flag(self, uid):
        return self.dump

    def remove_supply_dump_flag(self, uid):
        self.dump = False

    def in_supply_range(self, uv):
        return self.router.get_disruption(uv) == 0


class _Combat:
    # 原类体 370–371、616–620 的字段。仅测普通交战和弹性防御反击。
    scale, sigma = 3/math.log(3), 1.0
    _set_armor_shift = _set_arty_shift = _set_terrain_shift = _set_weather_shift = _set_entr_shift = True
    combat_type = "attack"


class Combat:
    _complete, _rearguard_route, _rearguard_combat = False, None, False
    att_id, dfe_id, ar_type = 1, 2, "attack"

    CHECK_ELASTIC_DEFENSE = USE_PINDOWN_COMBAT = True


def bind_all():
    unit, battle, action, game = map(code, ("entities/unit", "game/combat", "game/actions/combat", "game/game"))
    const = code("constants")
    Game.tiles = yml(BASE + "config/terrain/terrain.yml")["types"]
    Game._constants = NS(**yml(BASE + "config/game.yml"))
    Game.types = {kind: yml(TYPES+"unit_types/"+kind+".yml")
                  for kind in ("ger_inf_42", "us_inf_42", "yug_inf_41", "ger_geb_41", "us_arm_42")}
    Game.factions = yml(TYPES + "factions.yml")
    check((1, 2, 3, 3) in const.co_consts and (3, 2, 1, 1) in const.co_consts
          and ("green", "regular", "veteran", "elite") in const.co_consts, "经验或补给表改变")
    check(Game._constants.earned_experience == [20, 10, 5, 1], "经验配置变化")
    scope = dict(defaultdict=defaultdict, exp_green=0, exp_veteran=2, exp_elite=3,
                 ap_none=0, ap_full=3, ap_lock=2, unit_recovery_by_exp=(1, 2, 3, 3), unit_suppress_by_exp=(3, 2, 1, 1),
                 _exp_2_new_xp={i: v for i, v in enumerate(Game._constants.earned_experience) if i},
                 W_MUD="mud", W_SNOW="snow", log=math.log, Decimal=Decimal, ROUND_HALF_UP=ROUND_HALF_UP,
                 random=lambda: Game.roll, gauss=lambda odds, sigma: odds, choice=lambda seq: seq[0],
                 retreat_route=lambda game, unit: game.route)
    for helper in ("round_half_up", "_roll", "_unit_losses"):
        scope[helper] = fn(battle, helper, scope)
    bind(Game, game, "set_units_data_start_turn", scope)
    Game.set_unit_loss_queues = fn(code("gamelike/gamelike"), "Gamelike.set_unit_loss_queues", scope)
    UnitState.armor_mobile = property(fn(code("entities_view/unit"), "UnitMethodsMixin.<lambda>", scope, line=45))
    UnitState.can_make_elastic_defense = fn(code("entities_view/unit"), "UnitMethodsMixin.can_make_elastic_defense", scope)
    bind(UnitState, unit, """can_make_combat kill add_xp apply_losses apply_retreat apply_cornered is_killed_by
         num_steps_in_loss_queue calc_is_unit_supplied apply_supply _fully_supply_unit apply_mp_ap
         apply_recovery_steps set_loss_queue _create_loss_queue""", scope | {"random": NS(randint=lambda a, b: Game.roll100)},
         {"apply_losses": (True,), "_fully_supply_unit": (True,)})
    properties(UnitState, unit, {150: "ap_used"} | dict(enumerate(
        "tot_st tot_act tot_specs tot_act_specs tot_all weak exp kia in_supply".split(), 125))
        | dict(enumerate("phasing faction nationality attack defense equipment equipment_q armor armor_def movement".split(), 137)),
        scope)
    bind(_Combat, battle, """__init__ clear run _calc_gained_xp _new_xp decision randomize choice
         in_odds_index _get_att_killed _get_dfe_killed _get_dfe_suppressed _set_att_suppression_k0
         add_armor_shift add_arty_shift add_terrain_shift add_combat_shift add_att_loss_shift
         add_dfe_loss_shift add_retreat_shift _overrun_calc _add_additional_shifts _river_combat_shift
         switch_outcome_sides""", scope, {"__init__": (None, False), "run": (None, False)})
    properties(_Combat, battle, dict(zip((573, 574, 576, 577, 579, 580, 581, 582),
        "_armor_shift armor_shift_f terrain_shift _arty_shift combat_shift att_loss_shift dfe_loss_shift retreat_shift".split(),
        strict=True)), scope)
    # 原生弹性防御会清掉撤退标志并交换已算好的 XP。先记录内层角色。
    calc = _Combat._calc_gained_xp

    def observed(combat):
        calc(combat)
        combat.inner = dict(attacker=combat.att.id, defender=combat.dfe.id,
                            flag=combat.retreat, probability=combat.retreat_prob,
                            xp=[combat.att_xp, combat.dfe_xp])
    _Combat._calc_gained_xp = observed
    scope["_Combat"] = _Combat
    for name, args in (("elastic_defense_combat", (None,)), ("_gen_combat_possible", ()),
                       ("_gen_combat_run", ()), ("combat_possible", (None, None)), ("combat_run", ())):
        scope[name] = fn(battle, name, scope, defaults=args)
    bind(Combat, action, "_check_changed_attacks run_combat _run_combat _check_action_find_data _apply_combat",
         scope, {"run_combat": (None,), "_check_changed_attacks": (None,), "_check_action_find_data": (None,)*3})


def battle_case(roll, route, xp=50, dxp=50, attacker=5, defender=4, reverse=False):
    Game.roll = roll
    game = Game()
    game.elastic = reverse
    game.route = [(2, 0), (3, 0)] if route else None
    a = UnitState(game, 1, "ger_inf_42", xp, attacker)
    b = UnitState(game, 2, "us_arm_42" if reverse else "us_inf_42", dxp, defender)
    if reverse:
        check(b.can_make_elastic_defense(), "弹性防御前置条件不满足")
    act = Combat()
    act._check_action_find_data(game, None, a, b)
    x = act.combat
    act._apply_combat(game)
    check((a.xp, b.xp) == (xp if act.att_kia else min(399, xp+x.att_xp),
                          dxp if act.dfe_kia else min(399, dxp+x.dfe_xp)), "实际入账与经验字段不符")
    return dict(roll=roll, route=route, inner=x.inner, elastic=x.counterattack, start=[xp, dxp], strength=[attacker, defender],
                probability=x.retreat_prob, flag=x.retreat, kia=[act.att_kia, act.dfe_kia], moved=game.moved, cornered=act.cornered,
                lost=[x.att_killed, x.dfe_killed], suppressed=[x.att_suppressed, x.dfe_suppressed],
                stragglers=[x.att_stragglers, x.dfe_stragglers], xp=[x.att_xp, x.dfe_xp], end=[a.xp, b.xp])


def tooltip_examples(working):
    """原生分派和填值，界面树只提供 YAML 中已存在的字段和临时文本对象。"""
    root = probe.read_code(read("lib/uoc2/common/tooltips.pyc"))
    content, = yml(BASE+"config/ui/yml/tooltip_sheet.yml")["children"]
    names = {c["name"] for c in content["children"]}
    check({"super_text", "details_text", "tooltip_text"} <= names, "经验提示字段变化")
    nodes = {}
    requested, results = [], []

    def edit(filename):
        check(filename == "tooltip_sheet.yml", "提示资源变化")
        nodes.clear()
        nodes.update({n: NS(text=None) for n in names})
        nodes["content"] = NS(children=list(nodes.values()))
        return NS(find=lambda name, **kw: nodes.get(name), io=None)

    def lookup(key):
        requested.append(key)
        return working[key]

    scope = dict(app=NS(locale=NS(get=lookup, has_str_id=lambda k: k in working),
                        tooltips=NS(set_tooltip_info=lambda info: None)),
                 YAMLEdit=edit, TooltipInfo=lambda *args: args, get_hotkey_spec=lambda _: None,
                 experiences=("green", "regular", "veteran", "elite"))
    for helper in ("_details_node", "sheet_super_tooltip", "unit_sheet_super_tooltip"):
        scope[helper] = fn(root, helper, scope)
    for xp in (0, 99, 100, 199, 200, 299, 300, 399):
        requested.clear()
        u = UnitState(Game(), 1, "ger_inf_42", xp, 5)
        scope["unit_sheet_super_tooltip"]("exp", u, None)
        k = "id_super_tooltip_sheet_items_exp_" + scope["experiences"][u.exp]
        check(k in requested and k+"_details" in requested and nodes["super_text"].text == working[k]
              and nodes["details_text"].text == working[k+"_details"], "原生填值不符")
        results.append(dict(xp=xp, requested=requested[:], green=u.exp == 0))
    return results


def xp_examples():
    # 只测经验结算器的非对称样本，输入不是一场推演出来的战斗。
    cases = []
    for xp in (0, 99, 100, 199, 200, 299, 300, 399):
        for retreat in (False, True):
            for own, other in (((0, 0), (0, 0)), ((1, 0), (0, 2)), ((0, 2), (1, 0)), ((1, 1), (2, 1))):
                game = Game()
                a, b = UnitState(game, 1, "ger_inf_42", xp, 5), UnitState(game, 2, "us_inf_42", xp, 4)
                check(a.exp == b.exp == xp // 100, "经验档边界有变")
                x = _Combat(a, b)
                x.retreat = retreat
                x.att_killed, x.att_suppressed = own
                x.dfe_killed, x.dfe_suppressed = other
                x._calc_gained_xp()
                check(x.att_xp == sum(other)*[20, 10, 5, 1][a.exp], "进攻经验不符")
                check(x.dfe_xp == ((sum(own)+int(retreat))*20 if xp < 100 else 0), "防守经验不符")
                cases.append([xp, retreat, *own, *other, x.att_xp, x.dfe_xp])
    return dict(fields=["xp", "retreat", "att_loss", "att_sup", "dfe_loss", "dfe_sup", "att_gain", "dfe_gain"],
                cases=cases)


def battles():
    results = dict(retreat=battle_case(.05, True), cornered=battle_case(.05, False),
                   equal=battle_case(.1, True), above=battle_case(.95, True),
                   defender_kia=battle_case(.05, True, defender=2),
                   attacker_kia=battle_case(.95, True, attacker=3, defender=6),
                   elastic=battle_case(.05, True, dxp=100, attacker=6, defender=4, reverse=True),
                   elastic_no_check=battle_case(.95, True, dxp=100, attacker=6, defender=4, reverse=True))
    for name in ("retreat", "cornered", "equal", "above"):
        r = results[name]
        check(r["probability"] == .1 and r["lost"] == [1, 1] and r["suppressed"] == [0, 0], name)
        check(r["xp"] == [20, (40 if r["roll"] < .1 else 20)], name)
    check(results["cornered"]["cornered"] and not results["cornered"]["moved"]
          and results["retreat"]["moved"] == [2] and not results["equal"]["flag"], "撤退方向不符")
    check(results["above"]["stragglers"] == [0, 0] and results["equal"]["stragglers"] == [1, 1],
          "损失转失散的反例未覆盖")
    for i, name in enumerate(("attacker_kia", "defender_kia")):
        r = results[name]
        check(r["kia"][i] and r["xp"][i] > 0 and r["start"][i] == r["end"][i], "阵亡方错误入账")
    elastic = results["elastic"]
    check(elastic["elastic"] and elastic["inner"]["defender"] == 1 and elastic["inner"]["flag"]
          and not elastic["flag"] and not elastic["moved"] and elastic["xp"] == [40, 20]
          and elastic["suppressed"] == [0, 1], "弹性防御未触发换边")
    check(results["elastic_no_check"]["elastic"] and not results["elastic_no_check"]["inner"]["flag"]
          and results["elastic_no_check"]["xp"] == [0, 20], "弹性防御反例未触发")
    tiers = [battle_case(.05, True, xp, xp) for xp in (0, 99, 100, 199, 200, 299, 300, 399)]
    check([e["xp"] for e in tiers] == [[20, 40]]*2 + [[10, 0]]*2 + [[5, 0]]*2 + [[1, 0]]*2,
          "实算档位有变")
    check(tiers[-1]["end"] == [399, 399] and tiers[1]["end"] == [119, 139], "上限或跨档计奖有变")
    return dict(ordinary_and_special=results, boundaries=tiers)


def snapshot(dictionary):
    record, = [r for r in yml(SCENE+"units.yml") if r["id"] == 599]
    identity, = [r for r in yml(YUG+"units.yml") if r["id"] == 599]
    config = yml(SCENE+"main.yml")
    check(config["turn_seq"] == ["axis", "allies"] and config["map_name"] == "europe_10", "阵营或地图变化")
    check(record["name_brief"] == identity["name_brief"] and not record["specs"]
          and identity["type"] == "yug_inf_41", "兵种变化")
    with ZipFile(BytesIO(read(TERRAIN))) as archive:
        terrain = archive.read("terrain.npy")
    # NumPy 1.0，C 顺序单字节无符号矩阵。只解析既定头和目标格，不加载对象数据。
    check(terrain[:8] == b"\x93NUMPY\x01\x00", "地形格式变动")
    size = int.from_bytes(terrain[8:10], "little")
    check(terrain[10:10+size].strip() ==
          b"{'descr': '|u1', 'fortran_order': False, 'shape': (508, 373), }", "地形数组方向有变")
    u, v = record["uv"]
    cell = terrain[10+size+u*373+v]
    check(cell == Game.tiles["MTN"] == 22 and Game.types[identity["type"]]["movement"] == "infantry",
          "此单位不再是山地上的普通步兵")
    return dict(scenario="unternehmen_25", record=record, name=dictionary[record["name_brief"]],
                kind=identity["type"], tile=cell, phase=config["turn_seq"].index("allies"))


def state(unit):
    return dict(active=unit.act_st, suppressed=unit.sup_st, supply=unit.supply, ap=unit.ap, mp=unit.mp,
                by=unit.supplied_by, spec=[s.active for s in unit.specs.values()])


def supply_case(record, kind="yug_inf_41", terrain="MTN", supplied=True, *, xp=None,
                active=None, suppressed=None, turn=1, supply=None, spec=None, tow=False,
                branch="start", disruption=None, roll=100, dump=False):
    game = Game(phase=0 if kind.startswith("ger") else 1, turn=turn, terrain=terrain, supplied=supplied)
    game.dump = dump
    if disruption is not None:
        game.router.get_disruption = lambda _: disruption
    Game.roll100 = roll
    if tow:
        game.tow = (1,)
    specs = {} if spec is None else {1: NS(active=spec, type="probe", flags=(),
                                          _type=NS(att_idx=2, dfe_idx=2))}
    unit = UnitState(game, record["id"], kind, record["xp"] if xp is None else xp,
                     record["act_st"] if active is None else active,
                     record["sup_st"] if suppressed is None else suppressed,
                     uv=tuple(record["uv"]), supply=record["supply"] if supply is None else supply, specs=specs)
    game.units = [unit]
    before = state(unit)
    if branch == "start":
        game.set_units_data_start_turn(None)
    else:
        # 只回放行动本身，未核实其在这张地图的可用点数和投送条件。
        apply = {"hq": ("game/actions/hq_unit", "SupplyEmergency._apply"),
                 "air": ("game/actions/theater_assets", "AirSupply._apply")}[branch]
        fn(code(apply[0]), apply[1], {})(NS(_unit=unit), game)
    after = state(unit)
    check(before["active"] + before["suppressed"] == unit.tot_st, "解除压制不应产生新兵力")
    check(len(unit._loss_queue) == unit.tot_all and sum(i.active for i in unit._loss_queue) == unit.tot_act,
          "损失队列与实际可战数不符")
    return dict(kind=kind, xp=unit.xp, terrain=terrain, phase=game.phase, turn=turn, input_branch=branch,
                router_disruption=(game.router.get_disruption(unit.uv) if branch == "start" else None),
                roll=roll if disruption else None, consumed_dump=dump and not game.dump, tow=tow,
                before=before, after=after, recovered=unit.act_st-before["active"])


def supplies(sample):
    def example(**kwargs):
        return supply_case(sample["record"], **kwargs)
    trials = dict(
        p2_success=example(), p2_failure=example(supplied=False), clear=example(terrain="CLR"),
        mountain_type=example(kind="ger_geb_41", turn=2), regular=example(xp=100),
        p1_initial=example(kind="ger_inf_42"), p1_next=example(kind="ger_inf_42", turn=2),
        stored=example(supplied=False, dump=True), missed=example(disruption=20, roll=20),
        reached=example(disruption=20, roll=21), returning=example(supply=1),
        second=example(supplied=False, supply=2), short=example(supplied=False, supply=2, active=2),
        third=example(supplied=False, supply=1), specialist_first=example(supplied=False, supply=2, spec=True),
        hq=example(supply=1, branch="hq"), air=example(supply=1, branch="air"),
        mixed=example(spec=False), eligible=example(branch="hq", spec=False, supply=1),
        towed=example(branch="hq", spec=False, supply=1, tow=True),
        normal_mixed=example(terrain="CLR", spec=False))
    gains = {"p2_success": 3, "p2_failure": 0, "clear": 1, "mountain_type": 1, "regular": 1,
             "p1_initial": 0, "p1_next": 3, "stored": 3, "missed": 0, "reached": 3, "returning": 3,
             "second": -3, "short": -2, "third": -4, "specialist_first": -2,
             "hq": 3, "air": 3, "mixed": 3, "eligible": 3, "towed": 3, "normal_mixed": 1}
    check({k: v["recovered"] for k, v in trials.items()} == gains, "补给样例与结算结果不同")
    check(trials["stored"]["consumed_dump"] and trials["towed"]["after"]["spec"] == [False]
          and trials["mixed"]["after"]["spec"] == trials["eligible"]["after"]["spec"] == [True]
          and trials["specialist_first"]["after"]["spec"] == [False], "分队或应急补给分支变化")
    grid = []
    for xp in (0, 99, 100, 199, 200, 299, 300, 399):
        for kind in ("ger_inf_42", "ger_geb_41"):
            for terrain in ("CLR", "MTN"):
                for n in (0, 1, 2, 4):
                    r = example(xp=xp, kind=kind, active=2, suppressed=n, terrain=terrain, turn=2)
                    budget = (1, 2, 3, 3)[xp//100] - int(terrain == "MTN" and kind != "ger_geb_41")
                    check(r["recovered"] == (n if budget == 0 else min(n, budget)), "山地边界变化")
                    grid.append([xp, kind, terrain, n, budget, r["recovered"]])
    return dict(examples=trials, grid=grid, fields=["xp", "type", "terrain", "sup_st", "budget", "recovered"])


def calculate():
    check(sys.dont_write_bytecode and probe.require_build() == "25892462", "需 CPython 3.14 -B 和固定 Build")
    for path in PINS:
        read(path)
    bind_all()
    working, english = yml(WORK), yml(BASE+"localization/eng/tooltips.yml")
    sample = snapshot(working)
    keys = ["id_super_tooltip_sheet_items_exp_green" + s for s in ("", "_details")]
    source = {str(n): dict(key=k, en=english[k], text=working[k]) for n, k in enumerate(keys, 8344)}
    return dict(build=25892462, inputs=PINS, source=source, live_game=False, actual_save=False,
                tooltip=tooltip_examples(working), unit_snapshot=sample, xp_grid=xp_examples(), combat=battles(), supply=supplies(sample))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="只写本目录 evidence.json")
    args = parser.parse_args()
    data = calculate()
    rows = [json.loads(line) for line in (HERE / "findings.jsonl").read_text("utf8").splitlines()]
    check([r["n"] for r in rows] == [8344, 8345], "主审范围变化")
    for r in rows:
        source = data["source"][str(r["n"])]
        check(r["decision"] == "建议修改" and r["text"] != source["text"]
              and r["text"].count("\n") == source["text"].count("\n") == 2
              and r["text"].endswith("\n") and not any(c in r["text"] for c in "\r{}"),
              "建议稿格式不符")
    blob = (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    if args.record:
        OUTPUT.write_bytes(blob)
    check(OUTPUT.read_bytes() == blob, "evidence.json 与实算结果不同")
    print("XP", len(data["xp_grid"]["cases"]), "combat", sum(len(x) for x in data["combat"].values()),
          "supply", len(data["supply"]["examples"]), "grid", len(data["supply"]["grid"]),
          "SHA256", sha256(blob).hexdigest())


if __name__ == "__main__":
    main()
