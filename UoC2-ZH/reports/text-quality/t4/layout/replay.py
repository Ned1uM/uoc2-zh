"""只读回放 T4 正式、工作和拟译文本，显式 --record 才写本目录。"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
T4 = HERE.parent
QUALITY = T4.parent
sys.dont_write_bytecode = True


def restrict_writes(event, args):
    if event == "open":
        path, _, flags = args
        if not ((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
            return
        paths = (path,)
    elif event == "os.rename":
        paths = args[:2]
    elif event in ("os.remove", "os.rmdir", "os.mkdir"):
        paths = args[:1]
    else:
        return
    for path in paths:
        if isinstance(path, (str, bytes, os.PathLike)) and not Path(os.fsdecode(path)).resolve().is_relative_to(HERE):
            raise PermissionError("T4 排版工具只可写排版证据目录")


sys.addaudithook(restrict_writes)
sys.path.insert(0, str(QUALITY))
from baseline import PINS, STATUS, WORK, outputs, require, sheet, table

spec = importlib.util.spec_from_file_location("t1_e1_replay", QUALITY / "t1/layout/replay.py")
e1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e1)

SCALES = tuple(e1.SCALES)
PROFILES = tuple(e1.PROFILES)
COLUMNS = ("n", "k", "before", "text", "priority")


def digest(blob):
    return sha256(blob).hexdigest()


def records(path):
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    require(set(COLUMNS) <= set(reader.fieldnames or ()), f"建议表缺必要字段 {path.name}")
    return [(path.stem, row) for row in reader], digest(raw)


def work_inputs(story=False, milestones=False):
    raw, status = WORK.read_bytes(), STATUS.read_bytes()
    require(digest(raw) == PINS[WORK] and digest(status) == PINS[STATUS], "冻结工作稿或词条索引变化")
    metadata = {r["n"]: r for r in json.loads(status)["entries"]}
    inventory = {int(r["n"]): r for r in table(QUALITY / "t0/inventory.csv") if r["n"]}
    if milestones:
        source = T4 / "milestones/review.tsv"
        raw_tsv = source.read_bytes()
        reader = csv.DictReader(io.StringIO(raw_tsv.decode("utf-8-sig"), newline=""), delimiter="\t")
        require({"n", "status", "draft"} <= set(reader.fieldnames or ()), "里程碑试审表字段不同")
        rows = []
        for trial in reader:
            if trial["status"] in {"P1", "P2", "P3"}:
                n = int(trial["n"])
                prior = metadata[n]
                rows.append(("linked", dict(n=n, k=prior["k"], before=prior["text"],
                             text=trial["draft"].replace("|", "\n") + "\n", priority=trial["status"])))
        fingerprints = {"milestones/review.tsv": digest(raw_tsv)}
    elif story:
        source = T4 / "story/findings.jsonl"
        trial = source.read_bytes()
        rows = []
        for line in trial.decode("utf-8").splitlines():
            row = json.loads(line)
            if row["decision"] == "建议修改":
                old = metadata[row["n"]]
                rows.append(("story", dict(row, k=old["k"], before=old["text"])))
        fingerprints = {"story/findings.jsonl": digest(trial)}
    else:
        proposed, p_hash = records(T4 / "proposals.csv")
        linked, l_hash = records(T4 / "linked.csv")
        rows, fingerprints = proposed + linked, {"proposals.csv": p_hash, "linked.csv": l_hash}
    work = e1.yaml.load(raw, Loader=e1.yaml.CSafeLoader)
    draft = deepcopy(work)
    selected, ns = {}, set()
    for source, row in rows:
        n, path = int(row["n"]), row["k"]
        key, sep, branch = path.partition("/")
        meta = metadata.get(n)
        require(n not in ns and path not in selected and meta and meta["k"] == path, ("重复或索引不符", n, path))
        if source != "linked":
            require(inventory[n]["group"] == "T4", ("非 T4 主键", n))
        require(row["priority"] in {"P1", "P2", "P3"}, ("优先级", n))
        before, after = row["before"], row["text"]
        actual = work[key][branch] if sep else work[key]
        require(actual == before == meta["text"], ("冻结词典原值不符", n))
        require(after.strip() and after != before and "\x00" not in after, ("无有效替换", n))
        signature = lambda text: [part[1:] for part in e1.template_parts(text) if part[1] is not None]
        require(signature(before) == signature(after), ("占位符签名不同", n))
        if sep:
            draft[key][branch] = after
        else:
            draft[key] = after
        ns.add(n)
        selected[path] = {column: row[column] for column in COLUMNS} | {"n": n, "table": source}
    require(selected, "没有可用提案")
    return work, draft, selected, fingerprints


def released_samples(edits):
    keys = {path.partition("/")[0] for path in edits}
    with e1.open_env() as env:
        links = [b for b in env.bindings if b["key"] in keys]
        rows = e1.samples(env)
        e1.geometry(env, rows, keys, links)
    return rows


def width_kind(record):
    if record.get("candidate"):
        return "仅候选"
    return {"replay": "净宽回放", "model": "条件模型", "bound": "仅上界",
            "advance": "仅进位", "probe": "仅探针"}[record["evidence"]]


def line_count(metric):
    if metric is None:
        return None
    if "lines" in metric:
        return len(metric["lines"])
    return int(bool(metric.get("text")))


def details(formal, work, draft, rows, faces):
    views = []
    touched = defaultdict(set)
    observed = defaultdict(set)
    for kind in work:
        for released, before, after in zip(formal[kind], work[kind], draft[kind], strict=True):
            require(e1.ordering(released) == e1.ordering(before) == e1.ordering(after),
                    ("条件不可配对", kind, after["control"]))
            keys = sorted(e1.row_paths(after) & rows.keys())
            for profile in PROFILES:
                official, current, proposed = [r["metrics"].get(profile) for r in (released, before, after)]
                if not keys:
                    require(current == proposed, ("未提案场景改变", kind, after["control"]))
                    continue
                if not (current and proposed):
                    continue
                controlled = after["control"]
                level = width_kind(after)
                visible_change = current.get("text") != proposed.get("text") or current.get("lines") != proposed.get("lines")
                old_risk, new_risk = e1.severity(current), e1.severity(proposed)
                more_risk = old_risk is not None and new_risk is not None and new_risk > old_risk
                for key in keys:
                    n = rows[key]["n"]
                    is_confirmed = controlled in faces[key]["confirmed"]
                    valid = visible_change and is_confirmed and level not in ("仅候选", "仅探针")
                    slot = (controlled, after["scale"], profile)
                    touched[n].add(slot)
                    if valid:
                        observed[n].add((*slot, level))
                    views.append(dict(n=n, key=key, table=rows[key]["table"], control=controlled,
                        scale=after["scale"], profile=profile, source_kind=kind, source=after["source"],
                        state=after["state"], args=json.dumps(after.get("args"), ensure_ascii=False),
                        condition=after.get("condition", ""), basis=proposed.get("basis", after.get("detail", "")),
                        evidence=level, confirmed=int(is_confirmed), applied=int(valid),
                        formal=(official or {}).get("text", ""), working=current.get("text", ""),
                        draft=proposed.get("text", ""), formal_px=(official or {}).get("used"),
                        working_px=current.get("used"), draft_px=proposed.get("used"), limit=proposed.get("limit"),
                        working_font_px=current.get("px"), draft_font_px=proposed.get("px"),
                        formal_issue=(official or {}).get("issue"), working_issue=current.get("issue"),
                        draft_issue=proposed.get("issue"), formal_gap=(official or {}).get("gap"),
                        working_gap=current.get("gap"), draft_gap=proposed.get("gap"),
                        formal_lines=line_count(official),
                        working_lines=line_count(current), draft_lines=line_count(proposed),
                        draft_tail_lines=" ".join(map(str, proposed.get("tail_lines", []))),
                        added_lines=line_count(proposed) - line_count(current),
                        risk_increased=int(valid and more_risk)))
    return views, touched, observed


def subtitle_pairs(env, edits, working, draft):
    """Use the existing E1 font for both rows; viewport geometry remains unknown."""
    affected = {b["control"].rpartition("#")[0] for b in env.bindings
                if b["key"] in edits and b["confidence"] == "确认" and b["control"].startswith("cinematic:")}
    packages = env.game / "_packages"
    items = []
    for tag in sorted(affected):
        campaign, directory, file, element = tag.removeprefix("cinematic:").split("/")
        matches = list(packages.glob(f"*/data/campaigns/{campaign}.usc/cinematics/{directory}/{file}"))
        require(len(matches) == 1, ("字幕场景未唯一定位", tag))
        raw = e1.yaml.load(matches[0].read_bytes(), Loader=e1.yaml.CSafeLoader)["text_elements"][element]
        if "text" not in raw or "text_sub" not in raw:
            continue
        fields = [("text", raw["text"]), ("text_sub", raw["text_sub"])]
        nums = " ".join(str(edits[key]["n"]) for _, key in fields if key in edits)
        for scale in SCALES:
            for profile in PROFILES:
                result = {}
                for label, dictionary in zip(("formal", "working", "draft"), (env.values["text"], working, draft)):
                    strings, widths = [], []
                    for name, key in fields:
                        chosen = dictionary.get(key) if key.startswith("id_") else key
                        require(isinstance(chosen, str) and "\n" not in chosen, ("不完整的字幕原值", tag, key))
                        strings.append(chosen)
                        widths.append(env.pxwidth(tag + "#" + name, scale, profile, chosen))
                    result.update({f"{label}_text": strings[0], f"{label}_sub": strings[1],
                                   f"{label}_main_px": widths[0], f"{label}_sub_px": widths[1],
                                   f"{label}_max_px": max(widths), f"{label}_difference_px": abs(widths[0] - widths[1])})
                items.append(dict(n=nums, sample=tag, scale=scale, profile=profile,
                                  status="同一对象两行，仅进位", **result))
    return items


def coverage(edits, faces, touched, observed):
    for key, entry in edits.items():
        n = entry["n"]
        face = faces[key]
        glyphs = sorted({value for row in face["glyphs"] for value in row["introduced"]})
        for cid in face["confirmed"] or [""]:
            for z in SCALES:
                for profile in PROFILES:
                    levels = sorted({mode for c, s, p, mode in observed[n] if (c, s, p) == (cid, z, profile)})
                    yield dict(n=n, key=key, table=entry["table"], control=cid, scale=z, profile=profile,
                               status=" / ".join(levels) or ("有样本，未确认建议进入" if (cid, z, profile) in touched[n]
                               else "未测" if cid else "确认入口缺失"), new_glyph_gaps=" ".join(glyphs),
                               candidates=" ".join(face["candidates"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--story", action="store_true", help="只读试排战役和字幕组建议，并打印摘要")
    modes.add_argument("--milestones", action="store_true", help="只读试排里程碑 TSV 草案，并打印摘要")
    modes.add_argument("--record", action="store_true", help="更新本目录最终表")
    args = parser.parse_args()
    current, revised, edits, hashes = work_inputs(args.story, args.milestones)
    print(f"工作稿和 {len(edits)} 条建议原值一致", flush=True)
    formal = released_samples(edits)
    working, faces, old_args = e1.replay(current, edits, with_glyphs=True)
    draft, _, new_args = e1.replay(revised, edits)
    views, touched, observed = details(formal, working, draft, edits, faces)
    entries = list(coverage(edits, faces, touched, observed))
    with e1.open_env() as env:
        pairs = subtitle_pairs(env, edits, current, revised)
    report = dict(build=25892462, formal="精校 v1.5.3", enhanced="增强 v1.1.0",
                  inputs=hashes, working_sha256=PINS[WORK], live_game_tested=False,
                  suggestions=len(edits), source_counts=Counter(x["table"] for x in edits.values()),
                  sample_population={k: len(v) for k, v in working.items()},
                  expanded_arguments={"working": old_args, "draft": new_args}, subtitle_pairs=len(pairs),
                  comparisons=len(views), by_scale={str(z): {p: Counter(r["status"] for r in entries
                  if r["scale"] == z and r["profile"] == p) for p in PROFILES} for z in SCALES},
                  risks=sorted({r["n"] for r in views if r["risk_increased"]}),
                  line_growth=sorted({r["n"] for r in views if r["applied"] and r["added_lines"] > 0}),
                  new_glyph_gaps=sorted({r["n"] for r in entries if r["new_glyph_gaps"]}),
                  no_confirmed=sorted({r["n"] for r in entries if r["status"] == "确认入口缺失"}),
                  untested=sorted({r["n"] for r in entries if r["status"] in ("未测", "有样本，未确认建议进入")}))
    summary = json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    print(summary, end="")
    if not (args.story or args.milestones):
        files = {"coverage.csv": sheet(entries), "widths.csv": sheet(views), "summary.json": summary.encode()}
        if pairs:
            files["cinematics.csv"] = sheet(pairs)
        outputs(HERE, files, args.record)
    for item in views:
        if item["n"] == 433 or item["risk_increased"]:
            print(item["n"], item["control"], item["scale"], item["profile"], item["evidence"],
                  item["formal_px"], item["working_px"], item["draft_px"], item["limit"], item["draft_issue"])
    for item in pairs:
        if item["n"] == "595 596" and item["profile"] == "enhanced":
            print(item["n"], item["scale"], "仅进位，工作主/副", item["working_main_px"], item["working_sub_px"],
                  "拟译主/副", item["draft_main_px"], item["draft_sub_px"])


if __name__ == "__main__":
    main()
