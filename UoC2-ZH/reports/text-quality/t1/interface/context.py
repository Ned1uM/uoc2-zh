"""定位 T1 界面任务的冻结词条和使用位置，检查手工判断的范围与格式。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
from string import Formatter


HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
REPORTS = QUALITY.parent
ZH = REPORTS.parent
MODULES = {"menus", "ui", "reminders", "in_world"}
DECISIONS = {"保留", "建议修改", "待补证", "沿用", "保护样本", "暂缓"}
WORKING_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
TRIAL = {4983, 4984, 4995, 5001, 5264, 5265, 5266, 5267, 6823, 6824, 6825, 6826, 6827, 6828,
         9860, 9861, 9862, 9869, 9870, 9925, 9926, 9927, 9928, 9929, 9930, 9931, 10030, 10031, 10032}
MEANING_PENDING = {5014, 5036, 9720, 9742, 9763, 9787, 9788, 9789, 9790, 9791, 9792,
                   9862, 9870, 9913, 9916, 9968, 10110, 10238, 10243, 10359}


def need(flag, message):
    if not flag:
        raise ValueError(message)


def jsonl(path):
    with path.open(encoding="utf-8-sig") as stream:
        return [json.loads(row) for row in stream if row.strip()]


def sheet(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        yield from csv.DictReader(stream)


def inputs():
    work = ZH / "working/localization/chi/strings.yml"
    need(sha256(work.read_bytes()).hexdigest() == WORKING_SHA, "工作词典与 T0 冻结版本不一致")
    selected = {row["n"]: row for row in jsonl(QUALITY / "t0/t1.input.jsonl") if row["owner"] == "interface"}
    status = json.loads((ZH / "translation_status.json").read_bytes())
    metadata = {row["n"]: row for row in status["entries"] if row["module"] in MODULES and row["en"] is not None}
    need(selected.keys() == metadata.keys() and len(selected) == 1054, "T0 与四个模块的交集有变化")
    for n, row in selected.items():
        need(all(row[field] == metadata[n][field] for field in ("k", "en", "text")), f"冻结词条有变化 #{n}")
    return metadata


def bindings(rows):
    by_key = defaultdict(list)
    selected = {row["k"].split("/", 1)[0] for row in rows.values()}
    for row in sheet(REPORTS / "layout-e1/bindings.csv"):
        if row["key"] in selected:
            by_key[row["key"]].append(row)
    return by_key


def sample_keys():
    return {row["词条 ID"] for row in sheet(ZH.parent / "UoC2-phase1/samples.csv")}


def validate(rows, complete):
    findings = jsonl(HERE / "findings.jsonl")
    keys = {row["n"] for row in findings}
    samples = sample_keys()
    need(len(keys) == len(findings) and TRIAL <= keys <= rows.keys(), "试审缺项、重复或超范围")
    need(not complete or keys == rows.keys(), "尚未逐条检查全部 1054 条")
    for finding in findings:
        n = finding["n"]
        row = rows[n]
        decision = finding["decision"]
        allowed = {"n", "decision", "note", "evidence"} | ({"text"} if decision == "建议修改" else set())
        need(set(finding) == allowed and decision in DECISIONS, f"判断字段不符 #{n}")
        need(isinstance(finding["note"], str) and finding["note"].strip(), f"缺少逐项依据 #{n}")
        need(isinstance(finding["evidence"], list) and finding["evidence"] and
             all(isinstance(source, str) and source.strip() for source in finding["evidence"]), f"找不到证据入口 #{n}")
        protected = row["k"].split("/", 1)[0] in samples
        need((decision == "保护样本") == protected, f"保护样本标记不符 #{n}")
        if decision == "建议修改":
            proposal = finding["text"]
            need(proposal and proposal != row["text"], f"没有实质提议 #{n}")
            signature = lambda text: [part[1:] for part in Formatter().parse(text) if part[1] is not None]
            need(signature(proposal) == signature(row["text"]), f"提议的占位符不同 #{n}")
    pending = {row["n"] for row in findings if row["decision"] == "待补证"}
    need(not complete or MEANING_PENDING <= pending, "语义待补证清单与逐条判断不一致")
    print(f"逐条判断 {len(keys)}/{len(rows)}；", dict(Counter(row["decision"] for row in findings)))
    print(f"待补证中的语义缺口 {len(pending & MEANING_PENDING)} 条，显示位置或触发缺口 {len(pending - MEANING_PENDING)} 条")


def show(rows, args):
    bound = bindings(rows)
    known = {row["n"] for row in jsonl(HERE / "findings.jsonl")}
    samples = sample_keys()
    for n, row in rows.items():
        if args.ids and n not in args.ids or args.module and row["module"] != args.module:
            continue
        if args.span and not args.span[0] <= n <= args.span[1] or args.pending and n in known:
            continue
        name = row["k"].split("/", 1)[0]
        tag = "样本" if name in samples else ""
        refs = bound[name]
        controls = list(dict.fromkeys(r["control"] for r in refs if r["confidence"] == "确认"))
        if args.full:
            print(n, row["k"], tag, row["source"], row["line"], repr(row["en"]), repr(row["text"]), sep=" | ")
            for ref in refs:
                print("  ", ref["confidence"], ref["control"], ref["source"], ref["condition"])
        else:
            print(n, tag or row["k"].removeprefix("id_"), repr(row["en"]), repr(row["text"]),
                  " ".join(controls[:2]) or "未确认", sep=" | ")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--module", choices=sorted(MODULES))
    parser.add_argument("--span", type=int, nargs=2)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--pending", action="store_true")
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--complete", action="store_true")
    args = parser.parse_args()
    rows = inputs()
    if args.validate or args.complete:
        validate(rows, args.complete)
    else:
        show(rows, args)
