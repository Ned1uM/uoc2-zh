"""只读验证原版格位映射以及目标全称、短称使用的原生字段。"""

import argparse
import dis
from importlib.util import MAGIC_NUMBER
import marshal
from math import sqrt
from pathlib import Path
import re
from types import CodeType, FunctionType

from review import GAME, pixel_hex, read_yaml, require


def nested(code):
    yield code
    for value in code.co_consts:
        if isinstance(value, CodeType):
            yield from nested(value)


def read_code(path):
    data = path.read_bytes()
    require(data[:4] == MAGIC_NUMBER, f"请用匹配原版字节码的 Python 3.14 读取 {path}")
    return list(nested(marshal.loads(data[16:])))


def pure_geometry(lib):
    code = read_code(lib / "tools/map/hexmap.pyc")
    by_name = {item.co_name: item for item in code}
    tables = [
        instruction.argval for instruction in dis.get_instructions(by_name["HexMap"])
        if instruction.opname == "LOAD_CONST" and instruction.positions.lineno in (113, 114)
    ]
    odd, even = tables
    require(len(odd) == len(even) == 6, "原版六邻格方向表已变化")

    class Geometry:
        SQRT_3 = sqrt(3)
        hex_radius = 1.0
        diameter_34 = 1.5
        hex_height = SQRT_3
        hex_height_12 = hex_height / 2
        _mv_jmptbl_odd = odd
        _mv_jmptbl_even = even
        _x_stripe = FunctionType(by_name["_x_stripe"], {})
        _y_stripe = FunctionType(by_name["_y_stripe"], {})
        hex_move = classmethod(FunctionType(by_name["hex_move"], {}))
        coordinate_to_hex = FunctionType(by_name["_coordinate_to_hex"], {})

    return Geometry()


def verify_fields(lib):
    # Each probe pins the field at the UI consumer rather than the serialised entity.
    checks = [
        ("common/gamelike_view.pyc", "place_cities", {465}, {"coordinate_to_hex", "position"}),
        ("common/scalables.pyc", "get_city_billboard_label", {214}, {"name_brief"}),
        ("common/sheets/objective_sheet.pyc", "_render_objective_sheet", {181}, {"name_brief"}),
        ("common/sheets/objective_sheet.pyc", "bonus_objective_text", {339}, {"name_brief"}),
        ("common/sheets/score_sheet.pyc", "objective_text", {258, 260, 262}, {"name_brief", "Destroy ", "Keep ", " Alive"}),
        ("main_screen/campaign_ctrl.pyc", "_append_objective_row", {1941}, {"name_brief"}),
        ("scenario_editor/edit_ctrl.pyc", "_init_window", {1953}, {"edit_objective.name_full", "name_full"}),
    ]
    for rel, function, lines, expected in checks:
        candidates = [code for code in read_code(lib / "uoc2" / rel) if code.co_name == function]
        code, = candidates
        values = {
            ins.argval for ins in dis.get_instructions(code)
            if ins.positions.lineno in lines and ins.opname in {"LOAD_ATTR", "LOAD_CONST"}
            and isinstance(ins.argval, str)
        }
        require(expected <= values, f"原生目标字段发生变化 {rel} · {function}")
        print(rel, function, ",".join(str(line) for line in sorted(lines)), ", ".join(sorted(expected)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    args = parser.parse_args()
    game = args.game.resolve()
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    geometry = pure_geometry(game / "lib")
    count = 0
    for path in sorted((game / "_packages").glob("*/data/maps/*/features/cities/*.yml")):
        for city in read_yaml(path) or []:
            position = city["position"]
            native = geometry.coordinate_to_hex(position)
            require(pixel_hex(position) == native, f"格位映射变化 {path} · {city['map_id']}")
            count += 1
    require(count, "未定位地图城市")
    print(f"{count} 个城市资源位置与原生格位计算一致")
    verify_fields(game / "lib")


if __name__ == "__main__":
    main()
