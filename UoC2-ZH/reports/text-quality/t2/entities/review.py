"""T2 实体词条查证。默认只读，--record 更新本目录的依据索引。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
PROJECT = HERE.parents[3]
GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
WORK_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
STATE_SHA = "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b"
ZONE = set(range(2760, 4158))
IDENTIFIER = re.compile(r"\b[A-Za-z_][A-Za-z_0-9]*\b")
MODEL_FIELDS = (
    "faction", "nationality", "flags", "movement", "equipment", "equipment_q",
    "armor_def", "armor", "artillery", "attack", "defense",
)
DECISIONS = {"保留", "沿用", "建议修改", "待补证", "保护样本"}
METHODS = {"逐条复核", "规则复核", "沿用证据", "待补证", "保护样本"}
HISTORY = ("R_ENT_GEN01", "R_EQUIP01", "R_entity_generic_types_01", "R_ENT_MISC01", "R_v120_artillery_equipment")
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT / "tools"))
from delta import parse, yaml


def require(value, note):
    if not value:
        raise ValueError(note)


def csv_read(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line.strip()]


def verified(path, fingerprint):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == fingerprint, f"冻结来源变化 {path}")
    return raw


def baseline(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    packages = game / "_packages"
    work = parse(verified(PROJECT / "working/localization/chi/strings.yml", WORK_SHA), "工作词典")
    status = json.loads(verified(PROJECT / "translation_status.json", STATE_SHA))["entries"]
    original = parse((packages / "base/localization/eng/entities.yml").read_bytes(), "原版英文实体")
    with ZipFile(PROJECT / "release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip") as archive:
        path, = [name for name in archive.namelist() if name.endswith("/localization/chi/strings.yml")]
        stable = parse(archive.read(path), "v1.5.3 正式词典")
    inventory = {int(row["n"]): row for row in csv_read(QUALITY / "t0/inventory.csv") if row["module"] == "entities"}
    result = {}
    for row in status:
        if row["module"] != "entities":
            continue
        n = row["n"]
        leaf = tuple(row["k"].split("/"))
        meta = inventory[n]
        require(work[leaf][0] == row["text"] and original[leaf][0] == row["en"], f"英中基线变化 {n}")
        require((stable[leaf][0] != row["text"]) == (meta["changed_work"] == "1"), f"正式稿差异变化 {n}")
        result[n] = dict(n=n, key=row["k"], en=row["en"], text=row["text"], stable=stable[leaf][0],
                         focus=meta["focus"], protected=meta["protected"] == "1", prior=meta["prior"],
                         e1_confirmed=int(meta["e1_confirmed"] or 0),
                         source=f"{row['source']}:{row['line']}", working_line=work[leaf][1])
    require(set(result) == inventory.keys() == ZONE, "T2 entities 序号范围变化")
    require(sum(bool(row["focus"]) for row in result.values()) == 64, "焦点范围变化")
    return result


def usages(packages, studied):
    """保存配置定义及关卡引用。文件名词缀不作为匹配条件。"""
    out = defaultdict(list)
    models = defaultdict(set)
    known_keys = {row["key"] for row in studied.values()}
    files = sorted(packages.glob("*/data/entity_types/**/*.yml"))
    for file in files:
        raw = file.read_text(encoding="utf8")
        if not known_keys.intersection(IDENTIFIER.findall(raw)):
            continue
        data = yaml.load(raw, Loader=yaml.CSafeLoader)
        fields = ({key: data[key] for key in MODEL_FIELDS if key in data} if isinstance(data, dict) else {})
        relative = file.relative_to(packages).as_posix()
        kind = file.parent.name
        for line, content in enumerate(raw.splitlines(), 1):
            for key in known_keys.intersection(IDENTIFIER.findall(content.split("#", 1)[0])):
                out[key].append(dict(path=relative, line=line, field=content.strip().split(":", 1)[0], attributes=fields))
                if kind in {"unit_types", "specialists", "generals"}:
                    models[file.stem].add(key)

    cases = defaultdict(list)
    direct = defaultdict(list)
    model_names = set(models)
    for file in sorted((*packages.glob("*/data/campaigns/**/*.yml"), *packages.glob("*/data/scenarios/**/*.yml"))):
        # Localization keys alone do not establish shared model identity across scenario overrides.
        if "localization" in file.parts:
            continue
        relative = file.relative_to(packages).as_posix()
        for no, line in enumerate(file.read_text(encoding="utf8").splitlines(), 1):
            present = set(IDENTIFIER.findall(line.split("#", 1)[0]))
            for model in present & model_names:
                cases[model].append(f"{relative}:{no}")
            for key in present & known_keys:
                direct[key].append(f"{relative}:{no}")

    by_key = defaultdict(dict)
    for model in models:
        for key in models[model]:
            by_key[key][model] = cases[model]
    return out, by_key, direct


def collect(game):
    rows = baseline(game)
    owners, cases, direct = usages(game / "_packages", rows)
    locations = defaultdict(list)
    for entry in csv_read(PROJECT / "reports/layout-e1/bindings.csv"):
        locations[entry["key"]].append([entry["control"], entry["source"], entry["confidence"]])
    for row in rows.values():
        key = row["key"]
        row.update(definitions=owners[key], scenario_refs=cases[key], direct_refs=direct[key], bindings=locations[key])
    return rows


def history_inputs():
    by_number = defaultdict(list)
    historical = PROJECT / "reviews"
    for name in HISTORY:
        path = historical / f"{name}.jsonl"
        for line, record in enumerate(read_jsonl(path), 1):
            if record["n"] in ZONE:
                by_number[record["n"]].append((name, f"reviews/{path.name}:{line}", record))
    generals = {record["n"]: record for record in read_jsonl(PROJECT / "reports/ENT_GEN01-context.jsonl")}
    return by_number, generals


def report_sources(row):
    sources = [row["source"], f"工作词典:{row['working_line']}"]
    sources.extend(f"{item['path']}:{item['line']} · {item['field']}" for item in row["definitions"])
    confirmed = [item for item in row["bindings"] if item[2] == "确认"]
    if confirmed:
        sources.append(f"E1 {confirmed[0][0]} · {confirmed[0][1]}")
    sources.extend(row["direct_refs"][:1])
    return sources


def historical(row, evidence, gens):
    """继承逐键旧审的语义依据，同时核对当前使用对象、资源、英中值。"""
    if row["focus"]:
        return None
    for name, source, record in evidence:
        current = row["text"]
        judgement = record["note"]
        refs = {item["path"] for item in row["definitions"]}
        comparison = record.get("text") == current or current in judgement
        if name == "R_ENT_GEN01":
            old = gens.get(row["n"])
            if old and old["en"] == row["en"] and refs == set(old["refs"]) and (comparison or old["text"] == current):
                note = f"沿用已核将领名称。现行“{current}”与同一将领资源的原文及配套长短名相符。{judgement}"
                return note, [source, f"reports/ENT_GEN01-context.jsonl · {row['n']}"]
        elif comparison and row["en"] in judgement:
            matching = [item for item in row["definitions"] if item["path"] in judgement]
            if matching:
                def signature(item):
                    attributes = item["attributes"]
                    return (item["path"].split("/")[-2], item["field"], tuple(attributes.get("flags", ())),
                            attributes.get("movement"), attributes.get("equipment"), attributes.get("equipment_q"))

                originals = {signature(item) for item in matching}
                if all(signature(item) in originals for item in row["definitions"]):
                    note = f"对照现行用字及全部挂接的类别、装备和旗标后沿用。{judgement}"
                    return note, [source]
            elif not refs and row["e1_confirmed"] and name == "R_ENT_MISC01":
                note = f"按已确认控件中的原标签及现行译文沿用旧复核。{judgement}"
                return note, [source]
    return None


def findings(data):
    annotations = [item for path in sorted(HERE.glob("reviewed-*.jsonl")) for item in read_jsonl(path)]
    annotations.extend(read_jsonl(HERE / "trial.jsonl"))
    known = {item["n"]: item for item in annotations}
    require(known.keys() <= data.keys() and len(known) == len(annotations), "人工判断重复或越界")
    original, gens = history_inputs()
    report = []
    for n, row in data.items():
        intro = report_sources(row)
        if n in known:
            result = dict(known[n])
            result["evidence"] = list(dict.fromkeys(result["evidence"] + intro))
        elif row["protected"]:
            result = dict(n=n, decision="保护样本", method="保护样本",
                          note=f"T0 标记的确认用语“{row['text']}”，维持已确认控件的现行称呼。", evidence=intro)
        elif previous := historical(row, original[n], gens):
            note, refs = previous
            result = dict(n=n, decision="沿用", method="沿用证据", note=note, evidence=intro + refs)
        else:
            continue
        require(result["decision"] in DECISIONS and result["method"] in METHODS, f"判断类型错误 {n}")
        require(bool(result["note"] and result["evidence"]), f"缺判断依据 {n}")
        require((result["decision"] == "建议修改") == ("text" in result) == ("priority" in result), f"拟译字段异常 {n}")
        if "text" in result:
            require(not row["protected"] and result["priority"] in {"P1", "P2", "P3"}
                    and result["text"] != row["text"] and result["text"].count("\n") == row["text"].count("\n"),
                    f"建议未改变文本或格式变化 {n}")
        report.append(result)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--focus", action="store_true")
    parser.add_argument("--remaining", action="store_true")
    parser.add_argument("--findings", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    data = collect(args.game.resolve())
    if args.ids or args.focus:
        result = [data[n] for n in args.ids] if args.ids else [row for row in data.values() if row["focus"]]
        print(jsonl(result), end="")
        return
    if args.findings or args.remaining:
        outcomes = findings(data)
        closed = {r["n"] for r in outcomes}
        if args.remaining:
            print(jsonl(row for n, row in data.items() if n not in closed), end="")
            return
        require(closed == data.keys(), f"尚有 {len(data)-len(closed)} 个实体词条待判断")
        target = HERE / "findings.jsonl"
        report = jsonl(outcomes)
    else:
        target = HERE / "evidence.jsonl"
        report = jsonl(data.values())
    if args.record:
        target.write_text(report, encoding="utf8", newline="\n")
    else:
        require(target.read_text(encoding="utf8") == report, "实体证据索引与本次原版复算不一致")
    counts = Counter(r["decision"] for r in outcomes) if args.findings else Counter(bool(row["definitions"]) for row in data.values())
    print(len(data), dict(counts))


if __name__ == "__main__":
    main()
