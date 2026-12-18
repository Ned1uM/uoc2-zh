"""Read-only triage. Never marks a row reviewed or creates an assignment."""
import argparse
import hashlib
import re
import unicodedata
from pathlib import Path
from collections import Counter

from merge import controls, parts
from prepare import W, read, lines
from project_status import load_project, require

MECHANICS = re.compile(
    r"\b(no|not|never|without|unless|before|after|until|only|must|less|more|hold|capture|"
    r"destroy|turns?|supply|losses|if|at least|at most|by turn|per turn|except|cannot)\b|n['’]t\b",
    re.I)
CJK = re.compile(r"不得|不能|无须|必须|至少|至多|最迟|少于|回合|补给|俘获|守住|占领|损失")
COMPLEX = {"objectives", "tutorial", "in_world", "scenario_data", "tooltips", "cards"}
NAMES = {"units", "cities", "hqs", "entities"}


def risk(row):
    en, text = row["en"], row["text"]
    if not text or row.get("format_flags") or (not text.strip() and text != en):
        return "P0", "空缺或格式告警"
    if en is None:
        return "P1", "联查复数主分支"
    try:
        mismatch = parts(en) != parts(text) or controls(en) != controls(text)
    except ValueError:
        return "P0", "格式串无法解析"
    if mismatch or en.count("\n") != text.count("\n") or en.endswith("\n") != text.endswith("\n"):
        return "P0", "参数、控制符或换行"
    if (parts(en) or MECHANICS.search(en) or CJK.search(text)
            or row["module"] in COMPLEX or row["module"].startswith("scenarios")):
        return "P1", "机制、条件或参数"
    if row["module"] not in NAMES and re.findall(r"\d+", en) != re.findall(r"\d+", text):
        return "P1", "数字差异待判读"
    if row["module"] not in NAMES and (re.search(r"\d|%|％", en + text) or len(en) > 140):
        return "P1", "数值或长文"
    if row.get("state") != "存疑" and row.get("zh"):
        def width(value):
            return max(sum(2 if unicodedata.east_asian_width(c) in "WF" else 1
                           for c in line) for line in value.split("\n"))
        if width(text) > max(12, 1.25 * width(row["zh"])):
            return "P2", "行宽增长，需结合界面判断"
    if row["module"] in NAMES or row.get("state") == "存疑":
        return "P3", "专名或待裁决，按需取证"
    return "P2", "普通文本，需确认语境"


def sample(task, groups, percent):
    """Only call for explicitly qualified, unchanged low-risk groups."""
    require(percent in (10, 20), "抽检比例无效")
    ids = [n for group in groups.values() for n in group]
    require(len(ids) == len(set(ids)), "样本组重叠")
    def rank(n):
        return hashlib.sha256(f"{task}/{n}".encode()).digest()
    count = max(10, (len(ids) * percent + 99) // 100)
    selected = set(sorted(ids, key=rank)[:count])
    for group in groups.values():
        if group and selected.isdisjoint(group):
            selected.add(min(group, key=rank))
    return sorted(selected)


def sample_plan(plan, rows, source, replies):
    task = plan["task"]
    subsets = plan["groups"]
    require(plan["pilot_passed"] is True and subsets and plan.get("evidence"), "缺少同类试审依据")
    inputs = {r["n"]: r for r in source}
    output = {r["n"]: r for r in replies}
    require(len(inputs) == len(source) and len(output) == len(replies)
            and inputs.keys() == output.keys(), "交付序号不一致")
    eligible = set()
    for n, item in inputs.items():
        row, answer = rows[n], output[n]
        require(all(item[key] == row[key] for key in ("k", "en", "zh")), f"来源变化 {n}")
        if (answer.get("text", item["text"]) == item["text"] == row["text"]
                and answer.get("state") in (None, "保留") and answer.get("note", "").strip()
                and row.get("state", "保留") in ("保留", "改译")
                and risk(row) == ("P2", "普通文本，需确认语境")):
            eligible.add(n)
    listed = {n for group in subsets.values() for n in group}
    require(listed <= eligible, f"不可抽检 {sorted(listed - eligible)[:10]}")
    return sample(task, subsets, plan["percent"]), sorted(inputs.keys() - listed)


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--sample", type=Path, help="已验证的原样保留项分组 JSON")
    mode.add_argument("--ids", nargs="+", type=int, help="只看指定反馈或待分析序号")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    require(0 <= args.limit <= 50, "输出上限 0–50")
    cfg, groups = load_project()
    rows = {r["n"]: r for r in read(W / "translation_status.json")["entries"]}
    if args.sample:
        plan = read(args.sample)
        task = plan["task"]
        require(re.fullmatch(r"[A-Za-z0-9_-]+", task), "任务号无效")
        queue = W / "review_queue"
        selected, mandatory = sample_plan(plan, rows, lines(queue / f"{task}.input.jsonl"),
                                           lines(queue / f"{task}.jsonl"))
        print("抽检序号", selected, "其余必查", mandatory)
        return
    done = {n for g in cfg["completed_groups"] for n in groups[g]}
    ids = set(args.ids) if args.ids else set(rows)
    require(ids <= rows.keys(), "序号不存在")
    result = []
    for n in ids:
        row = rows[n]
        level, reason = risk(row)
        if not args.ids and level != "P0" and (n in done or row["review"] not in ("待独立复核", "待裁决")):
            level, reason = "P4", "已有记录，默认跳过"
        result.append((level, n, reason))
    print("风险线索，非错误数或派工清单", dict(sorted(Counter(x[0] for x in result).items())))
    if args.ids:
        for level, n, reason in sorted(result)[:args.limit]:
            print(n, level, reason, rows[n]["review"], "冻结组已完成" if n in done else "")
    elif any(level == "P0" for level, _, _ in result):
        print("P0 待核", sorted(n for level, n, _ in result if level == "P0")[:args.limit])


if __name__ == "__main__":
    main()
