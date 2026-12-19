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


def name_matches(row, anchor, kind, *, checked_here=False):
    """Compare against a separate accepted example, never certify a translation."""
    if (risk(row)[0] != "P3" or row["module"] not in NAMES
            or row.get("review") != "待独立复核" or anchor.get("format_flags")
            or anchor.get("state") in ("存疑", "暂无法处理")
            or not (checked_here or anchor.get("review", "").startswith(("独立复核 ", "规则复核 ", "试译已确认")))):
        return False
    en, text = row["en"], row["text"]
    if len(en) > 60 or not en.strip() or re.search(r"[/\\%％\n{};；]", en + text):
        return False
    if re.findall(r"\d+", en) != re.findall(r"\d+", text):
        return False
    if kind == "same":
        return (en, text) == (anchor["en"], anchor["text"])
    if kind != "number" or row["module"] not in ("units", "hqs") or row["module"] != anchor["module"]:
        return False

    def pattern(item):
        a, b = item["en"], item["text"]
        numbers = re.findall(r"\d+", a)
        if (len(numbers) != 1 or numbers != re.findall(r"\d+", b)
                or not re.match(r"^第\d+[^\d]+$", b) or re.search(r"[()（）]", a + b)):
            return None
        return tuple(re.sub(r"\d+", "#", s) for s in (a, b))

    template = pattern(row)
    return template is not None and template == pattern(anchor)


def verified_names(plan, rows, inputs, unchanged, listed):
    rules = plan.get("rules", {})
    if not rules:
        return set()
    evidence = (W / plan["evidence"]).resolve()
    require(evidence.is_relative_to((W / "reports").resolve()) and evidence.is_file()
            and evidence.stat().st_size > 0, "专名试审报告缺失")
    require(rules.keys() <= plan["groups"].keys(), "规则与分组不匹配")
    eligible = set()
    for group, rule in rules.items():
        ref = rule["anchor"]
        kind = rule["kind"]
        require(type(ref) is int and ref in rows and ref not in listed and rule["context"].strip(),
                "对照项须有语境并排除在抽样池之外")
        local = ref in inputs
        if local:
            require(rule.get("anchor_checked") is True and ref in unchanged
                    and rows[ref].get("review") == "待独立复核" and risk(rows[ref])[0] == "P3",
                    f"同批对照项须全查并确认原样保留 {ref}")
        require(kind == "same" or (kind == "number" and plan["percent"] == 20), "番号须抽检 20%")
        for n in plan["groups"][group]:
            require(n in inputs and name_matches(rows[n], rows[ref], kind, checked_here=local), f"专名需全查 {n}")
            eligible.add(n)
    return eligible


def sample_plan(plan, rows, source, replies):
    task = plan["task"]
    subsets = plan["groups"]
    require(plan["pilot_passed"] is True and subsets and str(plan.get("evidence") or "").strip(), "缺少同类试审依据")
    inputs = {r["n"]: r for r in source}
    output = {r["n"]: r for r in replies}
    require(len(inputs) == len(source) and len(output) == len(replies)
            and inputs.keys() == output.keys(), "交付序号不一致")
    unchanged = set()
    for n, item in inputs.items():
        row, answer = rows[n], output[n]
        require(all(item[key] == row[key] for key in ("k", "en", "zh")), f"来源变化 {n}")
        if (answer.get("text", item["text"]) == item["text"] == row["text"]
                and answer.get("state") in (None, "保留") and answer.get("note", "").strip()
                and row.get("state", "保留") in ("保留", "改译")):
            unchanged.add(n)
    require(all(isinstance(group, list) and group for group in subsets.values()), "抽样分组为空或类型有误")
    listed = {n for group in subsets.values() for n in group}
    require(all(type(n) is int for n in listed), "抽检序号无效")
    names = verified_names(plan, rows, inputs, unchanged, listed)
    eligible = {n for n in unchanged if n in names or risk(rows[n]) == ("P2", "普通文本，需确认语境")}
    require(listed <= eligible, f"不可抽检 {sorted(listed - eligible)[:10]}")
    return sample(task, subsets, plan["percent"]), sorted(inputs.keys() - listed)


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--sample", type=Path, help="已验证的原样保留项分组 JSON")
    mode.add_argument("--remaining", action="store_true", help="按模块汇总待独立复核及待裁决，不派工")
    mode.add_argument("--lookup", help="按键、英文、官方中文或最新译文查找")
    mode.add_argument("--ids", nargs="+", type=int, help="只看指定反馈或待分析序号")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()
    require(0 <= args.limit <= 50, "输出上限 0–50")
    cfg, groups = load_project()
    from review_cycle import snapshot
    rows, _, _ = snapshot()
    assigned = {r["n"] for f in (W/"review_queue").glob("*.input.jsonl") for r in lines(f)}
    if args.lookup is not None:
        require(args.lookup.strip(), "查找内容不能为空")
        hits = [r for r in rows.values() if any(args.lookup.casefold() in (r[k] or "").casefold()
                for k in ("k","en","zh","text"))]
        print("匹配", len(hits))
        for r in hits[:args.limit]:
            print(r["n"],r["k"],r["review"],r["text"],r["review_note"])
        return
    if args.remaining:
        pending = Counter(r["module"] for r in rows.values() if r["review"] == "待独立复核" and r["n"] not in assigned)
        held = Counter(r["module"] for r in rows.values() if r["review"] == "待裁决")
        print("待独立复核（排除已派）", pending.total(), "待裁决", held.total(), "（按状态互斥，待裁决中含已有复核记录的条目）")
        for module, _ in (pending + held).most_common(args.limit):
            print(module, pending[module], held[module])
        return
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
        if not args.ids and level != "P0" and (n in assigned or n in done or row["review"] not in ("待独立复核", "待裁决")):
            level, reason = "P4", "已有记录，默认跳过"
        result.append((level, n, reason))
    print("风险线索，非错误数或派工清单", dict(sorted(Counter(x[0] for x in result).items())))
    if args.ids:
        for level, n, reason in sorted(result)[:args.limit]:
            print(n, level, reason, rows[n]["review"], "冻结组已完成" if n in done else "", rows[n]["text"], rows[n]["review_note"])
    elif any(level == "P0" for level, _, _ in result):
        print("P0 待核", sorted(n for level, n, _ in result if level == "P0")[:args.limit])


if __name__ == "__main__":
    main()
