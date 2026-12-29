"""定位 T2 司令部原名、工作译名、游戏名册和部署，校验独立复核记录。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
REPORTS = QUALITY.parent
ZH = REPORTS.parent
REPO = ZH.parent
sys.path.insert(0, str(REPO / "UoC2-phase1/vendor"))
import yaml


WORK_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
STATUS_SHA = "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b"
IDS = set(range(4158, 4982))
FIELDS = ("name_brief", "name_full", "name_super_brief")
TRIAL = {4158, 4178, 4190, 4197, 4215, 4280, 4326, 4333, 4378, 4379, 4449,
         4456, 4468, 4539, 4541, 4614, 4638, 4660, 4663, 4670, 4691, 4708,
         4709, 4742, 4763, 4846, 4856, 4952, 4971, 4981}
METHODS = {
    "保留": {"逐条复核", "规则复核"}, "沿用": {"沿用证据"}, "建议修改": {"逐条复核"},
    "待补证": {"待补证"}, "保护样本": {"保护样本"},
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(row) for row in stream if row.strip()]


def pinned(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, f"冻结输入变化 {path.name}")
    return raw


def corpus():
    work = yaml.load(pinned(ZH / "working/localization/chi/strings.yml", WORK_SHA), Loader=yaml.CSafeLoader)
    status = json.loads(pinned(ZH / "translation_status.json", STATUS_SHA))
    rows = {r["n"]: r for r in status["entries"] if r["module"] == "hqs"}
    require(rows.keys() == IDS, "现役司令部条目范围变更")
    require(all(work[r["k"]] == r["text"] for r in rows.values()), "工作稿与状态快照词条不符")
    inventory = {int(x["n"]): x for x in csv_rows(QUALITY / "t0/inventory.csv") if x["module"] == "hqs"}
    require(inventory.keys() == IDS and all(inventory[n]["path"] == r["k"] and inventory[n]["group"] == "T2"
                                           for n, r in rows.items()), "T0 归属变化")
    protected = {n for n, x in inventory.items() if x["protected"] == "1"}
    return rows, protected


def game_context(game, rows):
    base = game / "_packages"
    official = yaml.load((base / "base/localization/eng/hqs.yml").read_bytes(), Loader=yaml.CSafeLoader)
    require(all(official[r["k"]] == r["en"] for r in rows.values()), "原版英文与冻结语料不符")
    paths = sorted(base.glob("*/data/**/hqs.yml"))
    tables = {}
    for path in paths:
        table = yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader) or []
        require(isinstance(table, list), f"司令部表结构变更 {path.name}")
        tables[path] = {r["id"]: r for r in table}
        require(len(tables[path]) == len(table), f"出现重复司令部 ID {path.relative_to(base)}")

    index = defaultdict(list)
    for path, table in tables.items():
        doc = next((p for p in path.parents if p.suffix == ".usc"), None)
        if doc is None:
            continue
        roster_path = doc / "hqs.yml"
        roster = tables.get(roster_path, {})
        for uid, raw in table.items():
            identity = roster.get(uid, {})
            roles = {role: identity.get(role) for role in FIELDS}
            keys = set(roles.values())
            keys.update(raw.get(role) for role in FIELDS)
            for key in sorted(k for k in keys if k):
                index[key].append(dict(source=f"{path.relative_to(base).as_posix()}#{uid}",
                    roster=f"{roster_path.relative_to(base).as_posix()}#{uid}" if identity else None,
                    used=list(role for role in FIELDS if roles[role] == key), fields=roles,
                    raw_brief=raw.get("name_brief"), nation=identity.get("nationality"),
                    xs=identity.get("number_of_xs"), general=raw.get("general"), uv=raw.get("uv"),
                    template=raw.get("template"), catalogue=path == roster_path))
    return index


def validate(rows, protected, complete, refs=None):
    output = jsonl(HERE / "findings.jsonl")
    ids = {r["n"] for r in output}
    require(len(ids) == len(output) and ids <= IDS, "分片重复编号或越界")
    require(not complete or ids == IDS, "司令部结论未覆盖全组")
    for r in output:
        n, decision, method = r["n"], r["decision"], r["method"]
        require(method in METHODS.get(decision, ()), f"判定方法不符 #{n}")
        require((decision == "保护样本") == (n in protected), f"样本保护标记不符 #{n}")
        fields = {"n", "decision", "method", "note", "evidence"}
        if decision == "建议修改":
            fields |= {"text", "priority"}
            before, after = rows[n]["text"], r["text"]
            require(isinstance(after, str) and after.strip() and after != before, f"无有效改译 #{n}")
            require(r["priority"] in {"P1", "P2", "P3"}, f"优先级无效 #{n}")
            require(not re.search(r"[\x00-\x1f]", after), f"改译包含控制字符 #{n}")
        require(set(r) == fields and r["note"].strip() and isinstance(r["evidence"], list) and r["evidence"]
                and all(isinstance(x, str) and x.strip() for x in r["evidence"]), f"依据字段不完整 #{n}")
    print(f"司令部复核 {len(ids)}/{len(IDS)}　试审 {len(ids & TRIAL)}/{len(TRIAL)}")
    for field in ("decision", "method"):
        print(dict(sorted(Counter(r[field] for r in output).items())))
    if refs is not None:
        history = {r["n"]: r for r in jsonl(REPORTS / "hq-super-brief-01-context.jsonl")}
        inherited = [r["n"] for r in output if r["decision"] == "沿用"]
        for n in inherited:
            row, old = rows[n], history[n]
            key = row["k"]
            require((key, row["en"], row["text"]) == (old["key"], old["en"], old["text"]), f"旧证原值变化 #{n}")
            uses = [r for r in refs[key] if "name_super_brief" in r["used"]]
            paired = {r["fields"]["name_brief"] for r in uses if r["catalogue"]}
            require(any(not r["catalogue"] for r in uses) and paired & {r["brief_key"] for r in old["refs"]},
                    f"旧证无同一名册配对或当前部署 #{n}")
        print(f"沿用证据与当前部署关联一致 {len(inherited)} 条")


def proposal_combinations(rows, refs):
    pending = {r["n"]: r["text"] for r in jsonl(HERE / "findings.jsonl") if r["decision"] == "建议修改"}
    by_key = {r["k"]: r for r in rows.values()}
    old = {r["k"]: r["text"] for r in rows.values()}
    new = old | {rows[n]["k"]: text for n, text in pending.items()}
    status = json.loads(pinned(ZH / "translation_status.json", STATUS_SHA))
    upgrade, = (r["text"] for r in status["entries"] if r["k"] == "id_hq_upgrade_title")
    combined = {}
    for n in pending:
        for ref in refs[rows[n]["k"]]:
            if ref["catalogue"] or not ref["roster"] or not ref["used"]:
                continue
            key = tuple(ref["fields"][field] for field in FIELDS)
            entry = combined.setdefault(key, {"rows": set(), "sources": [], "nation": ref["nation"]})
            entry["rows"].add(n)
            if ref["source"] not in entry["sources"]:
                entry["sources"].append(ref["source"])
    require({n for group in combined.values() for n in group["rows"]} == pending.keys(), "改译缺部署组合")
    for keys, group in sorted(combined.items(), key=lambda x: min(x[1]["rows"])):
        brief_key, full_key, super_key = keys
        def display(values):
            brief = values[brief_key]
            return dict(brief=brief, detail=values[full_key or brief_key], selector=values[super_key][:3],
                        map_name=brief[:15], upgrade=upgrade.format(brief),
                        super_brief_value=values[super_key])
        print(json.dumps(dict(rows=sorted(group["rows"]), nation=group["nation"],
                              label_ids=[by_key[k]["n"] if k else None for k in keys],
                              sources=group["sources"], before=display(old), after=display(new)),
                         ensure_ascii=False))


def show(rows, protected, refs, args):
    by_key = {r["k"]: r for r in rows.values()}
    bindings = defaultdict(set)
    for b in csv_rows(REPORTS / "layout-e1/bindings.csv"):
        if b["key"] in by_key and b["confidence"] == "确认":
            bindings[b["key"]].add(b["control"])
    selected = TRIAL if args.trial else set(args.ids or rows)
    for n, row in rows.items():
        if n not in selected or args.span and not args.span[0] <= n <= args.span[1]:
            continue
        key = row["k"]
        short = "极短" if "_super_brief_" in key else "完整" if "_full_" in key else "常规"
        print(f"{n} | {short}{'样本' if n in protected else ''} | {row['en']!r} → {row['text']!r}"
              f" | {' '.join(sorted(bindings[key])) if args.full else len(bindings[key])}")
        if args.full:
            print(f"    {key}  {row['source']}:{row['line']}  {row.get('review')}")
        if not refs:
            continue
        uses = refs.get(key, [])
        types = sorted({(r["nation"] or "?", r["xs"] or 0, tuple(
            (field, by_key.get(k, {}).get("n", 0)) for field, k in r["fields"].items() if k))
                        for r in uses})
        print(f"    名册与部署引用 {len(uses)}｜国别、×数、各名序号 {types}")
        if args.full:
            for ref in uses[:args.limit]:
                print("    ", json.dumps(ref, ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--span", type=int, nargs=2)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--trial", action="store_true")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--limit", type=int, default=4)
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--complete", action="store_true")
    parser.add_argument("--combos", action="store_true", help="打印改译涉及的名册组合和各入口字符串")
    args = parser.parse_args()
    rows, protected = corpus()
    refs = game_context(args.game, rows) if args.game else None
    if args.validate or args.complete:
        validate(rows, protected, args.complete, refs)
    else:
        if args.combos:
            require(refs is not None, "--combos 需要 --game")
            proposal_combinations(rows, refs)
        else:
            show(rows, protected, refs, args)


if __name__ == "__main__":
    main()
