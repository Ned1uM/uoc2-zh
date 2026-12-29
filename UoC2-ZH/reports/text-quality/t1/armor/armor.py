"""仅复核 #8379。隔离计算战斗预览、偏移栏键和扩展提示查词，不启动游戏。"""

import argparse
from collections import defaultdict, namedtuple
import dis
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import math
from pathlib import Path
import re
import sys
from types import SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "experience/replay.py"
HASH = "764a7927093bee00e434b054b5a517a600a8bb92bb56ace56a7cad4df0215d35"
if sha256(FIXTURE.read_bytes()).hexdigest() != HASH:
    raise ValueError("经验组公共夹具发生变化，请重审")
loader = spec_from_file_location("experience_for_armor", FIXTURE)
e = module_from_spec(loader)
loader.loader.exec_module(e)
check = e.check
SHEET = "lib/uoc2/common/sheets/combat_sheet.pyc"
PROXY = "lib/uoc2/state/proxy/game_proxy.pyc"
TOOLTIPS = "lib/uoc2/common/tooltips.pyc"
CTRL = "lib/uoc2/game_world/ctrl.pyc"
UNIT = "ger_pz_41_1"
SPEC = "ger_pzx_40_opt"
ROSTER = "_packages/dlc2/data/campaigns/barbarossa.usc/units.yml"
SCENE = "_packages/dlc2/data/campaigns/barbarossa.usc/scenarios/hgm/units.yml"
SPECIALIST = e.TYPES + "specialists/" + SPEC + ".yml"
PINS = {
    SHEET: "5ff51d1cc952bdfcfe841c671fd437bff861e930048692046dbad9c63cfbafab",
    PROXY: "ab385050ab961f0f690c3e329fc26599080e9355439bc2ecbd9a8253b479f6dd",
    ROSTER: "eceea9bc29e67af3e323a785bad115bdd1ba690d8c0e131d3d9b64a94cd1663e",
    SCENE: "c9a457147113eb37bdfcd6264dc20f022acd6fe9b24c9805a5888c12c9ef5a0b",
    SPECIALIST: "0fab7a96c3e077fca50d4c765f758898f0a5fff76242081fc83022ec118a6783",
    e.TYPES + "unit_types/" + UNIT + ".yml": "1cda159ae0494294b60d63692e326b13cbe1a5f02f8eead956396479b681d513",
}
KEY = "id_super_tooltip_sheet_items_shift_armor_denied"


def bind():
    e.PINS.update(PINS)
    e.bind_all()
    e.Game.types[UNIT] = e.yml(e.TYPES + "unit_types/" + UNIT + ".yml")
    e.Game.roll = 0.5
    battle = e.code("game/combat")
    unit = e.code("entities/unit")
    names = "active_specs specs_attack specs_defense specs_has_flag specs_number_of_flag"
    e.bind(e.UnitState, unit, names, {}, {k: (False,) for k in names.split()})
    e.bind(e.UnitState, unit, "specs_with_flags spec_armor_with_flags", {"all": all})
    e.bind(e.UnitState, unit, "conditions_combat", {})
    e.properties(e._Combat, battle, {615: "_city_ruin_chance"}, {})
    e._Combat.possible = property(e.fn(battle, "_Combat.possible", {}))
    e._Combat.combat_type = "combat"
    e._Combat.get_view_object = e.fn(battle, "_Combat.get_view_object", {}, defaults=(None,))

    def unit_view(u, game_proxy=None):
        return NS(type=u.type, faction=u.faction, act_st=u.act_st, attack=u.attack,
                  defense=u.defense, specs=list(u.specs.values()), uv=u.uv)

    e.UnitState.get_view_object = unit_view
    scope = dict(_Combat=e._Combat, tuple=tuple, defaultdict=defaultdict, float=float,
                 _CombatInfo=namedtuple("CombatInfo", "name_id params"))
    e.bind(e._Combat, battle, """add_condition add_info add_info_value add_info_shifts
           add_combat_standard_info add_rearguard_info _dfe_entrenchment_removal""",
           scope, {"add_condition": ((),), "add_info": ((),)})
    for name, defaults in (("elastic_defense_combat", (None,)), ("_gen_combat_possible", ()),
                           ("_gen_combat_conditions", ()), ("_add_to_sum", ()), ("combat_set_info", ()),
                           ("combat_possible", (None, None)), ("_gen_combat_odds", ()),
                           ("combat_odds", (None, None, False))):
        scope[name] = e.fn(battle, name, scope, defaults=defaults)
    class GameProxy:
        pass

    e.bind(GameProxy, e.probe.read_code(e.read(PROXY)), "combat_odds _combat_odds", scope)
    return GameProxy


class StopAtLossDisplay(Exception):
    pass


class NullDrawing:
    """绘制、字体、尺寸全为内存占位。原函数自行分配左右栏空位并组装 item 键。"""
    ops = ()
    titlebar_color = explosion_gradient = emboss_rgba = ()
    colors = {"axis": None, "allies": None}
    justify = "left"

    def __init__(self, *args, **kw):
        self.justify = kw.get("justify", "left")

    def __getattr__(self, name):
        return self

    def __call__(self, *args, **kw):
        return self

    def get_width(self):
        return 1


def sheet_items(combat):
    def stop(*args, **kwargs):
        raise StopAtLossDisplay

    draw = NullDrawing()
    ui = NS(settings=NS(ui=NS(scale=100), gameplay=NS(show_odds_on_combat_sheet=False)),
            constants=NS(asset=NS(scale=1)), scratch=draw)
    scope = dict(cairo=draw, app=ui, SHEET=draw, UNIT_SHEET=draw, COMBAT_SHEET=draw,
                 scale_int=lambda *a: 1, scale_tuple_int=lambda *a: (1, 1),
                 pi=math.pi, paint_surface=draw, paint_text=draw, SheetItemInfo=draw, R=NullDrawing,
                 rounded_rect=draw, separator_h=draw, Row=NullDrawing, str=str,
                 TERRAIN_SHIFTS=dict(FOR="forest", SWP="swamp", HIL="hills", MTN="mountain",
                                     BOC="bocage", TUN="bog", CTY="city", DUN="dunes"),
                 WEATHER_SHIFTS=dict(mud="mud", snow="snow"), LossDisplay=stop)
    render = e.fn(e.probe.read_code(e.read(SHEET)), "_render_combat_sheet", scope)
    try:
        render(combat, (250, 350))
    except StopAtLossDisplay:
        return [k for k in ui.sheet_items if k.startswith("shift_")]
    raise ValueError("未到达偏移项之后的损失栏")


class StopAtDetails(Exception):
    pass


def lookup(item, enabled):
    """从原版控件名表开始，调用提示事件处理与两级分发，截取 super_text 的真实查词键。"""
    root = e.probe.read_code(e.read(TOOLTIPS))
    names = {i.positions.lineno: i.argval for i in dis.get_instructions(root)
             if i.opname == "LOAD_CONST" and isinstance(i.argval, tuple)}
    check("shift_armor_denied" in names[27] and "attack" in names[17], "控件入口变化")
    text = NS(text=None)
    ui = NS(settings=NS(gameplay=NS(show_super_tooltips=enabled)), locale=NS(get=lambda key: key))

    def stop(*args):
        raise StopAtDetails

    def editor(name):
        check(name == "tooltip_sheet.yml", "提示模板变化")
        return NS(find=lambda **kw: text if kw["name"] == "super_text" else None)

    scope = dict(app=ui, UNIT_SHEET_ITEMS=names[17], COMBAT_SHEET_ITEMS=names[27],
                 LEGEND_SHEET_ITEMS=(), YAMLEdit=editor, _details_node=stop)
    scope["sheet_super_tooltip"] = e.fn(root, "sheet_super_tooltip", scope)
    scope["combat_sheet_super_tooltip"] = e.fn(root, "combat_sheet_super_tooltip", scope, defaults=(None,))
    event = e.fn(e.probe.read_code(e.read(CTRL)), "GameWorldCtrl.slot_tooltip_sheet_items", scope)
    try:
        event(NS(), "tooltip.sheet_items." + item)
    except StopAtDetails:
        pass
    return text.text


def case(native, *, edge=0, road=False, spec=None, counter=False, ground="CLR", fort=None,
         attacker=UNIT, defender="us_inf_42", a=6, d=5, xp=200, dxp=100, weather="dry", ruins=False):
    inputs = dict(locals())
    del inputs["native"]
    g = e.Game(terrain=ground)
    g.terrain_types = g.vector_map.terrain_types
    g.vector_map.river_type_between = lambda _: edge
    g.vector_map.get_traffic_between = lambda _: 2 if road else 0
    g.weather.item = lambda _: weather
    g.get_fort_description = lambda _: fort
    g.is_city_in_ruins = lambda _: ruins
    g.elastic = counter
    specs = {}
    if spec is not None:
        config = e.yml(SPECIALIST)
        specs[0] = NS(**config, _type=NS(**config), type=SPEC, active=spec,
                      has_flag=lambda name: name in config["flags"])
    att = e.UnitState(g, 1, attacker, xp, a, specs=specs)
    dfe = e.UnitState(g, 2, defender, dxp, d)
    att.type, dfe.type = attacker, defender
    att.mp, dfe.mp = att._type.move, dfe._type.move
    if counter:
        check(dfe.can_make_elastic_defense(), "反击单位未通过弹性防御前置条件")
    # 预估采用原版代理的 with_info=True 分支。反击选择和换向由原生函数完成。
    g.get_unit = {att.id: att, dfe.id: dfe}.get
    proxy = native()
    proxy._game = g
    result = proxy.combat_odds(att.id, dfe.id, att_uv=None)
    if not result.possible:
        return dict(input=inputs, possible=False, conditions=[c.name_id for c in result.conditions],
                    items=sheet_items(result))
    out = dict(input=inputs, possible=True, counterattack=result.counterattack,
               armor_shifts=result.armor_shifts, armor_float=result.armor_shift_f,
               displayed=result.armor_shift, combat_shifts=result.combat_shifts,
               odds=result.odds, raw_odds=result.raw_odds)
    # 同组输入进原生行动的战斗计算，不执行应用战损、移动、经验等动作。
    action = e.Combat()
    action.att, action.dfe = att, dfe
    action._check_changed_attacks()
    resolved = action.run_combat()
    out["action_counterattack"] = action._elastic_defense
    out["action_armor"] = resolved.armor_shift
    check(action._elastic_defense == result.counterattack and resolved.armor_shifts == result.armor_shifts
          and resolved.armor_shift == result.armor_shift, "预估与行动选择或偏移不同")
    out["items"] = sheet_items(result)
    out["keys"] = [lookup(k, True) for k in out["items"] if k.startswith("shift_armor")]
    return out


def calculate():
    check(sys.version_info[:2] == (3, 14), "要求 Python 3.14")
    manifest = (e.GAME.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    check(re.search(r'"buildid"\s+"25892462"', manifest), "需要原版 Build 25892462")
    native = bind()
    roster, = [u for u in e.yml(ROSTER) if u["id"] == 84]
    unit, = [u for u in e.yml(SCENE) if u["id"] == 84]
    check((roster["type"], unit["act_st"], unit["xp"]) == (UNIT, 6, 200) and
          unit["specs"] == [dict(active=True, captured=False, idx=0, type=SPEC)], "关卡编成变化")
    check(e.yml(SPECIALIST)["flags"] == ["lci"] and e.yml(SPECIALIST)["armor"] == 2, "分队变化")
    check(b"name: super_text" in e.read(e.BASE + "config/ui/yml/tooltip_sheet.yml"), "提示模板变化")
    check(KEY in e.yml(e.BASE + "localization/eng/tooltips.yml") and KEY in e.yml(e.WORK), "词条缺失")
    enabled = lookup("shift_armor_denied", True)
    disabled = lookup("shift_armor_denied", False)
    check(enabled == KEY and disabled is None, "显示开关或查词路径变化")
    rows = {}

    def test(label, displayed, *, elastic=False, **inputs):
        row = case(native, **inputs)
        rows[label] = row
        if displayed is None:
            check(not row["possible"] and not row["items"], label)
        else:
            expected = [KEY if displayed == 0 else KEY.removesuffix("_denied")] if row["armor_shifts"] else []
            check(row["displayed"] == displayed and row["counterattack"] == elastic
                  and row["keys"] == expected, label)
        return row

    for name, edge in (("minor", 1), ("ridge", 5), ("escarpment", 6)):
        inp = dict(edge=edge, road=edge == 6)
        for mode, spec in (("ordinary", None), ("suppressed", False), ("active", True)):
            row = test(name + "_" + mode, 2 if spec else 0, spec=spec, **inp)
            check(row["armor_shifts"].get("lci_armor", 0) == (2 if spec else 0), name)
        for mode, shift, attack in (("advantage", -1, dict(attacker="ger_inf_42")),
                                    ("balanced", 0, dict(a=5, d=6, xp=100))):
            row = test(name + "_counter_" + mode, shift, counter=True, elastic=True,
                       defender="us_arm_42", **attack, **inp)
            check("denied" not in row["armor_shifts"], "反击中出现格边抵消")
    test("escarpment_chose_normal", 0, counter=True, edge=6, road=True, defender="us_arm_42", a=5, d=6)
    test("escarpment_no_link", None, edge=6)
    test("major_regular_blocked", None, edge=2, spec=True)
    test("minor_active_outmatched", 0, edge=1, spec=True, defender="us_arm_42")
    test("minor_active_forest", 0, edge=1, spec=True, ground="FOR")
    test("minor_active_intact", 0, edge=1, spec=True, fort="intact")
    test("flat_balanced", 0, defender="us_arm_42", a=5, d=6)
    rounded = test("flat_rounded", 0, defender="us_arm_42", a=4, d=4, xp=100)
    check(math.isclose(rounded["odds"] - rounded["raw_odds"], 0.4), "胜算未采用未取整的装甲净值")
    test("flat_no_entry", 0, attacker="ger_inf_42")
    test("flat_advantage", 4)
    for ground in ("MTN", "CTY", "FOR", "TUN", "DUN", "SWP"):
        test("terrain_" + ground, 0, ground=ground)
    test("terrain_ruins", 0, ground="CTY", ruins=True)
    test("terrain_frozen", 4, ground="SWP", weather="snow")
    return dict(build=25892462, n=8379, fixture_sha256=HASH, additional_pins=PINS,
                lookup_enabled=enabled, lookup_disabled=disabled,
                formation=dict(unit=roster["type"], id=unit["id"], strength=unit["act_st"],
                               xp=unit["xp"], active_specialist=unit["specs"][0]["type"]),
                cases=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="只写本目录 armor.json")
    args = parser.parse_args()
    result = calculate()
    data = (json.dumps(result, indent=2, ensure_ascii=False) + "\n").encode("utf8")
    path = HERE / "armor.json"
    if args.record:
        path.write_bytes(data)
    check(path.read_bytes() == data, "armor.json 与复算不一致")
    cases = list(result["cases"].values())
    print(f"#8379 共 {len(cases)} 组，成功查到本键 {sum(KEY in c.get('keys', []) for c in cases)} 组，"
          f"不可交战 {sum(not c['possible'] for c in cases)} 组。SHA-256 {sha256(data).hexdigest()}")


if __name__ == "__main__":
    main()
