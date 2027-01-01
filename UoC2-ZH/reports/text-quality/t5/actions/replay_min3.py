"""回放《巴伐利亚州之战》实际格边上的三点移动力分支。"""

import argparse
import ast
import dis
from importlib.util import MAGIC_NUMBER
import json
import marshal
from pathlib import Path
from random import Random
import re
from types import CellType, CodeType, FunctionType, SimpleNamespace as NS
from zipfile import ZipFile

from audit_actions import need, yaml

GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")


def nodes(node):
    yield node
    for child in node.co_consts:
        if isinstance(child, CodeType):
            yield from nodes(child)


def code(game, name):
    raw = (game / "lib" / name).read_bytes()
    need(raw[:4] == MAGIC_NUMBER, f"{name} 需要匹配 CPython 3.14")
    return {part.co_qualname: part for part in nodes(marshal.loads(raw[16:]))}


def raster(path, name):
    with ZipFile(path) as archive:
        raw = archive.read(name + ".npy")
    need(raw.startswith(b"\x93NUMPY\x01\x00"), f"{name} 不再为 NPY v1")
    offset = 10 + int.from_bytes(raw[8:10], "little")
    header = ast.literal_eval(raw[10:offset].decode("ascii"))
    need(header["descr"] == "|u1" and not header["fortran_order"], f"{name} 位宽或存储顺序变化")

    def at(coords):
        idx = 0
        for limit, value in zip(header["shape"], coords, strict=True):
            need(0 <= value < limit, f"{name} 坐标超界")
            idx = idx * limit + value
        return raw[offset + idx]

    return header["shape"], at


def relation(game, start, end):
    codes = code(game, "tools/map/hexmap.pyc")
    labels = {113: "_mv_jmptbl_odd", 114: "_mv_jmptbl_even", 208: "odd_uvdir_jumptable", 216: "even_uvdir_jumptable"}
    method = codes["HexMap"]
    geometry = type("HexMap", (), {
        labels[op.positions.lineno]: op.argval for op in dis.get_instructions(method)
        if op.positions.lineno in labels and op.opname == "LOAD_CONST"
    })
    geometry.hex_neighbours = classmethod(FunctionType(codes["HexMap.hex_neighbours"], {}))
    scope = {"HexMap": geometry}
    geometry.hex_side_to_uvt = staticmethod(FunctionType(codes["HexMap.hex_side_to_uvt"], scope))
    return FunctionType(codes["HexMap.neighbours_to_uvt"], scope)(start, end)


def point_weather(game, shape, point, hint, seed, ground):
    class Result:
        def fill(self, value):
            self.value = value

        def __setitem__(self, ranges, value):
            if all(interval.start <= coordinate < interval.stop
                   for interval, coordinate in zip(ranges, point, strict=True)):
                self.value = value

    codes = code(game, "tools/map/processing/weather_engine.pyc")
    result = Result()
    instance = NS(vector_map=NS(hexmap=NS(size=shape)), _set_desert=lambda output: None)
    # 原生 _set_desert:72–73 只对 ground 编码 2、4 回写干燥。
    FunctionType(codes["WeatherEngine.generate"], {
        "random": Random(seed), "W_DRY": "dry", "W_MUD": "mud", "W_SNOW": "snow",
    })(instance, hint, result)
    return "dry" if ground in (2, 4) else result.value


def replay(game):
    acf = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    need(re.search(r'"buildid"\s+"25892462"', acf), "原版 Build 变化")
    def read(file):
        return yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader)

    base = game / "_packages/base"
    campaign = base / "data/campaigns/west.usc"
    scene = campaign / "scenarios/battle_for_bavaria"
    cfg = read(scene / "main.yml")
    start, dst = (171, 197), (172, 197)
    force, = read(scene / "stragglers.yml")
    need((tuple(force["uv"]), force["st"], force["faction"]) == (dst, 3, "axis"), "原始失散官兵变化")
    units = {unit["id"]: unit for unit in read(scene / "units.yml")}
    need(tuple(units[371]["uv"]) == start and tuple(units[301]["uv"]) == (170, 195), "起始友军部署有变")
    need(all(tuple(unit["uv"]) != dst for unit in units.values()), "目标格另有敌单位")
    template, = (item for item in read(campaign / "units.yml") if item["id"] == 301)
    kind = read(base / "data/entity_types/unit_types" / (template["type"] + ".yml"))
    need(kind["faction"] == "allies" and kind["movement"] == "mobile", "法军移动类别变化")

    map_dir = base / "data/maps" / cfg["map_name"] / "game_data"
    shape, terrain = raster(map_dir / "terrain.npz", "terrain")
    _, own_at = raster(scene / "own.npz", "own")
    _, ground_at = raster(map_dir / "ground.npz", "ground")
    edge = relation(game, start, dst)
    _, road_at = raster(map_dir / "roads.npz", "roads_type")
    _, rail_at = raster(map_dir / "rail.npz", "rail_type")
    _, river_at = raster(map_dir / "rivers.npz", "river_types")
    need((road_at(edge), rail_at(edge), river_at(edge)) == (0, 0, 0), "最后一步有路、铁路或河流")
    need((terrain(dst), own_at(start), own_at(dst)) == (11, 0, 1), "目标格地形或控制方有变")
    need(cfg["weather_hint"] == "snow" and cfg["turn_seq"] == ["allies", "axis"], "天气提示或回合顺序有变")

    rule = read(base / "config/terrain/t_FOR.yml")["movement"]
    penalty = FunctionType(code(game, "tools/map/terrain_types.pyc")["_pen_val"], {})
    weather_for = {
        seed: point_weather(game, shape, dst, cfg["weather_hint"], seed, ground_at(dst))
        for seed in (1, 57)
    }
    need(weather_for == {1: "snow", 57: "dry"}, "固定随机输入时目标格天气有变")
    mountain, = (item for item in read(campaign / "units.yml") if item["id"] == 371)
    mtn_type = read(base / "data/entity_types/unit_types" / (mountain["type"] + ".yml"))
    need(mtn_type["movement"] == "mountain", "起始山地单位配置有变")

    gamecode = code(game, "uoc2/state/gamelike/gamelike.pyc")
    blocked = FunctionType(gamecode["Gamelike.are_stragglers_blocking"], {"max_stragglers": 3})
    hqs_phase = FunctionType(gamecode["Gamelike.get_hqs_phase"], {})
    need(blocked(NS(get_stragglers_num_steps=lambda _: force["st"]), dst), "失散官兵阈值条件不满足")
    block_faction = FunctionType(
        code(game, "uoc2/state/game/game.pyc")["Game.get_blocking_stragglers_faction"], {},
    )
    routes = code(game, "uoc2/state/game/router_units.pyc")
    route = routes["unit_move_cost.<locals>.cost"]
    overlay = FunctionType(
        code(game, "uoc2/state/proxy/game_proxy.pyc")["GameProxy.get_movement_view_data"],
        {"_MovementViewData": lambda *properties: properties},
    )
    def assess(weather, baseline, visible, count, *, hq=None, traffic=0, weak=False, unit_at=False, intel=False):
        fog = lambda uv: not visible
        model = NS(
            phase=0, fow=[NS(item=fog)], has_hq_at=lambda uv: uv == dst and hq is not None,
            has_unit_at=lambda uv: uv == dst and unit_at, get_visible_zocs=set,
            stragglermap={dst: [force["id"]]} if count else {}, stragglers={force["id"]: NS(**force)},
            get_stragglers_num_steps=lambda uv: count if uv == dst else 0,
            turn_seq=cfg["turn_seq"],
            hqs={1: NS(uv=dst, faction=cfg["turn_seq"][hq])} if hq is not None else {},
            intel_positions={dst} if intel else set(),
        )
        model.get_hqs_phase = lambda phase: hqs_phase(model, phase)
        model.are_stragglers_blocking = lambda uv: blocked(model, uv)
        model.get_blocking_stragglers_faction = lambda uv: block_faction(model, uv)
        env = dict(
            T_ALP=23, t_alp_mtn=(22, 23), fow=fog, game=model, get_traffic_between=lambda _: traffic,
            movement=lambda _: baseline, no_hq_on=None, no_straggglers_on=None,
            own=lambda uv: hq if uv == dst and hq is not None else own_at(uv),
            river_type_between=river_at, terrain_item=terrain, to_uvt=lambda *_: edge,
            unit_weak=weak, weather_item=lambda uv: weather, zocs=set(),
        )
        run = FunctionType(route, {"W_MUD": "mud", "W_SNOW": "snow"},
                           closure=tuple(CellType(env[key]) for key in route.co_freevars))
        result = run(start, dst)
        icon = overlay(NS(_gamelike=model)).get(dst)
        return {"movement": result[0] if result is not None else None, "min_3": bool(icon and icon[1]),
                "known_empty": bool(icon and icon[2])}

    cases = [
        (1, kind, True, 3), (1, kind, True, 2), (1, kind, True, 0), (1, kind, False, 3),
        (57, mtn_type, True, 3), (57, mtn_type, True, 2), (57, mtn_type, False, 3),
    ]
    records = []
    for seed, profile, visible, count in cases:
        weather = weather_for[seed]
        base_cost = rule[profile["movement"]]
        baseline = base_cost if weather == "dry" else penalty(base_cost, rule["penalty_" + weather])
        records.append({"seed": seed, "weather": weather, "movement_type": profile["movement"],
                        "visible": visible, "count": count, **assess(weather, baseline, visible, count)})

    controls = [
        ("空格", 2, True, {}, 2, False),
        ("敌司令部", 2, True, {"hq": 1}, 3, True),
        ("友方司令部", 2, True, {"hq": 0}, 2, False),
        ("敌司令部与单位同格", 2, True, {"hq": 1, "unit_at": True}, 3, False),
        ("迷雾中的未驻军敌司令部", 2, False, {"hq": 1}, 3, True),
        ("迷雾中无情报且有驻军的敌司令部", 2, False, {"hq": 1, "unit_at": True}, 3, True),
        ("迷雾中情报标为空但存在敌司令部的驻军格", 2, False, {"hq": 1, "intel": True, "unit_at": True}, 3, False),
        ("迷雾中确认无敌军且无特殊对象", 2, False, {"intel": True}, 2, False),
        ("虚弱单位面对敌司令部", 2, True, {"hq": 1, "weak": True}, None, True),
        ("普通道路", 2, True, {"traffic": 3}, 1, False),
        ("道路经过敌司令部", 2, True, {"traffic": 3, "hq": 1}, 3, True),
        ("铁路经过敌司令部", 2, True, {"traffic": 1, "hq": 1}, 3, True),
        ("不可通行的敌司令部格", None, True, {"hq": 1}, None, True),
        ("普通耗费4的敌司令部格", 4, True, {"hq": 1}, 3, True),
    ]
    contrasted = []
    for label, baseline, visible, params, movement, marked in controls:
        result = assess("dry", baseline, visible, 0, **params)
        need((result["movement"], result["min_3"]) == (movement, marked), f"{label} 回放变化：{result}")
        contrasted.append({"input": label, "baseline": baseline, **result})
    expected = [("A", True), ("A", False), ("A", False), ("A", False), (3, True), (2, False), (2, False)]
    need([(item["movement"], item["min_3"]) for item in records] == expected, "移动费用或图例回放有变")

    attrs = dict(position=start, mp=kind["move"], xp=0, distance=0, route_length=0, traffic_length=0,
                 num_prisoners=0)
    move = FunctionType(routes["UnitNode.make_a_move"], {"UnitNode": lambda *args, **kw: (args, kw)})
    full = move(NS(is_full=True, **attrs), ("A", False, 0, 3), dst)
    used = move(NS(is_full=False, **attrs), ("A", False, 0, 3), dst)
    need(full[0][2] == 0 and full[1]["is_end_position"] and used is None, "特殊 A 移动耗费变动")
    return {"scene": "battle_for_bavaria", "source": start, "destination": dst, "armored_unit": 301,
            "armored_start": units[301]["uv"], "armored_positioning_assumed": True, "mountain_unit": 371,
            "edge": edge, "records": records, "synthetic_controls": contrasted,
            "A_at_full_movement": {"remaining": full[0][2], "can_continue": not full[1]["is_end_position"]},
            "A_after_moving": used}



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    print(json.dumps(replay(parser.parse_args().game.resolve()), ensure_ascii=False, indent=2))
