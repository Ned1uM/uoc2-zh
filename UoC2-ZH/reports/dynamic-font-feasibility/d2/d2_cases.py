"""Stock objective and score panel samples for Build 25892462.

This replays text presenters and score-display arithmetic from trusted code.
Opening, deadline, captured and failed samples are layout states. They do not
predict an objective's outcome or represent a loaded game. Variant samples are
limited to variants with their own objectives.yml among the 337 stock tables.
"""
from collections import Counter, defaultdict
from hashlib import sha256
import importlib.util
from io import BytesIO
import marshal
from pathlib import Path
import re
import sys
from types import CodeType, FunctionType, SimpleNamespace
from zipfile import ZipFile


REPO = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(REPO / "UoC2-phase1/vendor"))
import yaml


DEFAULT_GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
DEFAULT_ARCHIVE = REPO.parent / "uoc2-zh-repo/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
ZIP_SHA256 = "11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217"
YAML_SHA256 = "01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e"
MEMBER = "UoC2_ZH_Proofread/localization/chi/strings.yml"
BUILD = "25892462"
GAME_CONFIG_SHA256 = "acbb649e7153dddb2510e8b2a329c3bac76463d636e29d1dcfcab18a77ee6e72"
CODE_HASHES = {
    "common/sheets/objective_sheet": "0677bbbb8750bdbc1b6a7dd1b4c531011d27f72ed11cecbd27e766623b5efe89",
    "common/sheets/score_sheet": "1281dc7bc157ee583de6e0ae8312c006f3e8b24c295fdfa59ca7b8e35e40e4d6",
    "state/entities/objective": "d82974d5c4864e1a0bcf2942aae3884f91ac4f825f40792c5d77f90c1e5eaf2c",
}
DIFFICULTIES = ("classic", "normal", "easy")
TERRITORY = {"take", "take_hold"}
COUNTED = {"loss_max_step", "loss_max_spec", "prisoners", "destroy_max"}


def pinned(path, fingerprint):
    data = path.read_bytes()
    if sha256(data).hexdigest() != fingerprint:
        raise ValueError(f"输入指纹不符 {path.name}")
    return data


def load_dictionary(archive):
    """Read the exact v1.5.3 release ZIP and compare the dictionary digest."""
    with ZipFile(BytesIO(pinned(Path(archive), ZIP_SHA256))) as package:
        if package.namelist() != [MEMBER]:
            raise ValueError("基础包成员不符")
        data = package.read(MEMBER)
    if sha256(data).hexdigest() != YAML_SHA256:
        raise ValueError("v1.5.3 词典指纹不符")
    return yaml.load(data, Loader=yaml.CSafeLoader)


def yaml_file(path, fallback):
    if not path.is_file():
        return fallback
    result = yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)
    return fallback if result is None else result


def locale_get(dictionary, key, *args):
    if not key:
        return ""
    text = dictionary.get(key, f"ERR: {key}" if key.startswith("id_") else key)
    if not isinstance(text, str):
        raise ValueError(f"目标或面板所用词条为非单值 {key}")
    return text.format(*args) if args else text


def descendants(code):
    for value in code.co_consts:
        if isinstance(value, CodeType):
            yield value
            yield from descendants(value)


def presenters(game, dictionary):
    """Bind only the reviewed pure text/score helpers to isolated data."""
    if sys.version_info[:2] != (3, 14):
        raise ValueError("请使用匹配官方字节码的 Python 3.14")
    methods = {}
    for module, fingerprint in CODE_HASHES.items():
        blob = pinned(game / "lib/uoc2" / (module + ".pyc"), fingerprint)
        if blob[:4] != importlib.util.MAGIC_NUMBER:
            raise ValueError(f"字节码版本不符 {module}")
        methods[module] = {code.co_qualname: code for code in descendants(marshal.loads(blob[16:]))}
    def get(key, *args):
        return locale_get(dictionary, key, *args)

    globals_ = dict(__builtins__=dict(max=max, min=min, len=len),
                    app=SimpleNamespace(locale=SimpleNamespace(get=get)))
    targets = {
        "common/sheets/objective_sheet": ("bonus_objective_text", "bonus_objective_sub_text"),
        "common/sheets/score_sheet": ("objective_text",),
        "state/entities/objective": ("ObjectiveState.total_score", "ObjectiveState._earned_prestige_score"),
    }
    return {name.rsplit(".", 1)[-1]: FunctionType(methods[module][name], globals_)
            for module, names in targets.items() for name in names}


def scenario_inputs(packages):
    """Follow VariantSerialization.load_yaml 37–64 for explicit variant tables."""
    tables = sorted(packages.glob("*/data/**/objectives.yml"))
    if len(tables) != 337:
        raise ValueError(f"预期 337 份目标表，实际 {len(tables)}")
    snapshots = {path: yaml_file(path, []) for path in tables}
    if sum(len(rows) for rows in snapshots.values()) != 2093:
        raise ValueError("原版目标记录数变化")
    for path, variant_rows in snapshots.items():
        directory = path.parent
        variant = directory.name if directory.parent.name == "variants" else ""
        base = directory.parent.parent if variant else directory
        main = yaml_file(base / "main.yml", {})
        locale = yaml_file(base / "locale.yml", {})
        effective = [(path, row) for row in variant_rows]
        if variant:
            main.update(yaml_file(directory / "main.yml", {}))
            variant_locale = directory / "locale.yml"
            if variant_locale.is_file():
                locale = yaml_file(variant_locale, {})
            deleted = set(yaml_file(directory / "deleted_entities.yml", {}).get("objectives", []))
            deleted.update(row["id"] for row in variant_rows)
            base_path = base / "objectives.yml"
            effective.extend((base_path, row) for row in snapshots.get(base_path, []) if row["id"] not in deleted)
        yield base.name, variant, main, locale, effective


def layout_model(original, extra, length):
    """Game.new and the Objective view normalize model and shown deadlines."""
    model = dict(original)
    for field in ("turns", "hold"):
        if model.get(field, 0) > 0:
            model[field] += extra
    state_turns = model.get("turns", 0)
    shown_turns = state_turns if model["type"] in TERRITORY else None
    if shown_turns is not None and shown_turns <= 0:
        shown_turns = model["turns"] = length
    model.setdefault("_count", 0)
    return SimpleNamespace(**model), state_turns, shown_turns


def visible_models(rows, extra, length):
    """GamelikeProxy 216–232 uses this order, with eight shared panel slots."""
    primary, bonus = [], []
    for source, row in rows:
        model, raw_turns, shown_turns = layout_model(row["model"], extra, length)
        record = (source, row, model, raw_turns, shown_turns)
        (primary if row["primary"] else bonus).append(record)
    primary.sort(key=lambda r: (r[2].type, r[4]))
    bonus.sort(key=lambda r: (r[2].type != "take_hold", r[2].type, r[4]))
    return (primary + bonus)[:8]


def representative_states(level, deadline, length, primary, model):
    yield "opening", "开局未完成", 1, 0
    if deadline is not None and 1 < deadline <= length:
        yield "deadline", "达到期限时仍未完成", deadline, 0
    if level == "classic":
        # Threshold examples preserve the displayed count through a status change.
        # _ObjectiveNotFulfilled and _ObjectiveFulfilled test opposite conditions.
        at_minimum = model.num if model.type == "prisoners" else 0
        at_maximum = model.num if model.type in COUNTED and model.type != "prisoners" else 0
        yield "captured", "已完成（合成满分样式）", 1, at_minimum
        if not primary:
            yield "failed", "失败（合成未得分样式）", 1, at_maximum
        if model.type in COUNTED and model.num > 1:
            yield "near_limit", "进行中（合成阈值前计数）", 1, model.num - 1


def description_samples(dictionary: dict) -> dict[str, list[str]]:
    """Expand every native bonus-description template with bounded examples."""
    no_args = ((),)
    turns = ((1,), (4,), (14,), (24,))
    turn_and_hold = ((2, 4), (9, 14), (12, 24))
    threshold_and_current = ((3, 0), (3, 2), (24, 10), (135, 108))
    templates = {
        "id_sheet_take_by": turns,
        "id_sheet_unit_survive_forever": no_args,
        "id_sheet_unit_survive_turn": turns,
        "id_sheet_unit_kill": no_args,
        "id_sheet_unit_kill_turn": turns,
        "id_sheet_loss_max_step": threshold_and_current,
        "id_sheet_loss_max_spec": threshold_and_current,
        "id_sheet_prisoners": threshold_and_current,
        "id_sheet_destroy_max": threshold_and_current,
        "id_sheet_hold": no_args,
        "id_sheet_hold_until_turn_1": no_args,
        "id_sheet_hold_until_turn": turns,
        "id_sheet_take_and_hold": no_args,
        "id_sheet_take_hold_1_turn": no_args,
        "id_sheet_take_hold_turns": turns,
        "id_sheet_take_by_hold": turns,
        "id_sheet_take_by_hold_1_turn": turns,
        "id_sheet_take_by_hold_turns": turn_and_hold,
    }
    return {key: [locale_get(dictionary, key, *args) for args in choices]
            for key, choices in templates.items()}


def cases(game: Path, dictionary: dict) -> list[dict]:
    """Return stable-order panel strings before any measurement or layout edits."""
    game = Path(game)
    build = (game.parents[1] / "appmanifest_809230.acf").read_text("utf8")
    if not re.search(rf'"buildid"\s+"{BUILD}"', build):
        raise ValueError(f"目标语料仅支持 Steam Build {BUILD}")
    native = presenters(game, dictionary)
    packages = game / "_packages"
    constants = SimpleNamespace(**yaml.load(pinned(packages / "base/config/game.yml", GAME_CONFIG_SHA256),
                                            Loader=yaml.CSafeLoader))
    results = []
    for scenario, variant, main, locale, effective in scenario_inputs(packages):
        scene = locale_get(dictionary, locale.get("scenario_name")) or scenario
        by_faction = defaultdict(list)
        for path, row in effective:
            by_faction[row["player_faction"]].append((path, row))
        for level in DIFFICULTIES:
            adjustable = "no_length_modification" not in main.get("flags", [])
            extra = constants.extra_turns_on_objectives.get(level, 0) if adjustable else 0
            length_extra = constants.extra_turns_on_scenario_length.get(level, 0) if adjustable else 0
            length = main["base_num_turns"] + length_extra
            for faction, rows in sorted(by_faction.items()):
                visible = visible_models(rows, extra, length)
                for rank, (source_path, row, model, state_turns, deadline) in enumerate(visible, 1):
                    key = row["name_brief"]
                    source = f"{source_path.relative_to(packages).as_posix()}#{row['id']}"
                    objective = SimpleNamespace(name_brief=key, primary=row["primary"], model=model)
                    panel = "primary" if objective.primary else "bonus"
                    reward = SimpleNamespace(REWARD_TYPE=(row.get("reward") or {}).get("type"),
                                             prestige=(row.get("reward") or {}).get("prestige", 0))
                    score_context = SimpleNamespace(primary=objective.primary, turns=state_turns,
                                                    _model=SimpleNamespace(MODEL_TYPE=model.type), _reward=reward,
                                                    _gamelike=SimpleNamespace(_constants=constants, turn=1))
                    total = native["total_score"](score_context)
                    for phase, state, turn, count in representative_states(level, deadline, length, objective.primary, model):
                        captured, failed = phase == "captured", phase == "failed"
                        model._count = count
                        score_context._gamelike.turn = turn
                        name = (native["bonus_objective_text"](objective) if panel == "bonus" else
                                locale_get(dictionary, key) or locale_get(dictionary, "id_sheet_not_defined"))
                        description = native["bonus_objective_sub_text"](objective) if panel == "bonus" else ""
                        show_deadline = not captured and deadline is not None and turn < deadline
                        turn_text = locale_get(dictionary, "id_sheet_turn", deadline) if show_deadline else ""
                        shared = dict(scene=scene, scenario=scenario, variant=variant, faction=faction, key=key,
                                      source=source, objective=row["id"], model=model.type, rank=rank,
                                      phase=phase, state=state, difficulty=level, turn=turn, deadline=deadline,
                                      strike_suffix=False, strike_value=False)
                        results.append(dict(shared, panel=panel, name=name, value="", description=description,
                                            suffix=turn_text if panel == "primary" else "",
                                            strike=captured or failed, strike_description=panel == "bonus" and (captured or failed)))
                        suffix = ""
                        if not (captured or failed) and deadline is not None:
                            suffix = turn_text if turn < deadline else f" ({native['_earned_prestige_score'](score_context)[1]})"
                        # Objective.__init__ gives failed objectives earned=(0, 0).
                        # The score sheet shows a dash only for an unset earned score.
                        earned = total if captured else 0 if failed else "-"
                        results.append(dict(shared, panel="score", name=native["objective_text"](objective),
                                            suffix=suffix, value=f"{earned}/{total}",
                                            description="", strike=captured or failed, strike_description=False))
    return results


if __name__ == "__main__":
    dictionary = load_dictionary(DEFAULT_ARCHIVE)
    corpus = cases(DEFAULT_GAME, dictionary)
    print("只读目标语料", dict(Counter(row["panel"] for row in corpus)),
          "有可测行的目标表", len({row["source"].split("#", 1)[0] for row in corpus}))
