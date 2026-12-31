"""只读复算 T4 关卡长文、战役上下文和人工判断。"""

import argparse
from collections import Counter, defaultdict
import csv
from datetime import date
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
DECISIONS = {"保留", "沿用", "建议修改", "待补证", "保护样本"}
METHODS = {"逐条复核", "规则复核", "沿用证据", "待补证", "保护样本"}
FORMAT = re.compile(r"\{[^{}]*\}|%\w|<[^<>]*>|\n|\t|//")
IDENTIFIER = re.compile(r"\bid_[A-Za-z_0-9]+\b")
NUMBER = re.compile(r"(?<![A-Za-z])\d+(?:[,.]\d+)*")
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
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, f"基线指纹变化 {path}")
    return raw


def yaml_read(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader) if path.is_file() else None


def release_dictionary(version):
    root = PROJECT / "release" / version
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf8"))
    with ZipFile(root / manifest["archive"]) as archive:
        member, = [name for name in archive.namelist() if name.endswith("/localization/chi/strings.yml")]
        raw = archive.read(member)
        require(sha256(raw).hexdigest() == manifest["yaml_sha256"], f"{version} 正式词典指纹已变化")
        return parse(raw, f"{version} 正式词典")


def baseline(game):
    manifest = (game.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    require(re.search(r'"buildid"\s+"25892462"', manifest), "原版 Build 变化")
    packages = game / "_packages"
    status = json.loads(verified(PROJECT / "translation_status.json", STATE_SHA))["entries"]
    work = parse(verified(PROJECT / "working/localization/chi/strings.yml", WORK_SHA), "现行工作稿")
    stable = release_dictionary("v1.5.3")
    older = release_dictionary("v1.5.2")
    inventory = {
        int(row["n"]): row for row in read_csv(QUALITY / "t0/inventory.csv")
        if row["group"] == "T4" and (row["module"] == "scenarios" or row["module"].startswith("scenarios_"))
    }
    originals = {}
    rows = {}
    for item in status:
        n, key = item["n"], item["k"]
        if n not in inventory:
            continue
        source = item["source"]
        if source not in originals:
            originals[source] = parse((packages / source).read_bytes(), source)
        leaf = tuple(key.split("/"))
        meta = inventory[n]
        require(work[leaf][0] == item["text"] and originals[source][leaf][0] == item["en"], f"英中值变化 #{n}")
        require((work[leaf][0] != stable[leaf][0]) == (meta["changed_work"] == "1"), f"正式稿差异变化 #{n}")
        rows[n] = dict(
            n=n, key=key, en=item["en"], text=item["text"], stable=stable[leaf][0], old_stable=older[leaf][0],
            source=f"{source}:{item['line']}", working_line=work[leaf][1], module=item["module"],
            protected=meta["protected"] == "1", focus=meta["focus"], reason=meta["reasons"], history=meta["history"],
        )
    require(set(rows) == inventory.keys() and len(rows) == 558, "关卡文案范围变化")
    require(sum(bool(row["focus"]) for row in rows.values()) == 54, "T0 变更数量变化")
    require(sum(row["protected"] for row in rows.values()) == 8, "保护样本数量变化")
    return rows, status


def identifiers(path, known, root):
    if not path.is_file():
        return []
    found = {}
    for line, content in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        for key in IDENTIFIER.findall(content.split("#", 1)[0]):
            if key in known:
                found.setdefault(key, dict(n=known[key]["n"], at=f"{path.relative_to(root).as_posix()}:{line}"))
    return list(found.values())


def episode_contexts(packages, status):
    keys = {row["k"]: row for row in status}
    all_uses = defaultdict(list)
    episodes = {}
    roots = sorted((*packages.glob("*/data/campaigns/*.usc"), *packages.glob("*/data/scenarios/*.usc")))
    for root in roots:
        root_path = root.relative_to(packages).as_posix()
        campaign_main = yaml_read(root / "main.yml") or {}
        opening = identifiers(root / "locale.yml", keys, packages)
        references = [entry for path in sorted((root / "cinematics").glob("**/*.yml"))
                      for entry in identifiers(path, keys, packages)]
        milestones = campaign_main.get("milestones") or {}
        scene_milestones = defaultdict(list)
        if isinstance(milestones, dict):
            for record in milestones.values():
                if isinstance(record, dict) and record.get("name_brief") in keys:
                    scene_milestones[record.get("scenario_name")].append(keys[record["name_brief"]]["n"])
        if opening:
            episodes[root_path] = dict(
                location=root_path, campaign=root_path, kind="战役文案", title=campaign_main.get("campaign_name"),
                player=campaign_main.get("player_faction"), opening=opening, cinematic=references,
            )
            for item in opening:
                all_uses[item["n"]].append(item | {"episode": root_path})
        for file in sorted(root.glob("scenarios/**/locale.yml")):
            main = yaml_read(file.with_name("main.yml")) or {}
            locale = yaml_read(file) or {}
            if "variants" in file.parts:
                base = file.parents[2]
                main = (yaml_read(base / "main.yml") or {}) | main
                locale = (yaml_read(base / "locale.yml") or {}) | locale
            place = file.parent.relative_to(packages).as_posix()
            explicit = identifiers(file, keys, packages)
            fields = {
                field: keys[locale[field]]["n"] for field in
                ("situation", "dispatch", "designer_notes", "scenario_name", "date")
                if isinstance(locale.get(field), str) and locale[field] in keys
            }
            if not fields and not explicit:
                continue
            for item in explicit:
                all_uses[item["n"]].append(item | {"episode": place})
            present = {entry["n"] for entry in explicit}
            if "variants" in file.parts:
                parent_refs = {item["n"]: item for item in identifiers(base / "locale.yml", keys, packages)}
                for n in set(fields.values()) - present:
                    require(n in parent_refs, f"变体字段缺少原始入口 {place} #{n}")
                    all_uses[n].append(parent_refs[n] | {"episode": place, "inherited": True})
            objectives = yaml_read(file.with_name("objectives.yml"))
            if objectives is None and "variants" in file.parts:
                objectives = yaml_read(base / "objectives.yml")
            named = [
                dict(n=keys[entry["name_brief"]]["n"], id=entry.get("id"), primary=entry.get("primary"),
                     player=entry.get("player_faction"), model=(entry.get("model") or {}).get("type"))
                for entry in objectives or [] if entry.get("name_brief") in keys
            ]
            start = main.get("start")
            episodes[place] = dict(
                location=place, campaign=root_path, kind="关卡", date=start.isoformat() if isinstance(start, date) else start,
                map=main.get("map_name"), fields=fields, objectives=named,
                milestones=scene_milestones[file.parents[2].name if "variants" in file.parts else file.parent.name],
            )
    return episodes, all_uses


def context_notes(rows):
    paths = {}
    notes = {}
    for value in rows.values():
        name = value["history"].removeprefix("独立复核 ")
        if name.startswith("R_"):
            paths[name] = PROJECT / "reviews" / f"{name}.jsonl"
    for name, path in sorted(paths.items()):
        for line, item in enumerate(read_jsonl(path), 1):
            n = item["n"]
            if n in rows and rows[n]["history"] == f"独立复核 {name}":
                notes[n] = dict(at=f"reviews/{path.name}:{line}", note=item["note"], candidate=item.get("text"))
    return notes


def collect(game):
    rows, status = baseline(game)
    episodes, uses = episode_contexts(game / "_packages", status)
    old = context_notes(rows)
    changed = [row for name in ("proposals.csv", "linked.csv") for row in read_csv(QUALITY / "t3" / name)]
    e1 = defaultdict(list)
    known = {row["key"] for row in rows.values()}
    for item in read_csv(PROJECT / "reports/layout-e1/bindings.csv"):
        if item["key"] in known:
            e1[item["key"]].append([item["control"], item["source"], item["confidence"]])
    for n, row in rows.items():
        links = [dict(n=int(p["n"]), before=p["before"], after=p["text"])
                 for p in changed if len(p["before"].strip()) >= 2
                 and p["before"] in row["text"].replace(p["text"], "")]
        row.update(uses=uses[n], e1=e1[row["key"]], old=old.get(n), t3_links=links)
    return rows, episodes


def inherited(row):
    review = row["old"]
    if not review or not row["uses"] or not any(item[2] == "确认" for item in row["e1"]):
        return None
    if row["protected"] or row["focus"] or row["t3_links"] or any(
        label in row["reason"] for label in ("筛查线索", "控件待核", "依据复用待查")
    ):
        return None
    if row["text"] != row["old_stable"] or review["candidate"] not in (None, row["text"]):
        return None
    note = review["note"].split("对照", 1)[0].strip()
    if row["key"] not in review["note"] or len(note) < 20:
        return None
    numbers = lambda text: {value.replace(",", "") for value in NUMBER.findall(text)}
    if numbers(row["en"]) - numbers(row["text"]):
        return None
    return dict(
        n=row["n"], decision="沿用", method="沿用证据", note=f"沿用已有语义审查。{note}",
        evidence=[review["at"], "reports/recheck-152/exec.md:5,228 · v1.5.2 关卡长文全文对读"],
    )


def findings(rows, paths, include_history=False):
    records = [item for path in paths for item in read_jsonl(path)]
    by_number = {row["n"]: row for row in records}
    require(by_number.keys() <= rows.keys() and len(by_number) == len(records), "审稿重复或越界")
    output = []
    for n, row in rows.items():
        if n in by_number:
            result = dict(by_number[n])
        elif include_history and (old := inherited(row)):
            result = old
        else:
            continue
        require(result["decision"] in DECISIONS and result["method"] in METHODS and result["note"], f"缺结论 #{n}")
        require(row["protected"] == (result["decision"] == "保护样本"), f"保护样本不符 #{n}")
        require((result["decision"] == "建议修改") == ("text" in result) == ("priority" in result), f"提案字段错误 #{n}")
        if "text" in result:
            proposed = result["text"]
            require(result["priority"] in {"P1", "P2", "P3"} and proposed != row["text"], f"拟译或优先级错误 #{n}")
            require(FORMAT.findall(proposed) == FORMAT.findall(row["text"]), f"换行、占位或控制符变化 #{n}")
        refs = [f"工作词典:{row['working_line']}", row["source"], *(item["at"] for item in row["uses"])]
        result["evidence"] = list(dict.fromkeys(result["evidence"] + refs))
        output.append(result)
    return output


def replay(path, content, record):
    if record:
        path.write_text(content, encoding="utf8", newline="\n")
    else:
        require(path.read_text(encoding="utf8") == content, f"复算与 {path.name} 不一致")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--game", type=Path, default=GAME)
    cli.add_argument("--ids", nargs="+", type=int)
    cli.add_argument("--campaign")
    cli.add_argument("--pilot", action="store_true")
    cli.add_argument("--remaining", action="store_true")
    cli.add_argument("--findings", action="store_true")
    cli.add_argument("--record", action="store_true")
    args = cli.parse_args()
    rows, episodes = collect(args.game.resolve())
    if args.ids:
        print(jsonl(rows[n] for n in args.ids), end="")
        return
    if args.campaign:
        matched = [episode for episode in episodes.values() if args.campaign in episode["campaign"]]
        print(jsonl(sorted(matched, key=lambda record: (record.get("date") or "", record["location"]))), end="")
        return
    if args.remaining or args.findings or args.pilot:
        pilot = [HERE / "pilot.jsonl"]
        data = findings(
            rows, pilot if args.pilot else pilot + sorted(HERE.glob("reviewed-*.jsonl")),
            include_history=not args.pilot,
        )
        handled = {row["n"] for row in data}
        if args.pilot:
            require(len(data) <= 30, "试审数量超出上限")
            print(len(data), dict(Counter(row["decision"] for row in data)))
            return
        if args.remaining:
            print(jsonl(row for n, row in rows.items() if n not in handled), end="")
            return
        require(handled == rows.keys(), f"尚有 {len(rows) - len(handled)} 条待判断")
        replay(HERE / "findings.jsonl", jsonl(data), args.record)
        print(len(data), dict(Counter(row["decision"] for row in data)))
        return
    replay(HERE / "evidence.jsonl", jsonl(rows.values()), args.record)
    replay(HERE / "campaigns.jsonl", jsonl(episodes.values()), args.record)
    print(len(rows), len(episodes), dict(Counter(bool(row["uses"]) for row in rows.values())))


if __name__ == "__main__":
    main()
