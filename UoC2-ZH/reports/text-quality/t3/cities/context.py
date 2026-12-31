"""城市复核的冻结输入、原版图元及目标格取证，默认只读。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import importlib.util
import json
import marshal
from math import sqrt
from pathlib import Path
import re
import sys
from types import CodeType, FunctionType, SimpleNamespace, MethodType
import unicodedata

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
REPORTS = QUALITY.parent
ZH = REPORTS.parent
sys.path.insert(0, str(ZH.parent / "UoC2-phase1/vendor"))
import yaml


WORK_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
STATUS_SHA = "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b"
HEX_SHA = "433bba0b5c7bb027b9badf61bb069cdaa7c0351f2c5eb6d1d78e3605e8af3aff"
IDS = set(range(788, 2760))
PRIORITY = {1439, 1548, 1553, 1669, 2107, 2354, 2383}
TRIAL = PRIORITY | {802, 903, 1068, 1162, 1206, 1227, 1246, 1323, 1427, 1856, 1859,
                    1918, 2000, 2069, 2112, 2142, 2170, 2234, 2281, 2385, 2431, 2572, 2690}
METHODS = {"保留": {"逐条复核", "规则复核"}, "沿用": {"沿用证据"}, "建议修改": {"逐条复核"},
           "待补证": {"待补证"}, "保护样本": {"保护样本"}}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, f"输入指纹变化 {path.name}")
    return raw


def inputs():
    raw = pinned(ZH / "working/localization/chi/strings.yml", WORK_SHA)
    work = yaml.load(raw, Loader=yaml.CSafeLoader)
    data = json.loads(pinned(ZH / "translation_status.json", STATUS_SHA))
    rows = {r["n"]: r for r in data["entries"] if r["module"] == "cities"}
    require(rows.keys() == IDS and all(row["text"] == work[row["k"]] for row in rows.values()), "城市编号或译文变化")
    statuses = {r["k"]: r for r in data["entries"]}
    inv = {int(r["n"]): r for r in table(QUALITY / "t0/inventory.csv") if r["module"] == "cities"}
    require(inv.keys() == IDS and all(r["path"] == rows[n]["k"] and r["group"] == "T3" for n, r in inv.items()),
            "T0 城市分组变化")
    require({n for n, r in inv.items() if r["changed_153"] == "1" or r["changed_work"] == "1"} == PRIORITY,
            "T0 七个优先城市键变化")
    return rows, statuses, {n for n, r in inv.items() if r["protected"] == "1"}


def tree(code):
    yield code
    for child in code.co_consts:
        if isinstance(child, CodeType):
            yield from tree(child)


def geometry(game):
    raw = pinned(game / "lib/tools/map/hexmap.pyc", HEX_SHA)
    require(raw[:4] == importlib.util.MAGIC_NUMBER, "请使用兼容游戏 PYC 的 CPython 3.14")
    maps = {c.co_qualname: c for c in tree(marshal.loads(raw[16:]))}
    scope = {"__builtins__": {"int": int, "divmod": divmod}}
    functions = {name: FunctionType(maps["HexMap." + name], scope)
                 for name in ("hex_move", "_x_stripe", "_y_stripe", "_coordinate_to_hex")}
    cls = maps["HexMap"]
    odd, even = [t for t in cls.co_consts if isinstance(t, tuple) and len(t) == 6 and
                 all(isinstance(p, tuple) and len(p) == 2 for p in t)]

    def for_radius(radius):
        height = radius * sqrt(3)
        spec = SimpleNamespace(_mv_jmptbl_odd=odd, _mv_jmptbl_even=even, hex_radius=radius, SQRT_3=sqrt(3),
                               diameter_34=3 * radius / 2, hex_height=height, hex_height_12=height / 2)
        for name, function in functions.items():
            setattr(spec, name, MethodType(function, spec))
        return spec._coordinate_to_hex

    require(for_radius(1)([355.99737141043687, 267.4784847037512]) == (237, 154), "但泽样本未还原原版坐标")
    require(for_radius(1)([397.89038, 324.55826]) == (265, 187), "利沃夫样本未还原原版坐标")
    return for_radius


def normalized(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if c.isalnum())


def local_spellings(game):
    root = game / "_packages/base/localization"
    return {lang: read(root / lang / "strings.yml") for lang in ("ger", "rus")}


def objective_positions(base, statuses):
    cells = defaultdict(list)
    names = defaultdict(set)
    for path in sorted(base.glob("*/data/**/objectives.yml")):
        folder = path.parent
        main = folder / "main.yml"
        root = folder.parent.parent / "main.yml" if folder.parent.name == "variants" else main
        meta = (read(root) if root.is_file() else {}) or {}
        if main != root and main.is_file():
            meta.update(read(main) or {})
        map_name, date = meta.get("map_name"), meta.get("start")
        if not map_name:
            continue
        for objective in read(path) or []:
            model = objective.get("model") or {}
            uv = model.get("uv")
            if not uv or len(uv) != 2 or not all(isinstance(x, int) for x in uv):
                continue
            for field in ("name_brief", "name_full"):
                row = statuses.get(objective.get(field))
                if row is None or not row["en"]:
                    continue
                source = f"{path.relative_to(base).as_posix()}#{objective['id']}"
                cells[map_name, tuple(uv)].append(dict(n=row["n"], field=field, en=row["en"], text=row["text"],
                    model=model.get("type"), date=str(date) if date else None, source=source))
                names[normalized(row["en"])].add(row["n"])
    return cells, names


def evidence(game, rows, statuses):
    official = read(game / "_packages/base/localization/eng/cities.yml")
    require(all(official[row["k"]] == row["en"] for row in rows.values()), "安装版英文与冻结输入有差异")
    spellings = local_spellings(game)
    base = game / "_packages"
    for_radius = geometry(game)
    cells, names = objective_positions(base, statuses)
    lookup = {row["k"]: row for row in rows.values()}
    refs, by_en, by_zh = defaultdict(list), defaultdict(set), defaultdict(set)
    controls = defaultdict(set)
    for item in table(REPORTS / "layout-e1/bindings.csv"):
        if item["key"] in lookup and item["confidence"] == "确认":
            controls[lookup[item["key"]]["n"]].add(item["control"])
    for row in rows.values():
        by_en[normalized(row["en"])].add(row["n"])
        by_zh[row["text"].strip()].add(row["n"])

    maps = {}
    for path in sorted(base.glob("*/data/maps/**/features/cities/*.yml")):
        directory = path.parents[2]
        while not (directory / "map.yml").is_file() and directory != base:
            directory = directory.parent
        require(directory != base, f"缺原版地图元数据 {path.name}")
        if directory not in maps:
            props = read(directory / "map.yml")
            maps[directory] = for_radius(props["hexmap"]["radius"])
        convert = maps[directory]
        for city in read(path) or []:
            for field in ("label", "map_editor_label"):
                row = lookup.get(city.get(field))
                if not row:
                    continue
                uv = convert(city["position"])
                refs[row["n"]].append(dict(map=directory.name, field=field, uv=uv, xy=city["position"],
                    source=f"{path.relative_to(base).as_posix()}#{city['map_id']}",
                    targets=cells[directory.name, uv]))

    result = []
    for n, row in rows.items():
        token = normalized(row["en"])
        result.append(dict(n=n, k=row["k"], en=row["en"], text=row["text"],
            refs=refs[n], controls=sorted(controls[n]), source=f"{row['source']}:{row['line']}",
            original_aliases={lang: table[row["k"]] for lang, table in spellings.items() if row["k"] in table},
            same_en=sorted(by_en[token] - {n}), same_zh=sorted(by_zh[row["text"].strip()] - {n}),
            english_target_candidates=sorted(names[token])))
    return result


def legacy_note(row):
    """返回项目已留的城市复核出处和原说明。"""
    return f"translation_status.json#{row['n']}（{row['review']}）", row["review_note"].strip()


def exact_targets(item):
    return sorted({t["n"] for ref in item["refs"] for t in ref["targets"]
                   if t["en"] != "NULL_STR" and t["text"].strip() == item["text"].strip()
                   and normalized(t["en"]) == normalized(item["en"])})


def city_inputs(item):
    uses = []
    for ref in item["refs"]:
        u, v = ref["uv"]
        display = "地图" if ref["field"] == "label" else "编辑器"
        uses.append(f"{ref['map']}[{u},{v}]（{display}）")
    return "、".join(dict.fromkeys(uses))


def validate(rows, samples, ground, complete):
    output = jsonl(HERE / "findings.jsonl")
    ids = [r["n"] for r in output]
    require(len(ids) == len(set(ids)) and set(ids) <= IDS, "逐条记录有重复或越界")
    require(not complete or ids == sorted(IDS), "逐条记录尚未按号覆盖全部城市")
    for row in output:
        n, decision = row["n"], row["decision"]
        fields = {"n", "decision", "method", "note", "evidence"}
        require(row["method"] in METHODS.get(decision, ()), f"方法与判断不符 #{n}")
        require((decision == "保护样本") == (n in samples), f"保护样本状态变化 #{n}")
        if decision == "建议修改":
            fields.update(("text", "priority"))
            require(row["priority"] in {"P1", "P2", "P3"} and row["text"].strip() and row["text"] != rows[n]["text"]
                    and not re.search(r"[\x00-\x1f]", row["text"]), f"改译内容或优先级异常 #{n}")
        require(fields == set(row) and row["note"].strip() and isinstance(row["evidence"], list) and row["evidence"]
                and all(isinstance(x, str) and x.strip() for x in row["evidence"]), f"逐条证据格式异常 #{n}")
        item = ground[n]
        require(item["controls"] and item["refs"], f"缺地图图元或 E1 绑定 #{n}")
        require(item["source"] in row["evidence"] and all(ref["source"] in row["evidence"] for ref in item["refs"]),
                f"逐条判断缺基础地图凭据 #{n}")
        if decision == "沿用":
            source, note = legacy_note(rows[n])
            require(source in row["evidence"] and note in row["note"] and rows[n]["en"] in note,
                    f"沿用项缺旧判断出处及适用原名 #{n}")
            require(city_inputs(item) in row["note"], f"沿用项缺当前地图重核 #{n}")
        if decision == "沿用" or row["method"] == "规则复核":
            require(not manual_exception(item), f"存在需单独判断的地名冲突 #{n}")
    print(len(output), "条，试审", len(TRIAL & set(ids)), "条")
    print(dict(sorted(Counter(r["decision"] for r in output).items())))
    print(dict(sorted(Counter(r["method"] for r in output).items())))


def manual_exception(item):
    return item["same_en"] or item["same_zh"] or any(
        target["en"] != "NULL_STR" and target["text"].strip() != item["text"].strip()
        for ref in item["refs"] for target in ref["targets"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--record", action="store_true", help="更新本目录的地图和目标证据台账")
    group.add_argument("--complete", action="store_true", help="逐字节核对证据台账并检查全部判断")
    group.add_argument("--validate", action="store_true")
    group.add_argument("--trial", action="store_true")
    group.add_argument("--ids", nargs="+", type=int)
    args = parser.parse_args()
    rows, statuses, protected = inputs()
    found = evidence(args.game, rows, statuses)
    if args.ids or args.trial:
        chosen = set(args.ids) if args.ids else TRIAL
        for r in found:
            if r["n"] in chosen:
                print(json.dumps(r, ensure_ascii=False))
        return
    path = HERE / "evidence.jsonl"
    body = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n" for r in found).encode()
    if args.record:
        path.write_bytes(body)
    require(path.read_bytes() == body, "地图与目标证据台账有差异")
    print("地图与目标证据", len(found), "条逐字节一致")
    if args.complete or args.validate:
        validate(rows, protected, {row["n"]: row for row in found}, args.complete)


if __name__ == "__main__":
    main()
