"""D1. Render changed complete title/type pairs. Compare T5 with T2 and T3, including inherited risks."""
from pathlib import Path
from collections import Counter
import csv,io,json,sys
from cross_inputs import Corpus,run,D,require,table,read,sheet,js
from t2 import measure_d1
from t2.accept import identity


def build():
    c=Corpus()
    after,edits=c.stage5()
    usable=[x for x in c.delta(after) if c.meta[x["n"]]["module"] in {"units","entities"}]
    result=measure_d1.run(usable)
    summary=json.loads(result["d1.json"])
    prior=[r for part in ("t2","t3") for r in table(D.parent/part/"layout/d1-pairs.csv")]
    current=list(csv.DictReader(io.StringIO(result["d1-pairs.csv"].decode("utf-8-sig"))))
    identity_key=lambda r:(r["n"],r["kind"],r["scale"])
    old={identity_key(x):x for x in prior}
    trial={identity_key(x):x for x in current}
    require(len(old)==len(prior)==630 and len(current)==len(trial),"历史及现役配对")
    require(old.keys()<=trial.keys(),"既有部队覆盖丢失")
    new=[v for k,v in trial.items() if k not in old]
    expected={n for n in edits if c.rows[n]["k"].startswith("id_unit_name_brief_")}
    require({int(x["n"]) for x in new}==expected,"新增部队位置")
    require(all(x==trial[k] for k,x in old.items()),"原 T2/T3 配对像素或状态变化")
    require(not summary["outside_roster"],"正式清单外的改名")
    unit_names={x["n"]:x["text"] for x in usable if x["k"].startswith("id_unit_name_brief_")}
    match=identity(unit_names,c.rows)
    require(not match["new_same_scenario_names"],"新增同场重名")
    summary.update(only_t5=sorted(expected),t2_t3_unchanged=len(old),t5_comparisons=len(new),names=match,
        t5_risks={s:sorted({int(x["n"]) for x in new if x["scale"]==s and x["introduced"]}) for s in ("100","150","200")})
    print(summary["scale"][150] if 150 in summary["scale"] else summary["scale"]["150"],summary["t5_risks"])
    result["d1.json"]=js(summary)
    result["d1-increment.csv"]=sheet(new)
    return result


if __name__=="__main__":
    run(build)
