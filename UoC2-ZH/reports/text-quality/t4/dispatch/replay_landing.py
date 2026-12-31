"""只读验证 T4 三个关卡的预置单位窗口和限时配置。"""

import argparse
from importlib.util import MAGIC_NUMBER
import json
import marshal
from pathlib import Path
import re
from types import CodeType, FunctionType, SimpleNamespace

from inspect_dispatch import GAME, require, yaml_read


def native_asset_activity(game):
    file = game / "lib/uoc2/state/entities/prepositioned_asset.pyc"
    raw = file.read_bytes()
    require(raw[:4] == MAGIC_NUMBER, "需要匹配游戏字节码的 Python 3.14")
    module = marshal.loads(raw[16:])
    asset_type, = (
        item for item in module.co_consts
        if isinstance(item, CodeType) and item.co_name == "PrepositionedAssetState"
    )
    active, = (
        item for item in asset_type.co_consts
        if isinstance(item, CodeType) and item.co_name == "is_active"
    )
    return FunctionType(active, {})


def windows(scenario, active, turn_order, horizon):
    def faction_phase(faction):
        return turn_order.index(faction)

    stub = SimpleNamespace(IS_GAME=True, get_faction_phase=faction_phase)
    return [
        {
            "id": item["id"], "type": item["type"], "uv": item["uv"],
            "own_phase_turns": [
                turn for turn in range(1, horizon + 1)
                if active(
                    SimpleNamespace(_gamelike=stub, **item),
                    (turn, faction_phase(item["faction"])),
                )
            ],
        }
        for item in yaml_read(scenario / "prepositioned_assets.yml")
    ]


def replay(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    packs = game / "_packages"
    stalingrad = packs / "dlc4/data/campaigns/stalingrad.usc/scenarios"
    baku = stalingrad / "baku_coup"
    variant = baku / "variants/makhachkala"
    kerch = packs / "dlc3/data/campaigns/moscow.usc/scenarios/kerch_landing"
    crimea = stalingrad / "crimea_1942"

    active = native_asset_activity(game)
    baku_order = yaml_read(baku / "main.yml")["turn_seq"]
    variant_order = yaml_read(variant / "main.yml").get("turn_seq", baku_order)
    baku_regular = windows(baku, active, baku_order, 9)
    baku_variant = windows(variant, active, variant_order, 9)
    require(
        len(baku_regular) == 2 and all(row["type"] == "para_plane" for row in baku_regular)
        and len(baku_variant) == 2 and all(row["type"] == "para_plane" for row in baku_variant),
        "巴库运输机配置变化",
    )
    require(all(row["own_phase_turns"] == list(range(1, 9)) for row in baku_regular), "巴库运输机窗口有变")
    require(all(row["own_phase_turns"] == [1] for row in baku_variant), "马哈奇卡拉运输机窗口有变")
    require(
        yaml_read(baku / "locale.yml")["dispatch"] == yaml_read(variant / "locale.yml")["dispatch"],
        "两个位置的命令键有变",
    )
    objectives = yaml_read(variant / "objectives.yml") or yaml_read(baku / "objectives.yml")
    deadlines = {
        obj["name_brief"]: [obj["model"]["turns"], obj["primary"]]
        for obj in objectives if obj["name_brief"] in ("id_objective_name_brief_Baku", "id_objective_name_brief_Refinery")
    }
    require(
        deadlines == {"id_objective_name_brief_Baku": [4, True], "id_objective_name_brief_Refinery": [4, False]},
        "巴库和炼油厂时限变化",
    )

    kerch_windows = windows(kerch, active, yaml_read(kerch / "main.yml")["turn_seq"], 9)
    second_wave = [row for row in kerch_windows if row["own_phase_turns"][0] == 2]
    require(
        len(second_wave) == 6 and all(row["type"] == "lci" and row["own_phase_turns"] == [2, 3, 4, 5] for row in second_wave),
        "费奥多西亚第二波船只窗口变化",
    )
    require(yaml_read(crimea / "main.yml")["deployment"] == [False, False], "1942 克里米亚部署设置变化")
    aok, = (obj for obj in yaml_read(crimea / "hqs.yml") if obj["name_brief"] == "id_hq_name_brief_AOK_11")
    delayed = {row["spec"]: row["delay"] for row in aok["force_pool"]}
    require(
        delayed == {"ger_towed_arty_41_opt": 5, "rom_towed_arty_41_opt": 5, "ger_eng_dlc4": 5},
        "1942 克里米亚第11集团军预备兵力池配置变化",
    )
    return {
        "7917": {"base": baku_regular, "makhachkala": baku_variant, "objectives": deadlines},
        "7877": {"feodosiya_second_wave": second_wave},
        "7890": {"deployment": [False, False], "configured_delay": delayed},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    print(json.dumps(replay(parser.parse_args().game.resolve()), ensure_ascii=False, indent=2))
