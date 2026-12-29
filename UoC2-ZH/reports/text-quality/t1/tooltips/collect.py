"""组装 T1 tooltips 逐条结果，只在 --record 时写 findings.jsonl。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[3]
PACKAGES = Path("E:/Steam/steamapps/common/Unity of Command 2/_packages")
DICTIONARY_SHA = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"
sys.dont_write_bytecode = True
sys.path.insert(0, str(PROJECT / "tools"))
from delta import parse, yaml


EXCLUDED = {8344, 8345}
MILESTONES = set(range(8889, 9189))
DECISIONS = {"保留", "建议修改", "待补证", "沿用", "保护样本", "暂缓"}
SHORT_REVIEW = (7956, 8258)
PLACEHOLDER = re.compile(r"\{[^{}]*\}|\bNUM\b")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines() if line]


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def read_yaml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def evidence(*sources):
    return "；".join(dict.fromkeys(filter(None, sources)))


def clip(text, width=52):
    value = " ".join(text.split())
    return value if len(value) <= width else value[:width] + "…"


def direct_decisions():
    rows = [row for name in ("pilot.jsonl", "focused.jsonl") for row in read_jsonl(HERE / name)]
    out = {row["n"]: row for row in rows}
    if len(out) != len(rows) or set(out) & (EXCLUDED | MILESTONES):
        raise ValueError("重复判断或越过专家范围")
    return out


def terrain_movement(row, packages, common_evidence):
    match = re.match(r"id_super_tooltip_sheet_items_([A-Z]+)_", row["k"])
    if not match:
        return None
    code = match[1]
    file = packages / "base/config/terrain" / f"t_{code}.yml"
    if not file.is_file():
        return None
    move = read_yaml(file)["movement"]
    source = f"base/config/terrain/{file.name} movement"
    roles = {"infantry": "infantry", "mobile units": "mobile", "supply and HQs": "supply"}
    zh_roles = {"infantry": "步兵", "mobile": "机动", "supply": "补给和司令部", "mountain": "山地单位"}
    raw = row["en"].strip()
    cost = re.search(r"(?:(\d+) MP/hex|(A|X) \(.+?\)) for (infantry|mobile units|supply and HQs)", raw)
    if cost:
        field, expected = roles[cost[3]], cost[1] or cost[2]
        if str(move.get(field)) == expected and expected in row["text"] and zh_roles[field] in row["text"]:
            return "保留", f"按 {code} 的 {field} 核对每格移动成本 {expected}。提示“{row['text'].strip()}”与实际参数一致。", evidence(common_evidence, source)
        return "待补证", f"{code}/{field} 的原版移动参数为 {move.get(field)}，英文提示写 {expected}。须核实天气及目标格覆盖再定。", evidence(common_evidence, source)
    weather = re.search(r"\+(\d+) MP in mud( and snow)?", raw)
    if weather:
        fields = ("penalty_mud", "penalty_snow") if weather[2] else ("penalty_mud",)
        if all(move.get(f) == int(weather[1]) for f in fields) and f"+{weather[1]}" in row["text"]:
            return "保留", f"{code} 的 {', '.join(fields)} 各增加 {weather[1]} MP。此为天气增量，不是入格总移动消耗。", evidence(common_evidence, source)
    return None


SHORT_CONTEXT = (
    (7956, 7994, "胜负页统计标签", "game_world/ctrl.pyc:3089–3221"),
    (7995, 8025, "游戏底栏按钮及状态", "base/config/ui/yml/gamebar.yml"),
    (8026, 8041, "战役视图、侧栏或牌组入口", "main_screen/campaign_ctrl.pyc"),
    (8042, 8076, "司令部行动或战区支援标签", "base/config/tooltips.yml"),
    (8077, 8137, "单位／战斗面板栏位或状态", "common/tooltips.pyc:89–115"),
    (8138, 8177, "地形、格边、补给或天气图例", "common/tooltips.pyc:121–149"),
    (8178, 8195, "主菜单或选项控件标签", "main_screen/ctrl.pyc"),
    (8196, 8201, "卡牌面或卡槽标签", "base/config/tooltips.yml"),
    (8202, 8258, "司令部详情、分支、专精及升级控件", "base/config/tooltips.yml"),
)


def short_label(row, trace, meta, common_evidence):
    start, end, group, origin = next(group for group in SHORT_CONTEXT if group[0] <= row["n"] <= group[1])
    uid = trace["control"]
    proof = evidence(common_evidence, origin, "recheck-152/exec.md · 7956–8283")
    if not int(meta["e1_confirmed"] or 0):
        return "待补证", f"英中已对读为{group}“{row['text']}”。目前只找到可能调用或引用，尚不能确认实际出现的控件。", proof
    decision = "沿用" if meta["changed_153"] == meta["changed_work"] == "0" else "保留"
    return decision, f"在 {uid} 对照 {row['en']} 与实词典“{row['text']}”。这是{group}的短称，条件与说明由相邻长提示给出。", proof


def pending(row, meta, common_evidence):
    key = row["k"]
    if (not int(meta["e1_confirmed"] or 0)):
        reason = "原文和工作词典已对照，实际触发或绘制位置仍未闭合。"
    elif any(t in key for t in ("_disabled", "not_possible", "failed", "_details", "_bullet")):
        reason = "E1 提供了提示入口。仍需对照本条成立的条件、失败分支或相邻说明。"
    elif "{}" in row["en"] or "{" in row["en"]:
        reason = "静态串可定位，仍需核对各实参的类型、方向与显示条件。"
    else:
        reason = "已定位底本文本及调用索引，尚无本轮能给出判定的逐条机制或语境依据。"
    return "待补证", f"{reason} 当前相关文字为“{clip(row['text'])}”。", common_evidence


def build(packages=PACKAGES):
    working = (PROJECT / "working/localization/chi/strings.yml").read_bytes()
    if sha256(working).hexdigest() != DICTIONARY_SHA:
        raise ValueError("工作词典已变化")
    translated = parse(working, "T1 工作词典")
    english_path = packages / "base/localization/eng/tooltips.yml"
    original = parse(english_path.read_bytes(), "原版英文工具提示")
    status = json.loads((PROJECT / "translation_status.json").read_text(encoding="utf8"))["entries"]
    scope = [r for r in status if r["module"] == "tooltips" and r["n"] not in EXCLUDED | MILESTONES]
    t0 = {int(r["n"]): r for r in read_csv(HERE.parents[1] / "t0/inventory.csv") if r["module"] == "tooltips"}
    traces = defaultdict(list)
    for row in read_csv(PROJECT / "reports/layout-e1/bindings.csv"):
        traces[row["key"]].append(row)
    if len(scope) != 1084 or {r["n"] for r in scope} != t0.keys() - EXCLUDED - MILESTONES:
        raise ValueError("T0 分派范围变化")
    manual = direct_decisions()
    result = []
    for row in scope:
        n, k = row["n"], row["k"]
        leaf = tuple(k.split("/"))
        if row["text"] != translated[leaf][0] or row["en"] != original[leaf][0]:
            raise ValueError(f"原文或工作词典状态变化 {n} {k}")
        meta = t0[n]
        visible = traces.get(k) or traces.get(leaf[0]) or [{"control": "未闭合", "source": ""}]
        trace = visible[0]
        source = evidence(f"{row['source']}:{row['line']}", f"工作词典:{translated[leaf][1]}",
                          f"E1 {trace['control']} {trace['source']}")
        if n in manual:
            record = dict(manual[n])
            record["evidence"] = evidence(record["evidence"], source)
        else:
            if SHORT_REVIEW[0] <= n <= SHORT_REVIEW[1]:
                decision, note, proof = short_label(row, trace, meta, source)
            else:
                decision, note, proof = terrain_movement(row, packages, source) or pending(row, meta, source)
            record = dict(n=n, decision=decision, note=note, evidence=proof)
        if meta["protected"] == "1":
            record["decision"] = "保护样本"
            record.pop("text", None)
        if record["decision"] not in DECISIONS or not record["note"] or not record["evidence"]:
            raise ValueError(f"判断字段异常 {n}")
        if (record["decision"] == "建议修改") != ("text" in record):
            raise ValueError(f"拟译字段异常 {n}")
        if "text" in record and (
            record["text"].count("\n") != row["text"].count("\n")
            or PLACEHOLDER.findall(record["text"]) != PLACEHOLDER.findall(row["text"])
            or bool(record["text"].startswith(" •")) != bool(row["text"].startswith(" •"))
        ):
            raise ValueError(f"拟译字段或换行异常 {n}")
        result.append(record)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    rows = build()
    data = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    out = HERE / "findings.jsonl"
    if args.record:
        out.write_text(data, encoding="utf8", newline="\n")
    elif out.read_text(encoding="utf8") != data:
        raise ValueError("逐条记录与本次复核汇总不一致")
    print(len(rows), dict(Counter(row["decision"] for row in rows)))


if __name__ == "__main__":
    main()
