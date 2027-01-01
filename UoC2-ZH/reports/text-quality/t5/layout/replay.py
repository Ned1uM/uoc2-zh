"""只读联查 T1–T4 叠加证据，复算 T5 实际受影响的 E1 控件。"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from datetime import date
import gzip
from hashlib import sha256
import importlib.util
import io
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
T5 = HERE.parent
QUALITY = T5.parent
REPORTS = QUALITY.parent
RECORD_WRITES = "--record" in sys.argv[1:]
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
        if isinstance(path, (str, bytes, os.PathLike)) and (
                not RECORD_WRITES or not Path(os.fsdecode(path)).resolve().is_relative_to(HERE)):
            raise PermissionError("T5 排版工具只可写本目录")


sys.addaudithook(restrict_writes)
sys.path.insert(0, str(QUALITY))
from baseline import PINS, STATUS, WORK, outputs, require, sheet, table

spec = importlib.util.spec_from_file_location("t5_existing_e1", QUALITY / "t1/layout/replay.py")
e1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(e1)
import p3_direct
import p3_multiline
import p3_other
import p3_risk
from p2_shared import engine_get

TABLES = {"t1/proposals.csv": 152, "t2/proposals.csv": 187, "t3/proposals.csv": 55,
          "t3/linked.csv": 6, "t4/proposals.csv": 133, "t4/linked.csv": 37}
COLUMNS = {"n", "k", "before", "text", "priority"}
ADJUSTMENTS = {"id_adjustment_landings", "id_adjustment_kia"}
PILOT = {433, 595, 596, 1206, 2282, 5610, 5633, 8912, 9711, 9927, 9928, 10048, 15655, 16657}
ENGINEERING_NOTICE = "id_hq_engineering_level_3_notification"
NOTICE_CONTROL = "reminder#item_notification"


def digest(blob):
    return sha256(blob).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def value(dictionary, path):
    key, sep, branch = path.partition("/")
    return dictionary[key][branch] if sep else dictionary[key]


def apply_stage(dictionary, entries, metadata, path):
    blob = path.read_bytes()
    reader = csv.DictReader(io.StringIO(blob.decode("utf-8-sig"), newline=""))
    require(COLUMNS <= set(reader.fieldnames or ()), f"建议列有误 {path.name}")
    ids = {r["n"] for r in entries.values()}
    count = 0
    for row in reader:
        n, k = int(row["n"]), row["k"]
        require(n not in ids and k not in entries and metadata[n]["k"] == k, ("重复编号、键或错位", n))
        before, text = row["before"], row["text"]
        require(value(dictionary, k) == before and before != text and text.strip() and "\0" not in text, ("原值", n))
        fmt = lambda s: [p[1:] for p in e1.template_parts(s) if p[1] is not None]
        require(fmt(before) == fmt(text) and row["priority"] in {"P1", "P2", "P3"}, ("格式或优先级", n))
        key, sep, branch = k.partition("/")
        if sep:
            dictionary[key][branch] = text
        else:
            dictionary[key] = text
        entries[k] = dict(n=n, k=k, before=before, text=text, priority=row["priority"],
                          source=path.relative_to(QUALITY).as_posix())
        ids.add(n)
        count += 1
    return count, digest(blob)


def inputs(pilot):
    raw, status = WORK.read_bytes(), STATUS.read_bytes()
    require(digest(raw) == PINS[WORK] and digest(status) == PINS[STATUS], "冻结工作词典变化")
    metadata = {r["n"]: r for r in json.loads(status)["entries"]}
    working = e1.yaml.load(raw, Loader=e1.yaml.CSafeLoader)
    overlay = deepcopy(working)
    first, hashes = {}, {}
    for name, expected in TABLES.items():
        count, hashes[name] = apply_stage(overlay, first, metadata, QUALITY / name)
        require(count == expected, ("T1–T4 数量变化", name, count))
    require(len(first) == 570 and all(r["before"] == metadata[r["n"]]["text"] for r in first.values()),
            "T1–T4 不再基于独立冻结旧值")
    later = {}
    final = deepcopy(overlay)
    if not pilot:
        _, hashes["t5/proposals.csv"] = apply_stage(final, later, metadata, T5 / "proposals.csv")
    return working, overlay, final, first, later, hashes


def case_args(case, getter):
    casts = {"date": date.fromisoformat, "tuple": tuple}
    args = [casts[tp](arg) if tp in casts else arg for tp, arg in zip(case["types"], case["args"], strict=True)]
    for index, key in case.get("inner_keys", {}).items():
        args[int(index)] = getter(key)
    for index, keys in case.get("joined_keys", {}).items():
        args[int(index)] = ", ".join(getter(key) for key in keys)
    return args


def case_members(case):
    return set(case.get("inner_keys", {}).values()) | {
        key for keys in case.get("joined_keys", {}).values() for key in keys}


def activate(env, dictionary):
    original = env.values["text"]
    changed = {k for k, text in original.items() if dictionary[k] != text}
    require(set(dictionary) - set(original) == {"id_portugese_brief"}, "补缺范围变化")
    env.values["text"] = dictionary
    env.getters["text"] = env.lookup = engine_get()(dictionary, "chi")
    for row in env.rows.values():
        row["text"] = value(dictionary, row["key"] + ("/" + row["branch"] if row["branch"] else ""))
    affected = {}
    for case in env.cases:
        if case.get("args") is None or case["evidence"] == "unresolved" or not ({case["key"]} | case_members(case)) & changed:
            continue
        args = case_args(case, env.lookup)
        result = env.lookup(case["key"], *args)
        require(isinstance(result, str) and not result.startswith("ERR:"), ("实参重放", case["id"]))
        case["translations"]["text"]["result"] = result
        affected[case["id"]] = {"resolved": [str(arg) if isinstance(arg, date) else arg for arg in args], "text": result}
    return affected


def collections(scope):
    index = defaultdict(set)
    revised = defaultdict(set)
    n_by_key = {k: r["n"] for k, r in scope.items()}
    file = REPORTS / "layout-e1/phase3/records.jsonl.gz"
    record_pins = read_json(file.with_name("sha256.json"))
    require(digest(file.read_bytes()) == record_pins[file.name], "E1 第三阶段记录摘要变化")
    with gzip.open(file, "rt", encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            hits = (set(row["paths"]) | set(row.get("member_keys", ())) | set(row.get("keys", ()))) & scope.keys()
            for key in hits:
                index[key].add(row["control"])
            if len(hits) >= 2:
                revised[row["control"]].add(tuple(sorted(n_by_key[k] for k in hits)))
    return {"keys_with_e1_samples": len(index),
            "without_e1_samples": sorted(n_by_key[k] for k in scope.keys() - index.keys()),
            "multi_key_samples": {k: sorted(v) for k, v in sorted(revised.items())}}


def prior_evidence(overlay, first, pilot):
    ids = {r["n"] for r in first.values()}
    selection = PILOT if pilot else ids
    city_pairs = [r for r in table(QUALITY / "t3/map-objectives.csv")
                  if {int(r["city"]), int(r["objective"])} <= selection]
    subtitles = [r for r in table(QUALITY / "t4/layout/cinematics.csv")
                 if len(r["n"].split()) > 1 and {int(n) for n in r["n"].split()} <= selection]
    by_key = {r["n"]: r for r in first.values()}
    for row in city_pairs:
        for slot in ("city", "objective"):
            require(row[slot + "_draft"] == value(overlay, by_key[int(row[slot])]["k"]), ("同格叠加值", row[slot]))
    for row in subtitles:
        require({row["draft_text"], row["draft_sub"]} ==
                {value(overlay, by_key[int(n)]["k"]) for n in row["n"].split()}, ("同字幕对象叠加值", row["n"]))
    score = read_json(QUALITY / "t1/layout/replay.json")
    require(score["proposals_sha256"] == digest((QUALITY / "t1/proposals.csv").read_bytes()), "T1 排版提案来源不同")
    score_examples = [dict(n=r["n"], state=r["state"], control=r["control"], evidence=r["evidence"],
                           before=r["before"], after=r["after"])
                      for r in score["comparisons"] if r["scale"] == 150 and r["profile"] == "enhanced"
                      and set(r["n"]) & {9927, 9928}]
    d1 = [dict(r, stage=stage) for stage in ("t2", "t3")
          for r in table(QUALITY / stage / "layout/d1-pairs.csv")
          if r["scale"] == "150" and r["introduced"] and r["n"].isdecimal() and int(r["n"]) in selection]
    for row in d1:
        require(value(overlay, by_key[int(row["n"])]["k"]) == row["title"], ("D1 旧证据已不适用", row["n"]))
    d2 = [r for r in table(QUALITY / "t3/layout/d2-changed.csv")
          if r["n"] == "5610" and r["scene"] == "france/advance_on_antwerp"
          and r["scale"] == "150" and r["state"] == "未完成" and r["control"] == "sheet:objective#bonus_name_font"]
    require(d2 and all(r["after"] == value(overlay, by_key[5610]["k"]) for r in d2), "斯海尔德河旧证据不匹配")
    date_positions = [r for r in table(REPORTS / "layout-e1/phase3/positions.csv") if r["path"] == "id_date"]
    inherited_paths = {
        "t1/layout/summary.json": ("counts", "line_edge_alerts", "advance_only"),
        "t2/layout/widths.json": ("entry_150", "risks", "missing_glyphs"),
        "t3/layout/widths.json": ("entry_150", "risks", "missing_glyphs"),
        "t4/layout/summary.json": ("by_scale", "risks", "new_glyph_gaps", "untested"),
    }
    existing = {}
    for path, fields in inherited_paths.items():
        old = read_json(QUALITY / path)
        existing[path] = {field: old[field] for field in fields}
        if path.startswith("t4/"):
            require(all(digest((QUALITY / "t4" / file).read_bytes()) == sha for file, sha in old["inputs"].items()),
                    "T4 排版提案来源不同")
    return dict(same_grid=city_pairs, same_subtitle=subtitles, prior_score=score_examples, prior_d1=d1, prior_d2=d2,
                gamebar_date=date_positions, prior_e1=existing)


def shared_windows(scope):
    """Find matching scene configuration and window, distinct title and text controls."""
    found = defaultdict(set)
    for binding in table(REPORTS / "layout-e1/bindings.csv"):
        if binding["confidence"] != "确认" or binding["key"] not in scope:
            continue
        item = scope[binding["key"]]
        window = binding["control"].partition("#")[0]
        for path in (binding["source"] + " · " + binding["condition"]).split(" · "):
            if "/scenarios/" in path and path.endswith("/locale.yml"):
                found[path, window].add((item["n"], item["source"].split("/")[0], binding["control"]))
    return [dict(scene=path, window=w, controls=sorted(values))
            for (path, w), values in sorted(found.items()) if len({s for _, s, _ in values}) > 1]


def nested_combat(dictionary, case_ids):
    with e1.open_env() as env:
        chosen = [c for c in env.cases if c["id"] in case_ids]
        require({c["id"] for c in chosen} == case_ids, "指定的战斗实参样本全部存在")
        env.cases = chosen
        seen = activate(env, dictionary)
        links = defaultdict(dict)
        for c in chosen:
            links["sheet:combat#info_font"][c["key"]] = c["source"]
        rows = list(p3_direct.combat(env, links))
        require(len(rows) == len(case_ids) * len(e1.SCALES), "战斗实参样本三档齐全")
        for row in rows:
            p3_risk.assess(row)
            case = seen.get(row["case_id"])
            row["resolved_args"] = case["resolved"] if case else row["args"]
        return rows


def reminder_fragments(env, links):
    # A known producer may put this HQ name in a joined list. Only measure the
    # name with the notification's actual font if we have no complete list case.
    cases = [c for c in env.cases if c["key"] == ENGINEERING_NOTICE and c.get("joined_keys")]
    represented = set().union(*(case_members(case) for case in cases))
    for link in links:
        key = link["key"]
        if link["confidence"] != "确认" or link["control"] != NOTICE_CONTROL or key in represented:
            continue
        for scale in e1.SCALES:
            metrics = {p: p3_other.single(env, NOTICE_CONTROL, key, scale, p, env.tr(key, p), {}, False)
                       for p in ("en", "official", *e1.PROFILES) if env.tr(key, p)}
            require(all(metrics.get(p) for p in e1.PROFILES), ("提醒字体缺失", key, scale))
            yield dict(key=key, path=key, control=NOTICE_CONTROL, scale=scale, state="已确认位置 · 仅短名片段",
                       evidence="advance", metrics=metrics, source=link["source"], fragment=True,
                       registered_list_cases=[case["id"] for case in cases])


def render(dictionary, edits):
    keys = {k.partition("/")[0] for k in edits}
    with e1.open_env() as env:
        owners = {c["id"]: sorted(keys & case_members(c)) for c in env.cases}
        keys |= {c["key"] for c in env.cases if owners[c["id"]]}
        links = [b for b in env.bindings if b["key"] in keys]
        faces = e1.glyphs(env, edits, links)
        notifications = [r for r in env.layouts if r["group"] == "notifications" and r["scale"] == 150 and r["key"] in keys]
        for row in notifications:
            require(e1.notification_text(env, row) == row["sample"], "通知原值无法重组")
        changes = activate(env, dictionary)
        for row in notifications:
            row["sample"] = e1.notification_text(env, row)
        env.bindings = [b for b in env.bindings if b["key"] in keys | ADJUSTMENTS]
        multi, _ = p3_multiline.collect(env)
        direct, _ = p3_direct.collect(env)
        groups = {"multiline": multi, "direct": direct}
        for row in [*multi, *direct]:
            p3_risk.assess(row)
        e1.geometry(env, groups, keys, links)
        groups["notification_fragments"] = list(reminder_fragments(env, links))
        for row in groups["notification_fragments"]:
            p3_risk.assess(row)
    return groups, faces, changes, owners


def report_increment(before, after, edits):
    old, faces, _, owners = before
    new, _, changed_args, _ = after
    evidence = []
    seen = defaultdict(set)
    fragments = defaultdict(set)
    for kind in old:
        for a, b in zip(old[kind], new[kind], strict=True):
            order = [e1.ordering(a), e1.ordering(b)]
            for record, identity in zip((a, b), order, strict=True):
                if record.get("case_id"):
                    identity[0][4] = None  # The localized content of an argument can change within one known case.
            require(order[0] == order[1], ("不同状态不能配对", kind, a["control"]))
            cid, z, arg_case = b["control"], b["scale"], b.get("case_id")
            relevant = (e1.row_paths(b) | set(owners.get(arg_case, ()))) & edits.keys()
            for profile in e1.PROFILES:
                m0, m1 = a["metrics"].get(profile), b["metrics"].get(profile)
                if not relevant or not (m0 and m1) or m0 == m1:
                    continue
                level = p3_risk.CAPTIONS["candidate" if b.get("candidate") else b["evidence"]]
                before_risk, after_risk = e1.severity(m0), e1.severity(m1)
                for key in relevant:
                    if b.get("fragment"):
                        fragments[key].add((cid, z, profile, level))
                    elif not b.get("candidate") and b["evidence"] != "probe":
                        seen[key].add((cid, z, profile, level))
                n = sorted(edits[key]["n"] for key in relevant)
                line_delta = len(m1.get("lines", [m1.get("text")])) - len(m0.get("lines", [m0.get("text")]))
                evidence.append(dict(n=n, profile=profile, control=cid, scale=z, basis=level, state=b["state"],
                                     source=b["source"], args=changed_args.get(arg_case, {}).get("resolved", b.get("args")),
                                     before=e1.metric_view(m0), after=e1.metric_view(m1),
                                     added_lines=line_delta,
                                     increased=before_risk is not None and after_risk is not None and after_risk > before_risk))
                if b.get("fragment"):
                    evidence[-1].update(fragment=True, registered_list_cases=b["registered_list_cases"])
    coverage = []
    for key, item in edits.items():
        used = seen[key]
        known = [(cid, z, p) for cid in faces[key]["confirmed"] for z in e1.SCALES for p in e1.PROFILES]
        coverage.append(dict(n=item["n"], key=key, confirmed=faces[key]["confirmed"],
                             tried=sorted(used), unmeasured=sorted(set(known) - {x[:3] for x in used}),
                             fragment_advances=sorted(fragments[key]), glyphs=faces[key]["glyphs"]))
    return dict(samples=evidence, coverage=coverage,
                summary=dict(comparisons=len(evidence), evidence=Counter(r["basis"] for r in evidence),
                             risks=sorted({n for r in evidence if r["increased"] for n in r["n"]}),
                             line_growth=sorted({n for r in evidence if r["added_lines"] > 0 for n in r["n"]}),
                             unmeasured=sorted({r["n"] for r in coverage if r["unmeasured"] or not r["tried"]}),
                             new_missing_glyphs=sorted({r["n"] for r in coverage
                                                       if any(f["introduced"] for f in r["glyphs"])})))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true", help="只核最初的 14 条代表案例")
    parser.add_argument("--record", action="store_true", help="更新本目录对应 JSON")
    args = parser.parse_args()
    working, overlay, final, first, later, hashes = inputs(args.pilot)
    prior = prior_evidence(overlay, first, args.pilot)
    before, after = (nested_combat(d, {25, 50}) for d in (working, overlay))
    nested = [dict(args0=a["resolved_args"], args1=b["resolved_args"], id=b["case_id"], scale=b["scale"],
                   source=b["source"], evidence=b["evidence"], conditional=b["conditional"],
                   before={p: e1.metric_view(a["metrics"][p]) for p in e1.PROFILES},
                   after={p: e1.metric_view(b["metrics"][p]) for p in e1.PROFILES})
              for a, b in zip(before, after, strict=True)]
    full = dict(inputs=hashes, working_sha256=PINS[WORK], live_game=False, overlay_count=len(first),
                known_e1=collections(first | later), inherited=prior, nested_combat=nested)
    if args.pilot:
        full["pilot"] = sorted(PILOT)
    else:
        print(f"570 条叠加，{len(later)} 条 T5 变更", flush=True)
        shared = shared_windows(first)
        ids = {n for row in shared for n, _, _ in row["controls"]}
        focus = {key: row for key, row in first.items() if row["n"] in ids}
        full["shared_windows"] = shared
        full["overlay_windows"] = report_increment(render(working, focus), render(overlay, focus), focus)
        full["increment"] = report_increment(render(overlay, later), render(final, later), later) if later else {
            "samples": [], "coverage": [], "summary": {"comparisons": 0}}
        for kind in ("overlay_windows", "increment"):
            print(kind, json.dumps(full[kind]["summary"], ensure_ascii=False))
    name = "pilot.json" if args.pilot else "results.json"
    blob = (json.dumps(full, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    outputs(HERE, {name: blob}, args.record)


if __name__ == "__main__":
    main()
