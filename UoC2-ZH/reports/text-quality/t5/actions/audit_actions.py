"""复算 T5 操作语义跨模块复核使用的内存叠加稿。"""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
PROJECT = HERE.parents[3]
WORK_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
STATUS_SHA = "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b"
LAYERS = {
    "t1/proposals.csv": 152, "t2/proposals.csv": 187, "t3/proposals.csv": 55,
    "t3/linked.csv": 6, "t4/proposals.csv": 133, "t4/linked.csv": 37,
}
DECISIONS = {"建议修改", "保留", "待补证"}
FIELDS = ("n", "decision", "priority", "text", "reason", "evidence")
TOKENS = re.compile(r"\{[^{}]*\}|%\w|<[^<>]*>|\n|\t|//")
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT.parent / "UoC2-phase1/vendor"))
import yaml


def need(value, message):
    if not value:
        raise ValueError(message)


def checked(path, expected):
    raw = path.read_bytes()
    need(sha256(raw).hexdigest() == expected, f"冻结稿指纹变化：{path.name}")
    return raw


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def value_for(dictionary, key):
    top, slash, subkey = key.partition("/")
    value = dictionary[top]
    return value[subkey] if slash else value


def snapshot():
    raw = checked(PROJECT / "translation_status.json", STATUS_SHA)
    entries = {rec["n"]: rec for rec in json.loads(raw)["entries"]}
    work_raw = checked(PROJECT / "working/localization/chi/strings.yml", WORK_SHA)
    dictionary = yaml.load(work_raw, Loader=yaml.CSafeLoader)
    need(len(entries) == 16841, "翻译状态编号范围变化")
    need(all(value_for(dictionary, row["k"]) == row["text"] for row in entries.values()), "状态与工作稿文本不一致")
    stages = {}
    for layer, count in LAYERS.items():
        proposals = read_csv(QUALITY / layer)
        need(len(proposals) == count, f"{layer} 范围变化")
        for proposal in proposals:
            n = int(proposal["n"])
            row = entries[n]
            need(n not in stages and row["k"] == proposal["k"] and row["text"] == proposal["before"],
                 f"{layer} #{n} 重复、变更前文本或键名不符")
            need(proposal["text"].strip() and proposal["text"] != row["text"], f"{layer} #{n} 缺实际改译")
            stages[n] = layer
            row["text"] = proposal["text"]
    need(len(stages) == 570, "叠加条数变化")
    return entries, stages


def validate(path, entries, maximum=None):
    recorded = read_csv(path)
    seen = set()
    for row in recorded:
        n = int(row["n"])
        need(tuple(row) == FIELDS and n in entries and n not in seen, f"表结构、编号或重复项异常 #{n}")
        seen.add(n)
        decision, priority, text = (row[key] for key in ("decision", "priority", "text"))
        need(decision in DECISIONS and row["reason"].strip() and row["evidence"].strip(), f"缺裁决或依据 #{n}")
        if decision == "建议修改":
            current = entries[n]["text"]
            need(text.strip() and text != current and priority in {"P1", "P2", "P3"}, f"缺改译或优先级 #{n}")
            need(TOKENS.findall(text) == TOKENS.findall(current), f"控制符、换行或参数变化 #{n}")
        else:
            need(not text and not priority, f"非改译项出现候选 #{n}")
    if maximum is not None:
        need(len(recorded) <= maximum, "试审范围超出上限")
    return Counter(row["decision"] for row in recorded)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    view = cli.add_mutually_exclusive_group()
    view.add_argument("--ids", type=int, nargs="+")
    view.add_argument("--pilot", action="store_true")
    view.add_argument("--decisions", action="store_true")
    args = cli.parse_args()
    rows, stages = snapshot()
    if args.ids:
        for n in args.ids:
            print(json.dumps(rows[n] | {"stage": stages.get(n)}, ensure_ascii=False))
    elif args.pilot or args.decisions:
        print(dict(validate(HERE / ("pilot.csv" if args.pilot else "decisions.csv"), rows, 30 if args.pilot else None)))
    else:
        print(f"冻结 {len(rows)} 项，内存叠加 {len(stages)} 项")


if __name__ == "__main__":
    main()
