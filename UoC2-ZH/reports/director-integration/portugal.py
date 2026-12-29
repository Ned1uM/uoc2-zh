"""Build 25892462《葡萄牙》重组提示离线复现。

从仓库根运行 `python -B -X utf8 UoC2-ZH/reports/director-integration/portugal.py`。
使用 `--dictionary UoC2-ZH/working/localization/chi/strings.yml` 核对实际工作稿。
省略时只在内存中加入已核准的葡萄牙国别键。`--game` 可指定 Steam 游戏目录。
默认只读，配合 `--dictionary` 显式传入 `--record` 才更新同目录的 portugal.json。

使用热座盟军示例第 737 号部队与其 HQ 6，核对原版编成和重组配置。以可见、
有补给、回合内重组一步、1 回合延迟已确定为回放前提。仅执行重组事件生成、
查词和提示组装。父类的游戏状态处理用内存桩，捕获提示参数。不会进入关卡、
计算整局可操作状态、消耗指挥点或写入游戏、存档及词典。
"""

import argparse
from hashlib import sha256
from importlib.util import MAGIC_NUMBER
from io import BytesIO
import json
import marshal
from pathlib import Path
import re
import sys
from types import CellType, CodeType, FunctionType, SimpleNamespace as Namespace
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.dont_write_bytecode = True
sys.path[:0] = [str(PROJECT / "tools"), str(PROJECT.parent / "UoC2-phase1/vendor")]
import yaml

from delta import parse
from supplements import CUMULATIVE_SUPPLEMENT_SHA256, reviewed_supplements


GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
BUILD = 25892462
KEY = "id_portugese_brief"
LOCALIZATION = "tools/localization.pyc"
REORG = "uoc2/state/game/actions/hq_force_pool.pyc"
WORLD = "uoc2/game_world/ctrl.pyc"
CODE_SHA = {
    LOCALIZATION: "765d3d78bd05daaeaa5f9010dbf616543d30990a93b03e1c58e6c304dd1a4894",
    REORG: "43309ea4add6904d5fa99212568c022e594da055e498c217d48642543a7c5037",
    WORLD: "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def load_yml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def stable_bytes(release, manifest):
    blob = (release / manifest["archive"]).read_bytes()
    require(sha256(blob).hexdigest() == manifest["zip_sha256"], "正式 ZIP 指纹与发布清单不符。")
    with ZipFile(BytesIO(blob)) as archive:
        member = "UoC2_ZH_Proofread/localization/chi/strings.yml"
        require(archive.namelist() == [member], "正式 ZIP 词典成员不符。")
        words = archive.read(member)
    require(sha256(words).hexdigest() == manifest["yaml_sha256"], "正式词典指纹与发布清单不符。")
    return words


def code_objects(code):
    yield code
    for child in code.co_consts:
        if isinstance(child, CodeType):
            yield from code_objects(child)


def native_functions(game):
    require(sys.version_info[:2] == (3, 14), "此 Build 须使用 Python 3.14 读取字节码。")
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf-8")
    build = re.search(r'"buildid"\s+"(\d+)"', manifest)
    require(build is not None and build.group(1) == str(BUILD),
            f"此回放仅验证 Build {BUILD}。")
    index = {}
    for rel, digest in CODE_SHA.items():
        blob = (game / "lib" / rel).read_bytes()
        require(blob[:4] == MAGIC_NUMBER and sha256(blob).hexdigest() == digest,
                f"原版字节码指纹不符，先复核 {rel}。")
        index[rel] = {code.co_qualname: code for code in code_objects(marshal.loads(blob[16:]))}

    def bind(rel, name, *, closure=None, **globals_):
        return FunctionType(index[rel][name], globals_, closure=closure)

    return bind


def read_case(packages):
    campaign = packages / "dlc10/data/campaigns/ardennes.usc"
    scene = campaign / "scenarios/portugal"
    unit = next(row for row in load_yml(scene / "units.yml") if row["id"] == 737)
    roster = next(row for row in load_yml(campaign / "units.yml") if row["id"] == unit["id"])
    hq = next(row for row in load_yml(scene / "hqs.yml") if row["id"] == unit["hq_id"])
    types_dir = packages / "base/data/entity_types"
    unit_type = load_yml(types_dir / "unit_types" / f"{roster['type']}.yml")
    hq_type = load_yml(types_dir / "hq_types" / f"{hq['template']}.yml")
    nationality = load_yml(types_dir / "nationalities.yml")[unit_type["nationality"]]
    require((unit["uv"], unit["act_st"], unit["xp"], unit["supply"])
            == ([43, 238], 4, 200, 3), "示例部队的位置、兵力、经验或补给变化。")
    require(hq["id"] == 6 and hq["uv"] == [43, 237] and hq["max_cp"] == 6,
            "示例司令部配置变化。")
    action = {"action": "reorg", "cost": 1, "level": 1}
    require(hq["branch_levels"]["force_pool"] == {"level": 1, "suppressed": 0}
            and action in hq["branches"]["force_pool"]
            and action in hq_type["branches"]["force_pool"], "第 6 号司令部的重组分支变化。")
    require(unit_type["nationality"] == "portugese" and unit_type["equipment"] is None
            and nationality["name_brief"] == KEY and nationality["parent_nationality"] == "uk"
            and hq_type["nationality"] == "us", "国别、装备或模板前提变化。")
    return Namespace(**unit_type, uv=unit["uv"]), Namespace(**nationality)


class InMemoryActionParent:
    def _changes(self, game, changed, strips=False):
        pass


class InMemoryReorg(InMemoryActionParent):
    pass


def reorg_event(bind, unit, nationality):
    changed = Namespace(events={}, is_uv_visible=lambda _: True)
    game = Namespace(nationality_types=Namespace(get_type=lambda _: nationality))
    reorg = InMemoryReorg()
    reorg.steps = reorg._delay = 1
    reorg.spec = reorg._removed_card = None
    reorg._orig_unit = reorg._unit = unit
    changes = bind(REORG, "Reorg._changes", closure=(CellType(InMemoryReorg),),
                   SimpleNamespace=Namespace, unit_equipment_none="infantry")
    changes(reorg, game, changed, False)
    events = changed.events["reorg_unit"]
    require(len(events) == 1 and vars(events[0]) == {
        "nationality": "portugese", "turn": 1, "equipment": "infantry", "steps": 1, "spec": None,
    }, "葡萄牙步兵的一步重组事件变化。")
    return events[0]


def display_messages(bind, packages, nationality, event, dictionaries):
    displayed = []
    transient = Namespace(message=lambda *args, **kwargs: displayed.append(args))
    app = Namespace(debug=Namespace(production=False),
                    settings=Namespace(debug=Namespace(default_to_eng=False)),
                    ctrl=Namespace(transient_ctrl=transient))
    logger = Namespace(error=lambda _: None)

    class Forms(dict):
        __missing__ = bind(LOCALIZATION, "_MyDefaultDict.__missing__")

    def locale_values(dictionary):
        values = {}
        for key, value in dictionary.items():
            if isinstance(value, dict):
                forms = Forms(value)
                forms._default = value["default"]
                value = forms
            values[key] = value
        return values

    english = {}
    for lang in ("eng", "chi"):
        files = sorted(packages.glob(f"*/localization/{lang}/*.yml"))
        files += sorted(packages.glob(f"*/localization/{lang}/*.yaml"))
        require(files, f"未读取到原版 {lang} 词典。")
        for path in files:
            words = load_yml(path) or {}
            require(KEY not in words, f"原版已补齐葡萄牙国别：{path.name}")
            if lang == "eng":
                english.update(words)
    manager = Namespace(_lang="chi", DEFAULT_LANG="eng", _default_lang_strings=locale_values(english),
                        is_str_id=bind(LOCALIZATION, "LocalizationManager.is_str_id"),
                        is_str_id_plural=bind(LOCALIZATION, "LocalizationManager.is_str_id_plural"))
    lookup = bind(LOCALIZATION, "LocalizationManager.get", app=app, logger=logger)
    app.locale = Namespace(get=lambda *args: lookup(manager, *args))
    render = bind(WORLD, "GameWorldCtrl._hq_sheet_message", app=app)
    controller = Namespace(game_proxy=Namespace(get_nationality_type=lambda _: nationality))
    for dictionary in dictionaries:
        manager._lang_strings = locale_values(dictionary)
        render(controller, event)
    require(len(displayed) == len(dictionaries) and all(panel == "hq_sheet_messages" for panel, _ in displayed),
            "重组提示的控件入口变化。")
    return [line for _, line in displayed]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--dictionary", type=Path, help="当前工作稿的 strings.yml")
    parser.add_argument("--record", action="store_true", help="保存实际工作稿的运行证据")
    args = parser.parse_args()
    if args.record and args.dictionary is None:
        parser.error("--record 须提供 --dictionary 工作稿")
    game = args.game.resolve()
    bind = native_functions(game)
    release = PROJECT / "release/v1.5.3"
    manifest = json.loads((release / "manifest.json").read_text(encoding="utf-8"))
    base_data = stable_bytes(release, manifest)
    stable = yaml.load(base_data, Loader=yaml.CSafeLoader)
    require(KEY not in stable, "v1.5.3 正式版已含葡萄牙国别键。")
    approved = reviewed_supplements(BUILD, CUMULATIVE_SUPPLEMENT_SHA256)
    candidate = stable | {KEY: approved[KEY]}
    draft_hash = None
    if args.dictionary:
        draft_data = args.dictionary.read_bytes()
        parse(draft_data, args.dictionary.name)
        candidate = yaml.load(draft_data, Loader=yaml.CSafeLoader)
        draft_hash = sha256(draft_data).hexdigest()
    require(candidate.keys() == stable.keys() | {KEY}, "工作稿相对 v1.5.3 的主键差分超出批准范围。")
    require(all(candidate.get(key) == value for key, value in approved.items()), "工作稿补缺与累计许可不符。")

    packages = game / "_packages"
    unit, nationality = read_case(packages)
    event = reorg_event(bind, unit, nationality)
    before, after = display_messages(bind, packages, nationality, event, (stable, candidate))
    require(before == f"+1 ERR: {KEY} 步兵，可用时间：1 回合", "未复现正式版缺键提示。")
    expected = f"+1 {approved[KEY]} 步兵，可用时间：1 回合"
    require(after == expected, f"工作稿重组输出与预期不符：{after}")
    print(f"Build {BUILD}，热座盟军示例 737，经司令部 6 重组一步，提示离线重放。")
    print(f"v1.5.3 正式版　{before}")
    target = "工作稿" if args.dictionary else "内存单键补缺"
    print(f"{target}　{after}")
    if args.record:
        evidence = dict(build=BUILD, baseline="v1.5.3", baseline_sha256=sha256(base_data).hexdigest(),
                        dictionary_sha256=draft_hash, cumulative_supplement_sha256=CUMULATIVE_SUPPLEMENT_SHA256,
                        sha256=CODE_SHA, scene="葡萄牙", mode="热座盟军", unit=737, hq=6,
                        reorg_event=vars(event), localization_key=KEY, before=before, after=after,
                        baseline_top_keys=len(stable), dictionary_top_keys=len(candidate),
                        changed_existing_keys=sum(stable[k] != candidate[k] for k in stable),
                        live_game_tested=False)
        (HERE / "portugal.json").write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n",
                                            encoding="utf8", newline="\n")


if __name__ == "__main__":
    main()
