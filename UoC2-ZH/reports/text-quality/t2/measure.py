"""Compare the official, current and proposed Chinese texts in the same E1 contexts. No changes on disk."""
import argparse
from collections import defaultdict,Counter
from copy import deepcopy
from pathlib import Path
import sys
import importlib.util

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import PINS,WORK,STATUS,table,read,sha,outputs,sheet,js,require
spec=importlib.util.spec_from_file_location("t1_e1_test",D.parent/"t1/layout/replay.py")
e1=importlib.util.module_from_spec(spec)
spec.loader.exec_module(e1)


def check(proposals):
    require(sha(WORK)==PINS[WORK] and sha(STATUS)==PINS[STATUS],"工作稿变化")
    base=e1.yaml.load(WORK.read_bytes(),Loader=e1.yaml.CSafeLoader)
    draft=deepcopy(base)
    edits={r["k"]:dict(r,n=int(r["n"])) for r in proposals}
    for k,r in edits.items():
        require(isinstance(base[k],str) and base[k]==r["before"] and r["text"]!=base[k],("提案",k))
        draft[k]=r["text"]
    # Reuse T1's frozen E1 inputs, native wrapping, conditional geometry and glyph checks.
    old,faces,nold=e1.replay(base,edits,with_glyphs=True)
    new,_,nnew=e1.replay(draft,edits)
    require(nold==nnew,"参数化入口变化，单独核对")
    data=[]
    observed=defaultdict(set)
    for kind,items in old.items():
        for a,b in zip(items,new[kind],strict=True):
            require(e1.ordering(a)==e1.ordering(b),("条件不一",kind,b.get("control")))
            owners=sorted(e1.row_paths(b)&edits.keys())
            if not owners:
                continue
            for profile in ("base","enhanced"):
                m0=a["metrics"].get("official")
                m1=a["metrics"].get(profile)
                m2=b["metrics"].get(profile)
                if not m1 or not m2 or m1==m2:
                    continue
                for k in owners:
                    n=edits[k]["n"]
                    old_risk,new_risk=e1.severity(m1),e1.severity(m2)
                    alert=old_risk is not None and new_risk is not None and new_risk>old_risk
                    cid=b["control"]
                    known=cid in faces[k]["confirmed"]
                    if known:
                        observed[n].add(cid)
                    data.append(dict(n=n,control=cid,scale=b["scale"],profile=profile,source=kind,
                        confirmed=int(known),basis=b["evidence"],state=b["state"],
                        official_px=(m0 or {}).get("used"),working_px=m1.get("used"),draft_px=m2.get("used"),
                        box=m2.get("limit"),working=m1.get("text",""),draft=m2.get("text",""),
                        current_issue=m1.get("issue",""),trial_issue=m2.get("issue",""),
                        increased=int(alert),lines_added=len(m2.get("lines",[]))-len(m1.get("lines",[]))))
    coverage=[]
    levels=defaultdict(Counter)
    for item in data:
        if item["profile"]=="enhanced":
            levels[str(item["scale"])][item["basis"]]+=1
    for k,r in edits.items():
        f=faces[k]
        n=r["n"]
        on=[v for v in data if v["n"]==n and v["scale"]==150 and v["profile"]=="enhanced"]
        used=[v for v in on if v["confirmed"]]
        missing=sorted({ch for g in f["glyphs"] for ch in g["introduced"]})
        coverage.append(dict(n=n,confirmed=" ".join(f["confirmed"]),unconfirmed=" ".join(f["candidates"]),
           observed=" ".join(sorted(observed[n])),gap=" ".join(sorted(set(f["confirmed"])-observed[n])),
           status="存在边界依据" if any(v["box"] is not None for v in used) else
                  "仅文字进位" if used else "未取得有效对照" if f["confirmed"] else "入口待证",
           new_glyph_gaps=" ".join(missing),increased=sum(v["increased"] for v in on)))
    alerts=sorted({v["n"] for v in data if v["increased"]})
    report=dict(working_sha256=sha(WORK),proposals=len(coverage),examples=len(data),live_game=False,
          entry_150=Counter(r["status"] for r in coverage),confirmed_missing_cases=[r["n"] for r in coverage if r["gap"]],
          enhanced_levels=levels,risks=alerts,missing_glyphs=[r["n"] for r in coverage if r["new_glyph_gaps"]],
          metrics="individual E1 controls or fragments. Unit panel model and emblem comparisons are in d1-pairs.csv.")
    return {"entry.csv":sheet(coverage),"widths.csv":sheet(data),"widths.json":js(report)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    outputs(D/"layout",check(table(D/"proposals.csv")),args.record)
