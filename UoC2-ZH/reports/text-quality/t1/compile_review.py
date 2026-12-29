"""Resolve T1 opinions, verify structure, and produce reports outside the active queue."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import sys

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR.parent))
from baseline import (BASE, BUILD, STATUS, WORK, PINS, STAGE, sha, sheet, table, read, js, outputs,
                      require, parts, controls)
from t1_decisions import adjudicate, NO_RETREAT
from t1_confirmed import SAMPLES, CLOSED, APPROVED, evidence

VOLUMES = dict(lead=465, interface=1054, experience=2, tooltips=1084, milestones=300)
DECISIONS = {"建议修改", "保留", "保护样本", "沿用", "待补证", "暂缓"}
GROUPS = {
    "naval bombardment": "528 按战区支援名对齐 8071 和 10094。",
    "naval landing": "529 和 10102 对应同一个登陆行动。",
    "artillery": "570 与 571 合读“炮火准备”。其余区分炮兵旗标和火炮属性。",
    "overrun": "4983 与 4995 的浮字说明谁遭突破。9886 是能力名。",
    "prisoners": "地图浮字、战俘计数、战俘分栏和计分项的对象不同。9927 需要明示得分。",
    "city in ruins": "城市变为废墟的事件与地形名称分开。",
    "new scenario": "关卡选择和编辑器创建剧本采用各自的名称。",
    "save as": "命令和输入框的提示标点随控件而异。",
    "main menu": "省略号是后续交互提示。",
    "attack": "攻击属性、行动和 10273 通过进攻夺回格子的命令分开。",
    "movement": "移动动作和移动力数值分开。",
    "armor": "装甲属性和装甲装备类别分开。",
    "ski": "滑雪属性和滑雪兵说明分开。",
    "• damage a fixed bridge, making it unusable": "8594 确属浮桥。不能因源文复制自固定桥而跟改。",
    "spec": "短标签与完整的特种部队称呼有别。",
}


def lines(p):
    return [json.loads(line) for line in p.read_text(encoding="utf8").splitlines()]


def compare_groups(rows, draft):
    by = defaultdict(list)
    for n, w in rows.items():
        key = " ".join(w["en"].casefold().split()).rstrip(":.!")
        by[key].append(n)

    def same(s):
        return re.sub(r"\s", "", s).rstrip("：。！!")

    found = {key: ns for key, ns in by.items() if len({same(rows[n]["text"]) for n in ns}) > 1}
    require(found.keys() == GROUPS.keys() and sum(map(len, found.values())) == 45, "同文异译组有变化")
    return [dict(english=key, numbers=" / ".join(map(str, ns)),
                 current=" / ".join(rows[n]["text"].strip() for n in ns),
                 draft=" / ".join(draft[n].strip() for n in ns), note=GROUPS[key])
            for key, ns in found.items()]


def tutorial_titles(rows,draft):
    from prepare import P
    from delta import yaml
    def load(p):
        return yaml.load(p.read_bytes(),Loader=yaml.CSafeLoader)
    records=[]
    for n,chapter,uid,title in [(9561,8,8,12562),(9563,8,7,12561),(9619,91,8,12562)]:
        root=P/f"base/data/scenarios/tutorial_{chapter}.usc"
        placed=root/f"scenarios/tutorial_{chapter}/units.yml"
        roster=root/"units.yml"
        rec,=[r for r in load(placed) if r["id"]==uid]
        actual,=[r for r in load(roster) if r["id"]==uid]
        kind=actual["type"]
        blue=P/f"base/data/entity_types/unit_types/{kind}.yml"
        require(rec["name_brief"]==actual["name_brief"]==rows[title]["k"]
                and load(blue)["name_brief"]==rows[4029]["k"] and draft[title] in draft[n], ("教程标题",n))
        records.append(dict(n=n,chapter=chapter,unit=uid,title=title,white=draft[title],kind=kind,
                            blue=draft[4029],before=rows[n]["text"],text=draft[n],
                            sources=" ".join(p.relative_to(P).as_posix() for p in (placed,roster,blue))))
    return records


def compile_review():
    for path in (STATUS, WORK):
        require(sha(path) == PINS[path], "工作稿变化")
    for fn, digest in read(STAGE/"summary.json")["evidence"].items():
        require(sha(STAGE/fn) == digest, ("T0 证据变化", fn))
    index = {int(w["n"]):w for w in table(STAGE/"inventory.csv") if w["group"]=="T1"}
    frozen = {w["n"]:w for w in lines(STAGE/"t1.input.jsonl")}
    status = {w["n"]:w for w in read(STATUS)["entries"]}
    confirmed = evidence(status)
    all_rows = {}
    for name, count in VOLUMES.items():
        rows = lines(DIR/name/"findings.jsonl")
        require(len(rows) == count, ("批次规模不符", name))
        for x in rows:
            n = x["n"]
            require(n in frozen and n not in all_rows, ("漏号或重复", n))
            expected = frozen[n]["owner"]
            if expected in ("achievements", "cards", "tutorial"):
                expected = "lead"
            elif 8889 <= n <= 9188:
                expected = "milestones"
            require(name == expected, ("错派", n, name))
            all_rows[n] = (name, x)
    require(len(frozen) == 2905 and frozen.keys() == index.keys() == all_rows.keys(), "T1 有遗漏")
    review, proposals, draft = [], [], {n:w["text"] for n, w in status.items()}
    for n in sorted(frozen):
        w, meta = status[n], index[n]
        require(all(frozen[n][k] == w[k] for k in ["en","zh","k","text"]), ("冻结底稿有变化", n))
        author, row = all_rows[n]
        x = adjudicate(row, w)
        decision = x["decision"]
        reason = x["reason"] or x["note"]
        require(decision in DECISIONS and reason.strip() and x["evidence"].strip(), ("缺依据", n))
        protected = w["batch"] == "A00"
        require(protected == (meta["protected"]=="1") and (protected and n not in SAMPLES) == (decision=="保护样本"), ("确认记录变化", n))
        require((decision=="建议修改") == ("text" in x), ("建议字段错误", n))
        if decision == "建议修改":
            new, old, src = x["text"], w["text"], w["en"]
            require((not protected or (n in SAMPLES and new==APPROVED[n])) and new != old and new.strip() and "\x00" not in new, ("改写无效", n))
            require(parts(new) == parts(src) and controls(src) == controls(new), ("控制符", n))
            require((src.count("\n"),src.endswith("\n")) == (new.count("\n"),new.endswith("\n")), ("换行", n))
            require(re.match(r"[ \t•]*",new)[0] == re.match(r"[ \t•]*",old)[0], ("行首符号", n))
            require(x["priority"] in {"P1","P2","P3"}, ("优先级", n))
            proposals.append(dict(n=n,k=w["k"],before=old,text=new,priority=x["priority"]))
            draft[n] = new
        review.append(dict(n=n,k=w["k"],module=w["module"],batch=author,level=meta["level"],
                           focus=meta["focus"],prior=meta["prior"],decision=decision,priority=x["priority"],
                           followup=x["followup"],reason=reason,evidence=x["evidence"],
                           initial=row["decision"],working_line=meta["working_line"]))
    by = {r["n"]:r for r in review}
    require(sum(r["decision"]=="保护样本" for r in review)==19,"确认样本数")
    require({r["n"] for r in review if r["followup"]=="确认订正，待集中合并"}==CLOSED
            and all(draft[n]==APPROVED[n] for n in CLOSED),"联动订正不一致")
    require(all("坚守阵地" in draft[n] for n in NO_RETREAT), "命令名称")
    require(draft[528] == draft[10094] and draft[529] == draft[10102], "支援名称")
    require(draft[8682].splitlines()[0] == draft[9702] and draft[8611] == draft[8615], "关联提示")
    refs = read(DIR/"lessons.json")["data"]["existing_references"]
    require(len(refs["links"]) == len(refs["widgets"]) == 25, "教程引用数")
    for group in refs.values():
        for n,m in group.items():
            require(draft[m] in draft[int(n)], ("教程引用",n,m))
    same = compare_groups(frozen, draft)
    focus = [r for r in review if r["focus"]]
    require(len(focus)==103 and sum(r["focus"]=="变更" for r in focus)==101, "重点入口")
    sample = read(DIR/"sample.json")
    selected = [n for batch in sample["samples"].values() for n in batch["sample"]]
    require(all(by[n]["decision"]=="保留" for n in selected), "抽样范围")
    summary = dict(build=BUILD, baseline=BASE, working_sha256=PINS[WORK], entries=len(review),
        totals=Counter(r["decision"] for r in review), priorities=Counter(r["priority"] for r in proposals),
        batches={b: Counter(r["decision"] for r in review if r["batch"]==b) for b in VOLUMES},
        focus=Counter(r["decision"] for r in focus), focus_pending=[r["n"] for r in focus if r["decision"]=="待补证"],
        followup=Counter(r["followup"] for r in review if r["followup"]),
        linked_hold=[], approved_corrections=sorted(CLOSED), sample_exceptions=sorted(SAMPLES),
        pilot_interface=len(sample["pilot"]), pilot_tooltips=len(lines(DIR/"tooltips/pilot.jsonl")),
        retained_interface_sample=len(selected), repeated_groups=len(same), repeated_rows=45,
        tutorial_comparisons={key:len(g) for key,g in refs.items()}, new_format_errors=0,
        applied=0, live_game_tested=False, fonts_modified=False)
    return {"tutorial-units.csv":sheet(tutorial_titles(status,draft)), "confirmed.csv":sheet(confirmed), "decisions.csv":sheet(review), "proposals.csv":sheet(proposals),
            "same-english.csv":sheet(same), "summary.json":js(summary)}


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    outputs(DIR,compile_review(),parser.parse_args().record)
