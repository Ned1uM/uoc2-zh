"""T1 完整提案的三档离线字形和排版对照。"""

import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import csv
from hashlib import sha256
import io
import json
from pathlib import Path
from string import Formatter
import sys

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[2]
sys.path.insert(0, str(REPORTS / "director-integration"))
from text_layout import DRAFT, PIN, SCALES, open_env, require, samples, signature, switch, yaml
import p3_other
from p3_panel_runs import Runs
from p3_panels import _results, inputs as panel_inputs
from p3_risk import assess, severity

PROPOSALS = HERE.parent / "proposals.csv"
OUTPUT = HERE / "replay.json"
PROFILES = ("base", "enhanced")


def template_parts(text):
    return list(Formatter().parse(text))


def proposals(path):
    raw = DRAFT.read_bytes()
    require(sha256(raw).hexdigest() == PIN, "工作词典与 T1 冻结摘要不符")
    old = yaml.load(raw, Loader=yaml.CSafeLoader)
    new = deepcopy(old)
    source = path.read_bytes()
    reader = csv.DictReader(io.StringIO(source.decode("utf-8-sig"), newline=""))
    require(reader.fieldnames == ["n", "k", "before", "text", "priority"], "提案表字段变化")
    metadata = {int(r["n"]): r for r in map(json.loads, (HERE.parents[1] / "t0/t1.input.jsonl")
                 .read_text(encoding="utf-8").splitlines())}
    edits, seen = {}, set()
    for row in reader:
        n = int(row["n"])
        key, sep, branch = row["k"].partition("/")
        require(n not in seen and row["k"] not in edits and n in metadata, ("提案重复或不在 T1", n))
        require(row["priority"] in {"P1", "P2", "P3"}, ("优先级无效", n))
        before, after = row["before"], row["text"]
        actual = old[key][branch] if sep else old[key]
        require(metadata[n]["k"] == row["k"] and actual == before == metadata[n]["text"], ("冻结译文不匹配", n))
        require(after and before != after and "\x00" not in after, ("无有效替换", n))
        require([p[1:] for p in template_parts(before) if p[1] is not None] ==
                [p[1:] for p in template_parts(after) if p[1] is not None], ("占位符不同", n))
        if sep:
            new[key][branch] = after
        else:
            new[key] = after
        edits[row["k"]] = dict(row, n=n)
        seen.add(n)
    require(edits, "提案表为空")
    return old, new, edits, sha256(source).hexdigest()


def notification_text(env, layout):
    sid = layout.get("case_id")
    text = (env.cases[sid - 1]["translations"]["text"]["result"] if sid else
            env.tr(layout["key"], "base"))
    prefix = layout.get("prefix_key")
    if prefix:
        prefix_text = env.tr(prefix, "base")
        return prefix_text + ": " + text if prefix_text and text else None
    return text


class ScoreSamples:
    def __init__(self, scale, keys, result):
        self.scale, self.keys, self.result = scale, keys, result

    def add(self, key, cid, state, metrics, origin, *, evidence, points, note):
        if key in self.keys:
            row = dict(key=key, control=cid, state=state, metrics=metrics, scale=self.scale,
                       args=[points], evidence=evidence, detail=note, **origin)
            assess(row)
            self.result.append(row)


def geometry(env, full, edit_keys, links):
    # The score sheet uses the original presenter and reserves the right-hand score.
    data = panel_inputs(env)
    score = []
    for scale in SCALES:
        runs = {p: Runs(env, data, scale, p) for p in ("en", "official", *PROFILES)}
        try:
            _results(ScoreSamples(scale, edit_keys, score), runs)
        finally:
            for run in runs.values():
                run.close()
    full["score"] = score

    # Only use the E1 single-line fallback for confirmed controls with no stronger evidence.
    done = {(p, r["control"], r["scale"]) for rows in full.values() for r in rows
            for p in p3_other.paths(env, r)}
    env.bindings = [link for link in links if link["confidence"] == "确认"
                    and env.controls[link["control"]].get("wrap") != "native_multiline"]
    rows, _ = p3_other.collect(env, done)
    for r in rows:
        assess(r)
    full["supplement"] = rows


def glyphs(env, edits, links):
    indexed = defaultdict(list)
    for link in links:
        indexed[link["key"]].append(link)
    out = {}
    for path, row in edits.items():
        key = path.partition("/")[0]
        confirmed = sorted({l["control"] for l in indexed[key] if l["confidence"] == "确认"})
        candidates = sorted({l["control"] for l in indexed[key]} - set(confirmed))
        faces = defaultdict(list)
        for cid in confirmed:
            for profile in PROFILES:
                file, px = env.face(cid, 150, profile)
                if file:
                    faces[file, px or env.controls[cid]["size"]].append(f"{cid}/{profile}")
        if not faces:
            reference = "assets/fonts/NotoSansCJKsc-Regular.otf"
            faces[reference, 21] = ["字形参照（可见入口未确认）"]
        font_results = []
        for (file, px), uses in sorted(faces.items()):
            handle = env.raster.handle(file, px)
            def missing(value):
                chars = {c for part in template_parts(value) for c in part[0] if not c.isspace()}
                return [f"U+{ord(c):04X} {c}" for c in sorted(chars)
                        if not env.raster.ttf.TTF_GlyphIsProvided32(handle, ord(c))]
            before, after = missing(row["before"]), missing(row["text"])
            font_results.append(dict(font=file, px=px, controls=uses, before=before, after=after,
                                     introduced=sorted(set(after) - set(before))))
        out[path] = dict(confirmed=confirmed, candidates=candidates, glyphs=font_results)
    return out


def replay(dictionary, edits, with_glyphs=False):
    keys = {path.partition("/")[0] for path in edits}
    with open_env() as env:
        links = [b for b in env.bindings if b["key"] in keys]
        faces = glyphs(env, edits, links) if with_glyphs else None
        notifications = [r for r in env.layouts if r["group"] == "notifications" and r["scale"] == 150
                         and r["key"] in keys]
        for row in notifications:
            require(notification_text(env, row) == row["sample"], ("冻结通知无法重组", row["key"]))
        changed = {k for k, old in env.values["text"].items() if old != dictionary[k]}
        rebuilt = switch(env, deepcopy(dictionary), changed)
        for row in notifications:
            row["sample"] = notification_text(env, row)
        full = samples(env)
        geometry(env, full, keys, links)
    return full, faces, rebuilt


def metric_view(metric):
    return {k: metric[k] for k in ("text", "used", "limit", "gap", "px", "issue", "lines", "line_widths",
            "line_limit", "tail_lines", "value", "value_px") if k in metric}


def row_paths(row):
    keys = row.get("keys", []) + row.get("member_keys", [])
    return {row.get("path", row["key"]), *keys}


def ordering(row):
    return [signature(row), sorted(row_paths(row)), row.get("evidence")]


def position_levels(item):
    return {status for c in item["controls"] for scales in c["scales"].values()
            for levels in scales.values() for status in levels}


def compare(before, after, edits, faces):
    comparisons = []
    coverage = defaultdict(set)
    totals = defaultdict(Counter)
    for kind, old_rows in before.items():
        for a, b in zip(old_rows, after[kind], strict=True):
            require(ordering(a) == ordering(b), ("条件无法按同源样本配对", kind, ordering(a), ordering(b)))
            relevant = sorted(row_paths(b) & edits.keys())
            for p in PROFILES:
                old, new = a["metrics"].get(p), b["metrics"].get(p)
                if not relevant:
                    require(old == new, ("非提案记录发生变化", kind, ordering(b), p))
                    continue
                if not old or not new:
                    continue
                totals[(b["scale"], p)]["相关样本"] += 1
                # Frozen combinations and unchanged output do not establish that a proposal was tried.
                if old == new:
                    continue
                width = old.get("limit") is not None and new.get("limit") is not None
                probe = b.get("candidate", False) or b["evidence"] == "probe"
                state = "仅探针" if probe else ("有边界" if width else "仅进位")
                for path in relevant:
                    coverage[path].add((b["control"], b["scale"], p, state))
                was, now = severity(old), severity(new)
                increased = now is not None and was is not None and now > was
                line_increase = len(new.get("lines", [])) - len(old.get("lines", []))
                totals[(b["scale"], p)][state] += 1
                totals[(b["scale"], p)]["风险新增"] += int(increased and not was[0])
                totals[(b["scale"], p)]["原有风险加重"] += int(increased and bool(was[0]))
                totals[(b["scale"], p)]["风险新增或加重"] += int(increased)
                totals[(b["scale"], p)]["行数增长"] += int(line_increase > 0)
                comparisons.append(dict(n=[edits[path]["n"] for path in relevant], control=b["control"],
                    scale=b["scale"], profile=p, group=kind, evidence=b["evidence"], status=state,
                    source=b["source"], state=b["state"], args=b.get("args"), risk_increased=increased,
                    line_increase=line_increase, before=metric_view(old), after=metric_view(new)))

    summary = []
    for path, item in edits.items():
        info = faces[path]
        grid = []
        for cid in info["confirmed"]:
            scale_states = {}
            for z in SCALES:
                scale_states[str(z)] = {p: sorted({level for c, scale, p2, level in coverage[path]
                    if (c, scale, p2) == (cid, z, p)}) or ["未测"] for p in PROFILES}
            grid.append(dict(control=cid, scales=scale_states))
        summary.append(dict(n=item["n"], path=path, priority=item["priority"],
            explicit_line_increase=item["text"].count("\n") - item["before"].count("\n"),
            controls=grid, **info))
    return dict(proposals=summary, comparisons=comparisons, totals={str(z): {p: dict(totals[(z, p)])
                for p in PROFILES} for z in SCALES})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--proposals", type=Path, default=PROPOSALS)
    parser.add_argument("--record", action="store_true", help="记录本目录的 replay.json")
    args = parser.parse_args()
    old, new, edits, digest = proposals(args.proposals)
    print(f"冻结工作词典及 {len(edits)} 条提案原值核对一致", flush=True)
    baseline, faces, old_arguments = replay(old, edits, with_glyphs=True)
    print("基线回放完成", flush=True)
    candidate, _, new_arguments = replay(new, edits)
    result = dict(build=25892462, base="v1.5.3", enhanced="v1.1.0", working_sha256=PIN,
                  proposals_sha256=digest, live_game_tested=False,
                  samples={k: len(v) for k, v in baseline.items()},
                  arguments_replayed={"before": old_arguments, "after": new_arguments},
                  **compare(baseline, candidate, edits, faces))
    raw = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if args.record:
        OUTPUT.write_bytes(raw)
    if OUTPUT.exists():
        require(OUTPUT.read_bytes() == raw, "本轮复算与已记录证据不同")
    print(json.dumps(dict(samples=result["samples"], totals=result["totals"],
                          no_confirmed=[p["n"] for p in result["proposals"] if not p["confirmed"]],
                          without_bounds=[p["n"] for p in result["proposals"] if p["confirmed"]
                            and "有边界" not in position_levels(p)],
                          has_unmeasured=[p["n"] for p in result["proposals"] if "未测" in position_levels(p)],
                          new_missing_glyphs=[p["n"] for p in result["proposals"]
                            if any(f["introduced"] for f in p["glyphs"])]), ensure_ascii=False))
    for r in result["comparisons"]:
        if r["risk_increased"]:
            print(r["n"], r["control"], r["scale"], r["profile"], r["before"]["issue"], r["after"]["issue"],
                  r["before"].get("gap"), r["after"].get("gap"), "行增", r["line_increase"])


if __name__ == "__main__":
    main()
