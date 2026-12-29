"""Re-run the E1 multiline and direct draw samples on the merged working YAML."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ZH = HERE.parents[1]
sys.path.insert(0, str(HERE.parent / "layout-e1/phase3"))
from p3_shared import open_env, yaml, require, SCALES
from p2_shared import engine_get
import p3_direct
import p3_multiline
import p3_risk

DRAFT = ZH / "working/localization/chi/strings.yml"
PIN = "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696"


def switch(env, draft, changes):
    stock = env.values["text"]
    require({k for k in stock if stock[k] != draft[k]} == changes, "working delta")
    require(set(draft) - set(stock) == {"id_portugese_brief"}, "added keys")
    env.values["text"] = draft
    env.getters["text"] = env.lookup = engine_get()(draft, "chi")
    for row in env.rows.values():
        item = draft[row["key"]]
        row["text"] = item[row["branch"]] if row["branch"] else item
    expanded = 0
    for case in env.cases:
        if case["key"] in changes and case.get("args") is not None:
            result = env.lookup(case["key"], *case["args"])
            require(not result.startswith("ERR:"), case["key"])
            case["translations"]["text"]["result"] = result
            expanded += 1
    return expanded


def samples(env):
    result = {}
    for kind, source in (("multiline", p3_multiline), ("direct", p3_direct)):
        rows, _ = source.collect(env)
        for r in rows:
            p3_risk.assess(r)
        result[kind] = rows
    require(len(result["multiline"]) == 10395, "E1 multiline population changed")
    return result


def signature(r):
    return [r.get(f) for f in ("key", "control", "scale", "state", "args", "case_id", "member_keys")]


def compare(old, new, changes):
    out = {}
    for kind in old:
        counts = Counter()
        examples = []
        for a, b in zip(old[kind], new[kind], strict=True):
            require(signature(a) == signature(b), ("case", signature(a), signature(b)))
            z = b["scale"]
            for side in ("base", "enhanced"):
                before, after = a["metrics"].get(side), b["metrics"].get(side)
                if before is None or after is None:
                    require(before == after, "missing profile")
                    continue
                if before == after:
                    continue
                delta = set(b.get("member_keys", [])) & changes
                if b["key"] in changes:
                    delta.add(b["key"])
                require(delta, ("unexplained layout change", b["key"], b["control"]))
                counts[(z, side, "changed")] += 1
                for field, value in (("before", before), ("after", after)):
                    if value["issue"] in p3_risk.ISSUES:
                        counts[(z, side, field)] += 1
                if (after["issue"] in p3_risk.ISSUES or before["issue"] in p3_risk.ISSUES
                        or len(after.get("lines", [])) > len(before.get("lines", []))):
                    examples.append(dict(key=b["key"], scale=z, profile=side, control=b["control"],
                                         state=b["state"], basis=b["evidence"],
                                         before=before["issue"], after=after["issue"],
                                         old_lines=len(before.get("lines", [])),
                                         lines=len(after.get("lines", [])), limit=after.get("limit")))
        out[kind] = dict(conditions=len(old[kind]), by_scale={
            str(z): {p: {t: counts[(z,p,t)] for t in ("changed", "before", "after")}
                     for p in ("base", "enhanced")} for z in SCALES}, cases=examples)
    return out


def report():
    raw = DRAFT.read_bytes()
    require(sha256(raw).hexdigest() == PIN, "working dictionary SHA")
    with (HERE / "approved.csv").open(encoding="utf-8-sig", newline="") as f:
        changed = {r["键路径"].split("/")[0] for r in csv.DictReader(f)}
    require(len(changed) == 232, "scope")
    draft = yaml.load(raw, Loader=yaml.CSafeLoader)
    with open_env() as env:
        old = samples(env)
    with open_env() as env:
        args = switch(env, draft, changed)
        new = samples(env)
    return dict(build=25892462, source="v1.5.3", paired_font="enhanced-v1.1.0",
                working_sha256=PIN, arguments_replayed=args, live_game_tested=False,
                **compare(old, new, changed))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    result = report()
    data = (json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    dst = HERE / "text-layout.json"
    if parser.parse_args().record:
        dst.write_bytes(data)
    require(dst.read_bytes() == data, "text layout evidence mismatch")
    for kind in ("multiline", "direct"):
        print(kind, result[kind]["conditions"], result[kind]["by_scale"])
