"""只读复验 T1 四项界面疑点。原生隔离回放使用合成输入。"""

import argparse
from collections import Counter
from hashlib import sha256
import importlib.util
import json
import marshal
from pathlib import Path
import re
from types import CellType, CodeType, FunctionType, SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
RESULT = HERE / "result.json"
PINS = {
    "state/game/router_units": "efdc3f3d57eea3cef218810bfbdecd1994c9143fd5aecee245c83a67b1b3149a",
    "state/game/game": "5786c31e62d79e3f9096ecaf7bbbe1ef0826911204aa3e8f8e7f7fed7af40e21",
    "state/campaign/campaign": "0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    "state/entity_types/specialist_types": "670749aca80ddac52cd555cd2fca1cb76bc64b4baf7a2d98b02c0a4615af5f45",
    "common/sheets/unit_sheet": "af87b3afad34a94f80ebafeb43761aaef3ee08ed6efaa00dc9a17ab907feadb6",
    "common/tips": "86c065f4d7f015c8e548f74a2ac8f4b7adb164a34c2d66cb89bf26f4739e3c87",
    "common/deck_ctrl": "34d0dd37f907aad09ece982077ef6cf28fa336c02413ff22488bae575870089b",
    "game_world/ctrl": "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    "main_screen/campaign_ctrl": "9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def code_tree(code):
    yield code
    for child in code.co_consts:
        if isinstance(child, CodeType):
            yield from code_tree(child)


def source_tree(game, name):
    raw = (game / "lib/uoc2" / (name + ".pyc")).read_bytes()
    require(sha256(raw).hexdigest() == PINS[name], f"原版文件与记录不同 {name}")
    require(raw[:4] == importlib.util.MAGIC_NUMBER, "请使用兼容安装版 PYC 的 CPython 3.14")
    return {c.co_qualname: c for c in code_tree(marshal.loads(raw[16:]))
            if c.co_name != "<lambda>"}


def min3(codes):
    code = codes["unit_move_cost.<locals>.cost"]
    cases = [(base, terrain) for base in (1, 2, 4, "A", None)
             for terrain in ("empty", "enemy_hq", "visible_stragglers", "hidden_stragglers")]
    output = []
    for base, terrain in cases:
        hq = terrain == "enemy_hq"
        stragglers = terrain.endswith("stragglers")
        hidden = terrain.startswith("hidden_")
        game = NS(phase=0, has_hq_at=lambda uv: hq,
                  get_blocking_stragglers_faction=lambda uv: 1 if stragglers else None,
                  get_stragglers_num_steps=lambda uv: 3 if stragglers else 0)
        env = dict(T_ALP=99, fow=lambda uv: hidden, game=game, get_traffic_between=lambda uv: 0,
                   movement=lambda terrain_weather: base, no_hq_on=None, no_straggglers_on=None,
                   own=lambda uv: int(hq or stragglers), river_type_between=lambda uv: 0,
                   t_alp_mtn=(98, 99), terrain_item=lambda uv: 0, to_uvt=lambda a, b: (a, b),
                   unit_weak=False, weather_item=lambda uv: 0, zocs=set())
        run = FunctionType(code, {"__builtins__": {"isinstance": isinstance, "int": int}},
                           closure=tuple(CellType(env[key]) for key in code.co_freevars))
        result = run((0, 0), (1, 0))
        visible_stragglers = stragglers and not hidden
        expected = 3 if isinstance(base, int) and (hq or visible_stragglers) else base
        expected_result = None if expected is None else (expected, False, 0, 3 if visible_stragglers else 0)
        require(result == expected_result, (base, terrain, result))
        output.append(dict(base_cost=base, destination=terrain, route_result=result))
    return output


def anti_air(game, sources):
    schema = sources["state/entity_types/specialist_types"]["<module>"]
    flags, = (v for v in schema.co_consts if isinstance(v, tuple) and "aa" in v)
    sheet = sources["common/sheets/unit_sheet"]
    require("id_sheet_spec_flag_" in sheet["_render_unit_sheet"].co_consts, "配属标志查词入口变化")
    game_code = sources["state/game/game"]["Game.unit_suppress_spec_crossing"]
    crossing_flags, = {v for c in code_tree(game_code) for v in c.co_consts
                       if isinstance(v, tuple) and "aa" in v}
    definitions = sorted(game.glob("_packages/*/data/entity_types/specialists/*.yml"))
    counts = Counter()
    sample = {}
    for path in definitions:
        matches = re.findall(r"^flags:\s*\[([^\]\n]*)\]\s*$", path.read_text(encoding="utf-8-sig"), re.M)
        require(len(matches) == 1, f"原版配属标志列表格式变化 {path.name}")
        listed = [flag.strip() for flag in matches[0].split(",") if flag.strip()]
        require(set(listed) <= set(flags), f"未识别的配属标志 {path.name}")
        counts.update(listed)
        if path.stem in {"ger_towed_at_dlc4_opt", "ger_towed_at_42"}:
            sample[path.stem] = listed
    require(len(definitions) == 375 and not counts["aa"] and len(sample) == 2, "原版配属清单变化")
    return dict(allowed=flags, crossing_flags=crossing_flags, definitions=len(definitions), flags=dict(counts),
                flak_41_examples=sample)


def recoup(game, codes):
    run = FunctionType(codes["Campaign.recoup_card"], {"__builtins__": {}})
    output = []
    for name in ("long_range_recon_axis", "naval_bombardment_axis", "air_fleet_axis"):
        path = game / f"_packages/base/data/entity_types/cards/{name}.yml"
        value, = re.findall(r"^recoup: (\d+)\s*$", path.read_text(encoding="utf-8-sig"), re.M)
        points = int(value)
        for used in (False, True):
            camp = NS(card_deck={0: NS(used=used, recoup=points)}, prestige=42)
            returned = run(camp, 0)
            require(returned == points and not camp.card_deck and camp.prestige == 42 + (0 if used else points),
                    (name, used, camp.prestige, returned))
            output.append(dict(card=name, used=used, recoup=points, prestige_delta=camp.prestige - 42,
                               slot_removed=not camp.card_deck))

    pycs = [p for name in ("uoc2", "engine") for p in (game / "lib" / name).rglob("*.pyc")]
    references = []
    for path in pycs:
        raw = path.read_bytes()
        if b"id_discard" not in raw:
            continue
        for c in code_tree(marshal.loads(raw[16:])):
            if "id_discard" in c.co_consts:
                references.append(f"{path.relative_to(game).as_posix()}:{c.co_qualname}")
    configs = [p for p in game.glob("_packages/*/config/**/*") if p.suffix in {".yml", ".css"}]
    config_refs = [p.relative_to(game).as_posix() for p in configs
                   if re.search(rb"\bid_discard\b", p.read_bytes())]
    require(not references and not config_refs, "发现 id_discard 的明确查词引用")
    return dict(samples=output, direct_literals_found=references, config_references=config_refs,
                pyc_files_checked=len(pycs), config_files_checked=len(configs))


def extended_move(game, codes):
    labels, = (item for item in codes["<module>"].co_consts if isinstance(item, tuple) and
               any(isinstance(label, tuple) and label and label[0] == "id_extended_move" for label in item))
    loads, painted, stored = [], [], []

    def resource(name):
        loads.append(name)
        return object() if (game / f"_packages/base/assets/surfaces/{name}.png").is_file() else None

    ctx = NS(set_source_surface=lambda *_: None, paint=lambda: None)
    cairo = NS(FORMAT_ARGB32=0, ImageSurface=lambda *_: object(), Context=lambda _: ctx)
    app = NS(settings=NS(language="chi"),
             scratch=NS(surface=resource, add_surface=lambda name, _: stored.append(name)),
             locale=NS(get=lambda key: key))
    templates = NS(size=(1, 1), fonts=(0, 1), text_2=labels)
    run = FunctionType(codes["tips_img"], {"__builtins__": {"getattr": getattr}, "cairo": cairo, "app": app,
                       "TIPS": templates, "paint_text": lambda _, font, key, xy: painted.append((key, xy, font))})
    result = run(2)
    require(result == "tips_chi/tip_02_text" and stored == [result] and painted == list(labels),
            "简中第二张操作提示的查词路径有变")
    return dict(assets_requested=loads, stored=stored, localized_labels=painted)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--record", action="store_true", help="更新同目录 result.json")
    args = parser.parse_args()
    sources = {name: source_tree(args.game, name) for name in PINS}
    out = {"build": 25892462, "runtime_game_tested": False, "pyc_sha256": PINS,
           "9968": min3(sources["state/game/router_units"]),
           "9913": anti_air(args.game, sources),
           "10110": recoup(args.game, sources["state/campaign/campaign"]),
           "10359": extended_move(args.game, sources["common/tips"])}
    data = (json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.record:
        RESULT.write_bytes(data)
    require(RESULT.read_bytes() == data, "四项补证与记录结果不同")
    print("四项补证与记录一致")


if __name__ == "__main__":
    main()
