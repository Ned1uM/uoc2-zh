"""Apply the repository's deterministic recheck sample to eligible T1 retentions out of queue."""
import sys
import json
import re
from collections import defaultdict
from pathlib import Path
import argparse

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from baseline import read, STATUS, STAGE, table, require, js, outputs
from review_risk import risk, sample_plan


def plan():
    rows={r["n"]:r for r in read(STATUS)["entries"]}
    inputs={r["n"]:r for r in map(json.loads,(STAGE/"t1.input.jsonl").read_text(encoding="utf8").splitlines())}
    labels={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["group"]=="T1"}
    data=[json.loads(line) for line in (HERE/"interface/findings.jsonl").read_text(encoding="utf8").splitlines()]
    # Handled separately by the lead. Only low-risk retentions with a confirmed control are eligible.
    trial={4983,4984,4995,5001,5264,5265,5266,5267,*range(6823,6829),9860,9861,9862,9869,9870,
           *range(9925,9932),10030,10031,10032}
    exclude=trial|{5001,9789,9790,9916,10048,10087}
    require(len(data)==len({r["n"] for r in data})==1054,"interface review subset")
    samples={}
    for percent in (10,20):
        group=defaultdict(list)
        answers=[]
        for x in data:
            n=x["n"]
            row, meta=rows[n],labels[n]
            if (n in exclude or x["decision"]!="保留" or meta["screening"] or meta["focus"] or
                not int(meta["e1_confirmed"]) or risk(row)!=("P2","普通文本，需确认语境")):
                continue
            short=len(row["en"])<=22 and "\n" not in row["en"]
            if short!=(percent==10):
                continue
            group[row["module"]].append(n)
            answers.append(dict(n=n,note=x["note"]))
        spec=dict(task="T1-interface-"+str(percent),percent=percent,pilot_passed=True,
                  evidence="reports/text-quality/t1/interface/README.md",groups=dict(group))
        sources=[inputs[r["n"]] for r in answers]
        chosen,other=sample_plan(spec,rows,sources,answers)
        require(not other,"sample assignment")
        samples[str(percent)]=dict(plan=spec,count=len(answers),sample=chosen)
    return dict(pilot=sorted(trial),samples=samples)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    args=p.parse_args()
    data=plan()
    outputs(HERE,{"sample.json":js(data)},args.record)
    print([(k,v["count"],len(v["sample"]))for k,v in data["samples"].items()])
