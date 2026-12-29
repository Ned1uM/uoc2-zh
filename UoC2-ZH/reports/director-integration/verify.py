"""Verify the unversioned merge against v1.5.3 and the approved leaf-level table."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ZH = HERE.parents[1]
sys.path.insert(0, str(ZH / "tools"))
from build_candidate import baseline, candidate_data, release_status
from candidate_checks import regression
from check_scenario_refs import check_data
from check_terms import scan as terms
from delta import yaml
from prepare import read, sha
from project_status import require
from review_cycle import edit_digest, snapshot
from supplements import reviewed_supplements

SCOPE = HERE.parent / "director-integration-scope.json"
PIN = "f3e8d542b9f68f14fc1135a8a024502742b2ad46ad4fe1565f38f3199123bffc"
WORK = ZH / "working/localization/chi/strings.yml"
EXTRA = "id_portugese_brief"


def verify():
    scope = read(SCOPE)
    require(sha(SCOPE) == PIN and sha(HERE/"approved.csv") == scope["approved_sha256"]
            and sha(HERE/"supplements.csv") == scope["extension_sha256"], "approval files")
    with (HERE/"approved.csv").open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    fixes = {int(r["序号"]): r for r in rows}
    require(len(fixes) == len(rows) == 233 and
            {g: sorted(n for n, r in fixes.items() if r["组别"] == g) for g in scope["scope"]}
            == scope["scope"], "approved branch count")
    require(edit_digest((n, r["正式版译文"], r["批准译文"]) for n, r in fixes.items())
            == scope["edits_sha256"], "edits digest")
    version, build = scope["base_tag"], scope["build"]
    stable, old = baseline(version, build)
    require(stable["status_sha256"] == scope["base_status_sha256"] and
            stable["yaml_sha256"] == scope["base_yaml_sha256"], "stable source")
    before = release_status(version)["entries"]
    active, merged, added = snapshot()
    require(merged == 16805 and not added and all(not r["review"].startswith("待") for r in active.values()),
            "review queue")
    changed = set()
    for item in before:
        n = item["n"]
        now = active[n]
        if n not in fixes:
            require(item == now, ("unapproved change", n))
            continue
        row = fixes[n]
        require(item["batch"] != "A00" and item["review"] == now["review"]
                and item["k"] == row["键路径"] == now["k"] and item["text"] == row["正式版译文"]
                and now["text"] == row["批准译文"] != item["text"] and row["依据"] in now["review_note"],
                ("active review", n))
        changed.add(item["k"].split("/")[0])
    require(len(changed) == 232, "top-level diff")
    data, expected, backlog, edits, info, keys = candidate_data(version, build, scope["scope"], scope=scope)
    require(WORK.read_bytes() == data, "master file is stale")
    require(len(backlog) == 22 and len(edits) == 233 and info["added_since_stable"] == 1,
            "deferred or edited count")
    require(set(expected)-set(old) == {(EXTRA,)} and expected[EXTRA,][0] == "葡萄牙", "new key")
    require({k for k in old if expected[k][0] != old[k][0]} ==
            {tuple(r["键路径"].split("/")) for r in fixes.values()}, "raw YAML leaves")
    regression({n: expected[key][0] for n, key in keys.items()}, revised_objectives=True)
    extras = reviewed_supplements(build, scope["supplements_sha256"])
    refs = check_data(data, "working", additions=extras)
    counts, flags = terms(list(active.values()))
    require(not flags, "terms")
    raw = yaml.load(data, Loader=yaml.CSafeLoader)
    sys.path.insert(0, str(HERE.parent/"layout-e1/phase2"))
    from p2_shared import engine_get
    lookup = engine_get()(raw, "chi")
    require(lookup(EXTRA) == "葡萄牙" and lookup(fixes[5225]["键路径"], 123, 47)
            == fixes[5225]["批准译文"].format(123, 47), "reward and nationality")
    for arg in [0, 1, "1", 2, 3, 4, 12]:
        require(lookup("idp_n_stragglers_reorgd", arg) == f"整编失散官兵消耗 {arg} 个指挥点", "plural")
    numbers = [n for n, r in fixes.items() if re.findall("[0-9]+",r["正式版译文"]) !=
               re.findall("[0-9]+",r["批准译文"])]
    require(numbers == [23,192,2772,3090,3091,3311,3321,3385,3774,3775,3800,5225,8366,8635,8642,9476,9862],
            "unexpected number change")
    require(len(raw) == 16797 and len(expected) == 16852, "master size")
    protected = sum(x["batch"] == "A00" and x["en"] is not None for x in before)
    require(protected == 50 and merged == 16805 and not added, "sample count")
    return dict(scope_sha256=PIN, master=info, top_keys=len(raw), changed_existing_keys=len(changed),
                approved_decisions=Counter({kind: len({r["键路径"].split("/")[0] for r in rows
                                                        if r["处理"] == kind}) + (kind == "采纳")
                                            for kind in ("采纳", "改后采纳")}),
                added_key=EXTRA, new_reviews=added, merged=merged, terms=sum(counts.values()),
                protected=protected, numbers=numbers,
                scenarios=refs, archive_created=False, installed=False, live_game_tested=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result = verify()
    evidence = HERE / "acceptance.json"
    encoded = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if args.record:
        evidence.write_bytes(encoded)
    require(evidence.read_bytes() == encoded, "acceptance evidence mismatch")
    print(result["master"]["yaml_sha256"], result["approved_decisions"], result["protected"], sha(evidence))
