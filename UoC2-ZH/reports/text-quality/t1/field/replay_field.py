"""T1 教程五条条件的独立旁证。只复核给定局面，不判断任务达成。"""
import argparse
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
from io import BytesIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
spec = spec_from_file_location("experience_fixture", HERE.parent / "experience/replay.py")
e = module_from_spec(spec)
spec.loader.exec_module(e)
check = e.check
ROOT = e.GAME / "_packages/base"
FILES = {
    "config/tutorials/tutorial_8.yml": "0457e4cd4f0aff454890f5287b7941a5411eead8627beb120a95371a87c8ba4b",
    "config/tutorials/tutorial_91.yml": "fbb945e32cf5d23d6ba9fee812bdce928e914ca5c88c84a9940977f2cc366fbc",
    "data/scenarios/tutorial_8.usc/units.yml": "04d95ed388c3f58770018a79c54cd93a94c0d1c8042697248a11be48ca5b956a",
    "data/scenarios/tutorial_8.usc/scenarios/tutorial_8/units.yml": "749748770fc6edf5664686c4c91d2c68f6772a66849ae4cbaaea250988d22b52",
    "data/scenarios/tutorial_8.usc/scenarios/tutorial_8/main.yml": "b8d7f92cd97f1d4e8870a13fb3c5d954821ad41be3cdc6718a0aba325d3b9427",
    "data/scenarios/tutorial_91.usc/units.yml": "04d95ed388c3f58770018a79c54cd93a94c0d1c8042697248a11be48ca5b956a",
    "data/scenarios/tutorial_91.usc/scenarios/tutorial_91/units.yml": "b161718b276849e7195adf0a3a28ea88f344abc6c022b9c754d982b2337f4884",
    "data/scenarios/tutorial_91.usc/scenarios/tutorial_91/main.yml": "90c6f11611848db3bdc0bc8691ad58b92c5c8ebf9ad7b48b19c56f63257ec92f",
    "data/entity_types/specialists/us_recon_42.yml": "66751578e62367740d402f6a65925f855dc099c4a9250436d7d155ba0e4ba3cf",
    "data/entity_types/specialists/us_towed_arty_42.yml": "971f3765ceac7126a50a9c776dff7a74ac8bc3c39ffb4da57273f68cf39f4819",
    "data/entity_types/specialists/us_eng_42.yml": "50fecce024a9d7b001a4c78e9a2830e3992917079cfb15aa6e6bb96e75d4a90f",
    "data/entity_types/specialists/us_armx_42.yml": "56a7b9acadd44cca3410054e04845168e76ed1c2429db940b475ee1ec86c0a4d",
    "data/maps/louisiana/game_data/terrain.npz": "5e0920e04767fad27c629ec301a0ea6e6ec3cd2380c2d0d3bad61b791f5f5999",
    "data/maps/louisiana/game_data/rivers.npz": "e0253a6adad80d215735903c749af698fb3d86ac2430487c24f88e9ab83d15ba"
}


def read(path):
    raw = (ROOT / path).read_bytes()
    check(sha256(raw).hexdigest() == FILES[path], path)
    return raw


def yml(path):
    return e.yaml.load(read(path), Loader=e.yaml.CSafeLoader)


class _SetPieceAttack(e._Combat):
    combat_type = "set_piece_attack"


def bind():
    e.bind_all()
    unit, game, battle, move = (e.code(n) for n in ("entities/unit", "game/game", "game/combat",
                                                     "game/actions/move"))
    scope = dict(set=set, enumerate=enumerate, reversed=reversed, all=all,
                 random=lambda: e.Game.roll, exp_green=0)
    for name in ("active_specs", "specs_has_flag", "specs_number_of_flag", "specs_attack", "specs_defense"):
        setattr(e.UnitState, name, e.fn(unit, "UnitState."+name, scope, defaults=(False,)))
    e.UnitState.specs_with_flags = e.fn(unit, "UnitState.specs_with_flags", scope)
    e.UnitState.specs_with_flags.__kwdefaults__ = {"towed": False}
    e.bind(e.Game, game, "find_zocs unit_deactivate_specs unit_set_towed",
           scope, {"unit_deactivate_specs": (False, False)})
    e.Game.impassable_hexside = e.fn(e.code("gamelike/gamelike"), "Gamelike.impassable_hexside", scope)
    e.Game.get_unit = lambda self, uid: next((u for u in self.units if u.id == uid), None)
    e.Game.use_unit_motor_pool = e.Game.noop
    scope["_roll"] = e.fn(battle, "_roll", scope)
    e._Combat.roll = e.fn(battle, "_Combat.roll", scope, defaults=(1,))
    e.bind(_SetPieceAttack, battle, """_get_att_killed _set_att_suppression_k0 _get_dfe_killed
           _get_dfe_suppressed _dfe_entrenchment_removal _add_additional_shifts""", scope)
    e.properties(_SetPieceAttack, battle, {1256: "_city_ruin_chance"}, scope)
    return (e.fn(move, "Move._check_move_action", scope, defaults=(None, None, False, None, True)),
            e.fn(move, "Move._apply_unit_move", scope))


def soldier(game, tutorial, uid):
    doc = f"data/scenarios/tutorial_{tutorial}.usc/"
    path = doc + f"scenarios/tutorial_{tutorial}/"
    scene = yml(path+"main.yml")
    check(scene["turn_seq"] == ["allies", "axis"] and scene["map_name"] == "louisiana", "地图或阵营变化")
    record, = [r for r in yml(path+"units.yml") if r["id"] == uid]
    ref, = [r for r in yml(doc+"units.yml") if r["id"] == uid]
    specs = {}
    for item in record["specs"]:
        raw = NS(**yml("data/entity_types/specialists/"+item["type"]+".yml"))
        specs[item["idx"]] = NS(**item, _type=raw, flags=raw.flags, armor=raw.armor, artillery=raw.artillery,
                                has_flag=lambda flag, s=raw: flag in s.flags)
    u = e.UnitState(game, uid, ref["type"], record["xp"], record["act_st"], record["sup_st"],
                    uv=tuple(record["uv"]), supply=record["supply"], specs=specs)
    u.entr, u.hq_id = record["entr"], record["hq_id"]
    return u


def game_for(terrain="CLR"):
    g = e.Game(phase=0, turn=1, terrain=terrain)
    g.phasing_faction = "allies"
    g.get_faction_phase = ("allies", "axis").index
    g.is_city_in_ruins = g.no
    return g


def set_piece():
    # 两个端点及其余相邻索引均无河流，城市读实际地形表。
    def data(name, entry):
        with ZipFile(BytesIO(read("data/maps/louisiana/game_data/"+name+".npz"))) as archive:
            raw = archive.read(entry+".npy")
        check(raw.startswith(b"\x93NUMPY\x01\x00") and b"'descr': '|u1'" in raw[:128]
              and b"'fortran_order': False" in raw[:128] and b"'shape': (80, 69" in raw[:128], "地图格式变化")
        return raw[10+int.from_bytes(raw[8:10],"little"):]
    terrain = data("terrain", "terrain")
    rivers = data("rivers", "river_types")
    game = game_for("CTY")
    attack, defend = (soldier(game, 91, uid) for uid in (5, 12))
    check((attack.uv, defend.uv) == ((36, 42), (35, 41)) and defend.entr == 1 and
          terrain[35*69+41] == game.tiles["CTY"] and not any(rivers[(u*69+v)*3+k]
          for u in (35, 36) for v in (41, 42) for k in range(3)), "教程指向变化")
    observed = []
    for roll in (0, .999999):
        e.Game.roll = roll
        c = _SetPieceAttack(attack, defend)
        c.run(random=True)
        index = c.in_odds_index(c.odds)
        p = game._constants.set_piece_attack_dfe_entr_table[index]
        observed.append(dict(roll=roll, attack=c.att_total, defense=c.dfe_total, odds=c.odds, index=index,
                             shifts=c.combat_shifts, terrain=c.terrain_shifts, engineers=c._engineers,
                             probability=p, reduction=c.dfe_entr_remove))
        check(p == 1 and c.dfe_entr_remove == 1, "本页预备攻击不再保证降低堑壕")
    bounds = []
    for odds in (-3., -2., -1., 0., 1.):
        c.odds = odds
        e.Game.roll = .999999
        bounds.append([odds, game._constants.set_piece_attack_dfe_entr_table[c.in_odds_index(odds)],
                       c._dfe_entrenchment_removal(0)])
    check([v[-1] for v in bounds] == [0, 0, 0, 1, 1], "堑壕等级概率边界变化")
    return dict(tutorial=observed, odds_probability_reduction=bounds)


def zocs():
    game = game_for()
    enemy = soldier(game, 8, 12)
    check(enemy.uv == (50, 46) and enemy.act_st == 2, "箭头单位变动")
    # 造一个确实能被非虚弱单位覆盖的空邻格，只改变兵力、撤退标记和配属状态。
    game.non_phasing_units = lambda: [enemy]
    game.positionable_neighbours = lambda uv: [(51, 46)]
    game.get_uv_owner = lambda uv: 1
    game.has_unit_at = game.vector_map.is_river_or_impassable_between_ns = game.no
    game.get_unit_phase = lambda u: game.get_faction_phase(u.faction)
    results = []
    for active, retreated, spec in ((2, 0, False), (2, 0, True), (3, 0, False), (3, 1, False), (4, 2, False)):
        enemy.act_st, enemy.retreated = active, retreated
        enemy.specs = {0: NS(active=True)} if spec else {}
        game.find_zocs()
        check(enemy.weak == (active <= 2 or retreated > 0) and bool(game.zoc) != enemy.weak,
              "虚弱与控制区反例变化")
        results.append(dict(ordinary=active, total=enemy.tot_act, retreated=retreated,
                            weak=enemy.weak, exerts_zoc=bool(game.zoc)))
    return results


def recon(check_move):
    # 到原生 _get_uvs_ownership_change 入口即停止。不执行领土结算，不扩展到胜负或任务。
    class Stop(Exception):
        pass
    game = game_for()
    u = soldier(game, 8, 6)
    game.positionable_neighbours_uvts = lambda uv: [(i, i) for i in range(6)]
    game._get_entity_faction_at = lambda x, **kw: "axis" if x == 1 else None
    game.vector_map.river_type_between_no_wadi = lambda edge: {2: 4, 4: 1, 5: 1}.get(edge, 0)
    game.bridge_between = lambda edge: edge == 5
    game.zoc = {3}
    targets = []
    def stop(g, uv, **kw):
        targets.append(sorted(uv))
        raise Stop
    # 路线上首格 -2、终点 -1。邻格序号 0 空，1 被占，2 封闭，3 敌控，4 无桥，5 有桥。
    for supply, active, switch in ((3, True, True), (3, False, True), (3, True, False), (0, True, True)):
        u.supply, u.specs[0].active = supply, active
        move = NS(_unit=u, route=[-3, -2, -1], _possible_intel_markers=[],
                  _intels_around=lambda g, x: [], _get_uvs_ownership_change=stop)
        try:
            check_move(move, game, "move", use_recon=switch)
        except Stop:
            pass
    check(targets == [[-2, -1, 0, 5], [-2, -1], [-2, -1], [-1]], "侦察直接候选变化")
    return targets


def move_and_defend(apply_move, supply=3, active=True, *, remove=False):
    game = game_for()
    u = soldier(game, 91, 3)
    artillery = u.specs[1]
    u.supply, artillery.active = supply, active
    game.units = [u]
    u.set_loss_queue()
    order = lambda: [i.spec_index for i in u._loss_queue]
    initial = order()
    move = NS(_unit=u, unit_id=u.id, _new_mp=2, _new_ap=3, _removed_supply_abandoned=False,
              route=[u.uv, (41, 46)])
    apply_move(move, game)
    tracked = list(game.tow_sup)
    during = order()
    check(not artillery.active, "炮兵移动后仍可用")
    defense_before = u.specs_defense()
    if remove:
        del u.specs[1]
    game.phase, game.phasing_faction = 1, "axis"
    # 此处仅测我方已行动单位在对方开始时的恢复。清除和 ZOC 的副作用与上节分开。
    game.find_zocs = game.noop
    game.set_units_data_start_turn(None)
    defense_after = u.specs_defense()
    check(artillery.active == (supply == 3 and active and not remove), "牵引式火炮恢复条件变化")
    return dict(supply=supply, initially_active=active, removed=remove, tracked=tracked,
                attack_order=initial, after_move=during, defense_order=order(),
                reactivated=artillery.active, defense=[defense_before, defense_after])


def first_loss(apply_move, defense=False, move=False, eng_active=True):
    game = game_for()
    u = soldier(game, 91, 3)
    u.specs[0].active = eng_active
    if defense:
        game.phasing_faction = "axis"
    u.set_loss_queue()
    if move:
        apply_move(NS(_unit=u, unit_id=u.id, _new_mp=2, _new_ap=3, _removed_supply_abandoned=False,
                      route=[u.uv, (41, 46)]), game)
    order = [i.spec_index for i in u._loss_queue]
    u.apply_losses(1, 0)
    check((0 not in u.specs) == (eng_active and not defense), "工兵首损反例变化")
    return dict(defense=defense, move=move, engineers_active=eng_active, order=order,
                engineers_lost=0 not in u.specs, remaining=u.tot_st)


def run():
    check(sys.dont_write_bytecode and e.probe.require_build() == "25892462", "运行环境变化")
    for key in FILES:
        read(key)
    pages = {n: {k: p for p in yml(f"config/tutorials/tutorial_{n}.yml")[0]["turn_1"]
                  for k in p if k.startswith("page_")} for n in (8, 91)}
    check(pages[8]["page_11"]["select_unit"] == 6 and pages[8]["page_12"]["point_to_uv"] == [50, 46]
          and pages[91]["page_14"]["select_unit"] == 5 and pages[91]["page_16"]["point_to_unit"] == 12
          and pages[91]["page_17"]["select_unit"] == 3 and pages[91]["page_20"]["select_unit"] == 8,
          "教程指向变化")
    check_move, apply_move = bind()
    return {"build": 25892462, "scope": "tutorial_8, tutorial_91", "live_game": False, "input_sha256": FILES,
            "experience_replay_sha256": sha256(Path(e.__file__).read_bytes()).hexdigest(),
            "9542": recon(check_move), "9545": zocs(), "9592": set_piece(),
            "9596": [move_and_defend(apply_move, n) for n in (3, 2, 1, 0)]
                    + [move_and_defend(apply_move, active=False), move_and_defend(apply_move, remove=True)],
            "9630": [first_loss(apply_move, **opts) for opts in
                     ({}, {"move": True}, {"defense": True}, {"eng_active": False})]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    out = HERE / "field.json"
    raw = (json.dumps(run(), indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    if parser.parse_args().record:
        out.write_bytes(raw)
    check(out.read_bytes() == raw, "教程证据与复算不一致")
    print("field.json", sha256(raw).hexdigest())
