"""只读核对 Build 25892462 的实体字段调用与边界反例。"""

import argparse
from collections import defaultdict
import dis
from importlib.util import MAGIC_NUMBER
import marshal
from pathlib import Path
import re
from types import CodeType

from review import GAME, require, yaml


def nested(code):
    yield code
    for constant in code.co_consts:
        if isinstance(constant, CodeType):
            yield from nested(constant)


def collect_code(root):
    modules = {}
    for path in sorted(root.rglob("*.pyc")):
        blob = path.read_bytes()
        require(blob[:4] == MAGIC_NUMBER, f"请用匹配原版字节码的 Python 3.14 读取 {path}")
        modules[path.relative_to(root).as_posix()] = list(nested(marshal.loads(blob[16:])))
    require(modules, f"原版字节码目录为空 {root}")
    return modules


def reads(modules, module, function, start, end):
    return {
        instruction.argval
        for code in modules[module]
        if code.co_name == function
        for instruction in dis.get_instructions(code)
        if start <= (instruction.positions.lineno or 0) <= end
        and instruction.opname in {"LOAD_ATTR", "LOAD_CONST"}
        and isinstance(instruction.argval, str)
    }


def verify(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    modules = collect_code(game / "lib/uoc2")
    checks = [
        ("common/sheets/unit_sheet.pyc", "_render_unit_sheet", 100, 101, {"unit_font", "name_brief", "locale", "get"}),
        ("common/sheets/unit_sheet.pyc", "_render_unit_sheet", 108, 109, {"unit_type_font", "type_brief", "locale", "get"}),
        ("common/sheets/unit_sheet.pyc", "_render_unit_sheet", 582, 583, {"current_font", "name_brief", "locale", "get"}),
        ("common/tooltips.pyc", "spec_super_tooltip", 295, 295, {"name_full", "locale", "get"}),
        ("scenario_editor/edit_ctrl.pyc", "_init_window", 1984, 1985, {"name_brief", "locale", "get"}),
        ("game_world/hq_ctrl.pyc", "_init_sheet", 137, 137, {"name_full", "name_brief"}),
        ("main_screen/campaign_ctrl.pyc", "_create_menu_ctrl", 1219, 1219, {"_front", "name_full"}),
        ("main_screen/campaign_ctrl.pyc", "_show_campaign_bar", 1417, 1417, {"_front", "name_full"}),
        ("main_screen/campaign_ctrl.pyc", "_show_campaign_sidebar_front", 1722, 1722, {"_front", "name_full"}),
        ("main_screen/campaign_ctrl.pyc", "_show_campaign_sidebar_front", 1724, 1724, {"_front", "command_authority"}),
        ("main_screen/campaign_ctrl.pyc", "_front", 1736, 1739, {"id_front_", "has_str_id", "get"}),
    ]
    for module, function, start, end, values in checks:
        missing = values - reads(modules, module, function, start, end)
        require(not missing, f"字段入口已变化 {module} · {function}:{start}–{end} · {sorted(missing)}")
        print(f"{module} · {function}:{start}–{end} · {', '.join(sorted(values))}")

    matches = defaultdict(set)
    for module, codes in modules.items():
        for code in codes:
            for value in code.co_consts:
                if isinstance(value, str) and ("name_super_brief" in value or "id_faction_" in value):
                    matches[value].add(f"{module} · {code.co_name}")
    require(matches["id_faction_turn_"] == {"game_world/ctrl.pyc · _cr_end_turn"}, "阵营回合提示入口变化")
    require({key for key in matches if "id_faction_" in key} == {"id_faction_turn_"}, "出现其他阵营键字面入口")
    require(matches["name_super_brief"] == {
        "state/campaign/campaign_doc.pyc · _load",
        "state/campaign/campaign_data_validation.pyc · _id_hq_schema",
        "state/campaign/campaign_data_validation.pyc · campaign_hqs_schema",
        "state/entities/hq.pyc · _to_dict",
    }, "阵地或司令部极简名字段入口变化")
    print("字面扫描命中。动态键拼接需要另查")
    for value, locations in sorted(matches.items()):
        print(f"{value} · {', '.join(sorted(locations))}")

    root = game / "_packages/dlc7/data/campaigns/fox.usc/scenarios"
    for scene, general, hq_id, hq_name in (
        ("el_alamein_1", "uk_ramsden", 7, "id_hq_name_brief_XXX_Corps"),
        ("dash_to_suez", "uk_lumsden", 8, "id_hq_name_brief_X_Corps"),
    ):
        hqs = yaml.load((root / scene / "hqs.yml").read_bytes(), Loader=yaml.CSafeLoader)
        hq, = [item for item in hqs if item["id"] == hq_id]
        require((hq["general"], hq["name_brief"]) == (general, hq_name), f"{scene} 将领名册变化")
        print(scene, hq_id, hq_name, general)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    args = parser.parse_args()
    verify(args.game.resolve())


if __name__ == "__main__":
    main()
