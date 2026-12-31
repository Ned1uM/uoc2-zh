"""复算 T3 目标词条的配置、历史与人工复核依据。"""

import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import re
import sys
import unicodedata
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
PROJECT = HERE.parents[3]
GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
WORK_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
STATE_SHA = "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b"
ZONE = set(range(5361, 6819))
OBJECTIVE_FIELDS = ("name_brief", "name_full", "description")
DECISIONS = {"保留", "沿用", "建议修改", "待补证", "保护样本"}
METHODS = {"逐条复核", "规则复核", "沿用证据", "待补证", "保护样本"}
CONTROL = re.compile(r"\{[^{}]*\}|%\w|<[^<>]*>|[\n\t]")
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT / "tools"))
from delta import parse, yaml


def require(value, message):
    if not value:
        raise ValueError(message)


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def verified(path, expected):
    blob = path.read_bytes()
    require(sha256(blob).hexdigest() == expected, f"基线文件指纹变化 {path}")
    return blob


def read_yaml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def baseline(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    packages = game / "_packages"
    status = json.loads(verified(PROJECT / "translation_status.json", STATE_SHA))["entries"]
    working = parse(verified(PROJECT / "working/localization/chi/strings.yml", WORK_SHA), "工作词典")
    original = parse((packages / "base/localization/eng/objectives.yml").read_bytes(), "原版英文目标")
    with ZipFile(PROJECT / "release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip") as archive:
        member, = [name for name in archive.namelist() if name.endswith("/localization/chi/strings.yml")]
        stable = parse(archive.read(member), "v1.5.3 词典")
    other = {
        lang: parse((packages / f"base/localization/{lang}/strings.yml").read_bytes(), f"原版 {lang}")
        for lang in ("ger", "rus")
    }
    inventory = {
        int(row["n"]): row for row in read_csv(QUALITY / "t0/inventory.csv") if row["module"] == "objectives"
    }
    result = {}
    for row in status:
        n = row["n"]
        if row["module"] != "objectives":
            continue
        leaf = tuple(row["k"].split("/"))
        meta = inventory[n]
        require(working[leaf][0] == row["text"] and original[leaf][0] == row["en"], f"英中已变化 {n}")
        require((stable[leaf][0] != row["text"]) == (meta["changed_work"] == "1"), f"正式版差异已变化 {n}")
        result[n] = dict(
            n=n, key=row["k"], en=row["en"], text=row["text"], stable=stable[leaf][0],
            focus=meta["focus"], protected=meta["protected"] == "1", history=meta["history"],
            prior=meta["prior"], reason=meta["reasons"], e1_confirmed=int(meta["e1_confirmed"] or 0),
            source=f"{row['source']}:{row['line']}", working_line=working[leaf][1],
            original_locales={lang: dictionary.get(leaf, (None,))[0] for lang, dictionary in other.items()},
        )
    require(set(result) == inventory.keys() == ZONE and len(original) == len(ZONE), "目标范围变化")
    require(sum(bool(row["focus"]) for row in result.values()) == 4, "T0 目标焦点数变化")
    return result, status


@lru_cache(maxsize=None)
def scenario_meta(path, root):
    metadata = {}
    files = {}
    for directory in path.parents:
        if directory == root:
            break
        if "map" not in metadata and (directory / "main.yml").is_file():
            main = read_yaml(directory / "main.yml")
            if main and main.get("map_name"):
                metadata["map"] = main["map_name"]
                files["map"] = (directory / "main.yml").relative_to(root).as_posix()
        if "title" not in metadata and (directory / "locale.yml").is_file():
            locale = read_yaml(directory / "locale.yml")
            if locale and "scenario_name" in locale:
                metadata["title"] = locale["scenario_name"]
                metadata["scenario"] = directory.name
                files["title"] = (directory / "locale.yml").relative_to(root).as_posix()
        if directory.name.endswith(".usc") or {"map", "title"} <= metadata.keys():
            break
    return metadata | {"meta_paths": files}


def objective_usage(packages, rows):
    known = {row["key"] for row in rows.values()}
    by_key = defaultdict(list)
    for path in sorted(packages.glob("*/data/**/objectives.yml")):
        raw = path.read_bytes()
        values = yaml.load(raw, Loader=yaml.CSafeLoader)
        nodes = yaml.compose(raw, Loader=yaml.CSafeLoader)
        if values is None:
            continue
        require(isinstance(values, list) and len(values) == len(nodes.value), f"目标配置结构变化 {path}")
        metadata = scenario_meta(path, packages)
        relative = path.relative_to(packages).as_posix()
        for obj, node in zip(values, nodes.value, strict=True):
            fields = {field: obj.get(field) for field in OBJECTIVE_FIELDS if obj.get(field) in known}
            if not fields:
                continue
            lines = {kn.value: vn.start_mark.line + 1 for kn, vn in node.value if kn.value in fields}
            reward = obj.get("reward")
            for field, value in fields.items():
                by_key[value].append(dict(
                    path=relative, line=lines[field], field=field, id=obj["id"],
                    faction=obj.get("faction"), player=obj.get("player_faction"), primary=obj.get("primary"),
                    token=reward.get("token") if isinstance(reward, dict) else None,
                    model=obj.get("model") or {}, partners={key: obj.get(key) for key in OBJECTIVE_FIELDS if key != field},
                    **metadata,
                ))
    return by_key


def pixel_hex(position):
    """匹配原版 HexMap 的半径 1 格位映射，包括斜边两侧。"""
    x, y = position
    height = sqrt(3)
    u, xr = divmod(x, 1.5)
    u = int(u)
    odd = u % 2
    v, yr = divmod(y + (0 if odd else height / 2), height)
    v = int(v)
    if xr > 1:
        diagonal = height * (xr - 1)
        if yr < height / 2 and diagonal > yr:
            return u + 1, v - (not odd)
        if yr >= height / 2 and diagonal > height - yr:
            return u + 1, v + odd
    return u, v


def city_points(packages, status):
    cities = {row["k"]: row for row in status if row["module"] == "cities"}
    matches = defaultdict(list)
    with_names = defaultdict(list)
    for path in sorted(packages.glob("*/data/maps/*/features/cities/*.yml")):
        for obj in read_yaml(path) or []:
            key = obj.get("map_editor_label") if obj.get("label") == "__no_label__" else obj.get("label")
            if key not in cities:
                continue
            city = cities[key]
            u, v = pixel_hex(obj["position"])
            map_name = path.parents[2].name
            point = dict(
                n=city["n"], key=key, en=city["en"], text=city["text"], map=map_name,
                uv=[u, v], position=obj["position"], map_id=obj["map_id"],
                editor_only=obj.get("label") == "__no_label__", path=path.relative_to(packages).as_posix(),
            )
            matches[map_name, u, v].append(point)
            with_names[city["en"].strip().casefold()].append(point)
    return matches, with_names


def collect(game):
    rows, status = baseline(game)
    packages = game / "_packages"
    uses = objective_usage(packages, rows)
    cities, city_names = city_points(packages, status)
    e1 = defaultdict(list)
    for binding in read_csv(PROJECT / "reports/layout-e1/bindings.csv"):
        e1[binding["key"]].append([binding["control"], binding["source"], binding["confidence"]])
    by_pos = defaultdict(set)
    for row in rows.values():
        for usage in uses[row["key"]]:
            uv = usage["model"].get("uv")
            if usage.get("map") and isinstance(uv, list) and len(uv) == 2 and all(isinstance(v, int) for v in uv):
                by_pos[usage["map"], *uv].add(row["n"])
    for row in rows.values():
        usage = uses[row["key"]]
        same_cell = set()
        same_city = {}
        for obj in usage:
            uv = obj["model"].get("uv")
            if obj.get("map") and isinstance(uv, list) and len(uv) == 2 and all(isinstance(v, int) for v in uv):
                same_cell.update(by_pos[obj["map"], *uv])
                for city in cities[obj["map"], *uv]:
                    same_city[city["path"], city["map_id"]] = city
        row.update(
            definitions=usage, bindings=e1[row["key"]], same_cell=sorted(same_cell - {row["n"]}),
            cities=list(same_city.values()), named_cities=city_names[row["en"].strip().casefold()],
        )
    return rows


def sources(row):
    routes = [[name, source] for name, source, certainty in row["bindings"] if certainty == "确认"]
    direct = [f"{use['path']}:{use['line']} · #{use['id']} / {use['field']}" for use in row["definitions"]]
    result = [row["source"], f"工作词典:{row['working_line']}", *direct]
    for location in ("map:city#objective", "sheet:objective#objective_font", "sheet:score#objective_font"):
        selected = next((source for control, source in routes if control == location), None)
        if selected:
            result.append(f"E1 {location} · {selected}")
    if routes and not any(source.startswith("E1 ") for source in result):
        result.append(f"E1 {routes[0][0]} · {routes[0][1]}")
    return result


def historical_inputs(data):
    archive = {}
    names = {
        row["history"].removeprefix("独立复核 ") for row in data.values()
        if row["history"].startswith("独立复核 ")
    }
    for name in sorted(names):
        path = PROJECT / "reviews" / f"{name}.jsonl"
        for line, item in enumerate(read_jsonl(path), 1):
            n = item["n"]
            if n in data and data[n]["history"] == f"独立复核 {name}":
                archive[n] = (f"reviews/{path.name}:{line}", item)
    context_path = PROJECT / "reports/OBJ_RES01-context.jsonl"
    contexts = {item["n"]: (line, item) for line, item in enumerate(read_jsonl(context_path), 1)}
    return archive, contexts


def semantic_signature(path, field, objective_id, model):
    return path, field, int(objective_id), json.dumps(model, sort_keys=True)


def inherited(row, archive, contexts):
    n = row["n"]
    if n not in archive:
        return None
    source, item = archive[n]
    note = item["note"]
    if n in contexts:
        line, context = contexts[n]
        same_text = context["text"] == row["text"] or item.get("text") == row["text"]
        same_english = context["en"] == row["en"]
        old = {
            semantic_signature(
                ref["file"], ref["field"], ref["id"],
                yaml.safe_load("\n".join(value.strip() for value in ref["model"].splitlines())),
            )
            for ref in context["refs"]
        }
        actual = {
            semantic_signature(ref["path"], ref["field"], ref["id"], ref["model"])
            for ref in row["definitions"]
        }
        if same_text and same_english and old and old == actual:
            return (
                f"当前英中、关卡路径、目标号、字段与模型全量对照后沿用。{note}",
                [source, f"reports/OBJ_RES01-context.jsonl:{line}"],
            )
    if row["en"] not in note or not (item.get("text") == row["text"] or f"“{row['text']}”" in note):
        return None
    paths = {ref["path"] for ref in row["definitions"]}
    if paths and all(path in note for path in paths):
        return f"现行目标短文及全部直接引用仍符合原复核。{note}", [source]
    return None


def compact(value):
    return "".join(char for char in unicodedata.normalize("NFKD", value).casefold() if char.isalnum())


def city_rule(row, archive):
    if len(row["en"].split()) > 4 or not row["definitions"]:
        return None
    actual = {(ref.get("map"), tuple(ref["model"].get("uv", []))) for ref in row["definitions"]}
    matches = [
        city for city in row["cities"]
        if city["text"].strip() == row["text"] and compact(row["en"]) == compact(city["en"])
    ]
    if not actual <= {(city["map"], tuple(city["uv"])) for city in matches}:
        return None
    if len({city["n"] for city in matches}) != 1:
        return None
    original = archive.get(row["n"])
    if original is None:
        return None
    city = matches[0]
    refs = [f"{point['path']} · map_id {point['map_id']} / #{point['n']}" for point in matches]
    note = (
        f"英源“{row['en']}”和地图 #{city['n']} 的地名对应，目标文本与该城现行短名“{row['text']}”一致。"
        f"逐一按地图与格位核查 {len(row['definitions'])} 个引用，均可回对同一城市词条。"
    )
    return note, [*refs, original[0]]


def decisions(data):
    annotations = [
        row for path in (HERE / "trial.jsonl", *sorted(HERE.glob("reviewed-*.jsonl")))
        for row in read_jsonl(path)
    ]
    by_number = {row["n"]: row for row in annotations}
    require(by_number.keys() <= data.keys() and len(by_number) == len(annotations), "人工判断重复或越界")
    archive, contexts = historical_inputs(data)
    result = []
    for n, row in data.items():
        if n in by_number:
            item = dict(by_number[n])
        elif row["focus"] or row["protected"] or any(flag in row["reason"] for flag in ("筛查线索", "数字", "控件待核")):
            continue
        elif prior := inherited(row, archive, contexts):
            note, evidence = prior
            item = dict(n=n, decision="沿用", method="沿用证据", note=note, evidence=evidence)
        elif rule := city_rule(row, archive):
            note, evidence = rule
            item = dict(n=n, decision="保留", method="规则复核", note=note, evidence=evidence)
        else:
            continue
        item["evidence"] = list(dict.fromkeys(item["evidence"] + sources(row)))
        require(item["decision"] in DECISIONS and item["method"] in METHODS and bool(item["note"]), f"判断类型或依据错误 {n}")
        require((item["decision"] == "建议修改") == ("text" in item) == ("priority" in item), f"提案字段错误 {n}")
        require(row["protected"] == (item["decision"] == "保护样本"), f"保护样本误判 {n}")
        if item["decision"] == "建议修改":
            proposed = item["text"]
            require(
                item["priority"] in {"P1", "P2", "P3"} and proposed != row["text"]
                and CONTROL.findall(proposed) == CONTROL.findall(row["text"]),
                f"拟译字面或格式错误 {n}",
            )
        result.append(item)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--focus", action="store_true")
    parser.add_argument("--remaining", action="store_true")
    parser.add_argument("--findings", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    rows = collect(args.game.resolve())
    if args.ids or args.focus:
        print(jsonl(rows[n] for n in (args.ids or [n for n, row in rows.items() if row["focus"]])), end="")
        return
    if args.remaining or args.findings:
        judged = decisions(rows)
        done = {row["n"] for row in judged}
        if args.remaining:
            print(jsonl(row for n, row in rows.items() if n not in done), end="")
            return
        require(done == rows.keys(), f"尚有 {len(rows) - len(done)} 条待判断")
        path, result = HERE / "findings.jsonl", jsonl(judged)
        counts = Counter(row["decision"] for row in judged)
    else:
        path, result = HERE / "evidence.jsonl", jsonl(rows.values())
        counts = Counter(bool(row["definitions"]) for row in rows.values())
    if args.record:
        path.write_text(result, encoding="utf8", newline="\n")
    else:
        require(path.read_text(encoding="utf8") == result, f"此次复算与 {path.name} 不一致")
    print(len(rows), dict(counts))


if __name__ == "__main__":
    main()
