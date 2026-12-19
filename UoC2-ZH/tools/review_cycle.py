"""Read accepted shards over the last merged snapshot without writing files."""
from prepare import W, read, lines
from project_status import require
from layout import layout
from merge import parts, controls

TOTAL, START = 16805, 7741
STEP = TOTAL // 5
# Two R_v120_soviet_units decisions already counted in the legacy snapshot.
LEGACY = {13261, 13809}


def target(merged):
    require(START <= merged <= TOTAL, "复核基线不符")
    return min(TOTAL, START + ((merged - START) // STEP + 1) * STEP)


def gate(merged, current, stage, final_deferred=0, final_fixes=0):
    goal = target(merged)
    final_review = goal == TOTAL and 0 < final_deferred == TOTAL - current
    progress = merged < current or (final_review and final_fixes > 0 and merged == current)
    require(progress and current <= TOTAL and (current >= goal or final_review), "未到集中合并节点")
    require(stage == "planning", "集中合并前须进入 planning")


def overlay(entries, count, records, held):
    rows = {r["n"]: r for r in entries}
    old = {n for n,r in rows.items() if r["review"].startswith(("独立复核 ", "规则复核 "))
           or n in LEGACY}
    require(len(old) + sum(r["review"] == "试译已确认" for r in entries) == count, "已合并计数不符")
    seen = set()
    for task, item in records:
        n = item["n"]
        r = rows.get(n)
        require(type(n) is int and r and r["en"] is not None and r["batch"] != "A00"
                and n not in seen, f"越界、样本或重复复核 {n}")
        seen.add(n)
        note = item.get("note")
        require(isinstance(note,str) and note.strip(), f"缺依据 {n}")
        text = item.get("text", r["text"])
        if n in old:
            require(r["review"].split(" ",1)[-1] == task or
                    (n in LEGACY and task == "R_v120_soviet_units"), f"历史分片错位 {n}")
            if note == r["review_note"]:
                require(layout(r["en"],text) == r["text"] and
                        item.get("state",r["state"]) == r["state"] and
                        (n not in LEGACY or r["state"] != "存疑" or item.get("state") == "存疑"),
                        f"改动缺新依据 {n}")
                continue
            require("text" in item, f"历史修正须给出完整文本 {n}")
        require(item.keys() <= {"n","note","text"} and
                (r["review"] != "待裁决" or "text" in item), f"未裁决或字段异常 {n}")
        en = r["en"]
        require(isinstance(text,str) and text.strip() and parts(text) == parts(en)
                and controls(text) == controls(en) and "\r" not in text
                and (text.count("\n"),text.endswith("\n")) == (en.count("\n"),en.endswith("\n")),
                f"格式异常 {n}")
        rows[n] = dict(r, text=text, review_note=note, review="待合并复核 "+task,
                       state="保留" if text == r["zh"] else "改译")
    require(old <= seen, "已合并分片缺失")
    added = len(seen - old)
    for item in held:
        n = item["n"]
        r = rows.get(n)
        require(type(n) is int and r and r["en"] is not None and r["batch"] != "A00"
                and n not in seen and item["state"] == "存疑" and item["note"].strip(),
                f"待决冲突 {n}")
        seen.add(n)
        rows[n] = dict(r, review="待裁决", state="存疑", review_note=item["note"])
    return rows, added


def snapshot():
    data = read(W / "translation_status.json")
    require(data["total"] == TOTAL, "英文总量变化，须重定基线")
    records = ((f.stem,r) for f in (W/"reviews").glob("*.jsonl") for r in lines(f))
    held = (r for f in (W/"review_queue").glob("*.pending.jsonl") for r in lines(f))
    merged = data["reviewed"]
    rows, added = overlay(data["entries"], merged, records, held)
    return rows, merged, added


def progress():
    rows, merged, added = snapshot()
    fixes = sum(r["review"].startswith("待合并复核 ") for r in rows.values()) - added
    current = merged + added
    goal = target(merged)
    print(f"已合并 {merged}，新增验收 {added}/{goal-merged}，旧项修正 {fixes}，累计 {current}/{TOTAL} "
          f"({current/TOTAL:.2%})，节点 {goal}，还差 {max(0,goal-current)}")
    if merged < goal <= current:
        print("已达节点，停止派工，核对队列后集中合并")


if __name__ == "__main__":
    progress()
