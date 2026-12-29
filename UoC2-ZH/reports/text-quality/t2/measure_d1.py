"""Render the changed white and blue pairs with the unmodified released D1 font and original renderer."""
from pathlib import Path
from collections import Counter
from copy import deepcopy
import sys
import argparse
import json

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import PINS, WORK, STATUS, REPORTS, sha, read, js, outputs, table, sheet, require
sys.path.insert(0,str(REPORTS/"director-integration"))
import d1_replay as d1


def letter_cases():
    cases=[]
    for r in table(D/"units/contexts.csv"):
        if r["scenario"]=="yerevan" and r["text"].endswith(" a"):
            cases.append(dict(n=r["n"],k=r["key"],before=r["text"],text=r["text"][:-2]+"（a）"))
    require(len(cases)==20,"字母分组")
    return cases


def run(edits,letters=False):
    require(sha(WORK)==PINS[WORK] and sha(STATUS)==PINS[STATUS],"冻结输入变化")
    frozen,base,font,unit,report,roster,_,designs=d1.inputs(WORK.read_bytes())
    trial=deepcopy(base)
    by_key={r["k"]:r["n"] for r in read(STATUS)["entries"]}
    for r in edits:
        key=r["k"]
        require(by_key[key]==int(r["n"]) and base[key]==r["before"] and r["text"]!=base[key],"提案底本")
        trial[key]=r["text"]
    with d1.runtime(font) as (rt,paths):
        pairs,actual,_=d1.pair_inventory(roster,rt.p.GAME)
        cases,omitted=d1.candidates(base,trial,pairs,actual)
        relevant=[r for r in cases if r[3]!=r[4] or r[5]!=r[6]]
        compound={r["first"]+r["second"] for r in designs.values() if r["second"]}
        templates={r["first"]+r["second"]:r for r in designs.values()}
        layouts=d1.menu.layouts(rt,active=unit)
        asset=rt.p.yaml.safe_load((rt.p.BASE/"config/constants.yml").read_bytes())["asset"]["scale"]
        require(asset==2 and len(roster)==6399,"正式 D1 规模变化")
        outer={}
        for scale in layouts:
            app,_,internal=d1.menu._internal(rt,scale,unit)
            viewport=d1.menu._outer(rt,app,internal,scale)
            require(internal==layouts[200],"增援内画布变化")
            outer[str(scale)]=viewport
        measured=d1.detect(rt,paths,unit,layouts,relevant,compound,asset)
        refs={(k,t):ref for k,t,_,_,_,_,_,ref in relevant}
        by_title={}
        for r in roster.values():
            k=r["key"]
            if base[k]==trial[k]:
                continue
            name=trial[k]
            design=templates.get(name,{})
            by_title[k]=dict(n=by_key[k],key=k,previous=base[k],draft=name,
                leading=len(name)-len(name.lstrip(" ")),frozen_title=int(name in templates),
                pixels_at_100=design.get("size",""),design_prefix=design.get("prefix",""),
                paired_kinds=len(pairs[k]))
        rows=[]
        for scale,check in measured.items():
            require(len(check["changed_and_findings"])==len(relevant),"未逐对回放")
            for diff in check["changed_and_findings"]:
                k,t=diff["key"],diff["kind"]
                ref=refs[k,t]
                label=actual.definitions[t][1]["name_brief"]
                a,b=diff["formal"],diff["working"] # The two inputs to detect() were working and trial.
                require(a['title']==base.get(k,k) and b['title']==trial.get(k,k),"前后称谓错误")
                rows.append(dict(scale=scale,n=by_key.get(k,""),blue_n=by_key.get(label,""),kind=t,
                    deployed=int("unit" in ref),enroute=int("enroute_unit" in ref),title=b["title"],blue=b["subtitle"],
                    before=a["title"],before_blue=a["subtitle"],current_issues="、".join(a["issues"]),
                    proposed_issues="、".join(b["issues"]),introduced="、".join(diff["new_issues"]),
                    improved="、".join(sorted(set(a["issues"])-set(b["issues"]))),
                    frame=b["frame"],emblem=b["emblem"],label_gap=b["subtitle_gap"],
                    label_hits=b["subtitle_pixel_hits"],hits=b["model_hits"],title_area=b["title_area"],
                    model_area=b["model_area"],before_hits=a["model_hits"],before_title_area=a["title_area"],
                    before_model_area=a["model_area"]))
        changed={r["k"] for r in edits if r["k"].startswith("id_unit_name_brief_")}
        summary=dict(working=sha(WORK),font=d1.digest(font),tool=sha(Path(d1.__file__)),live_game=False,
                     frozen_formal=d1.formal.counts(roster),
                     title_keys=len(by_title),already_listed=sum(v["frozen_title"] for v in by_title.values()),
                     outside_roster=sorted(changed-by_title.keys()),omitted_from_corpus=omitted,
                     changed_pairs=len(relevant),deployed=sum("unit" in x[-1] for x in relevant),
                     enroute=sum("enroute_unit" in x[-1] for x in relevant),
                     conditions_only=sum(not x[-1] for x in relevant),viewport=outer,scale={})
        for scale in measured:
            active=[r for r in rows if r["scale"]==scale]
            summary["scale"][scale]=dict(pairs=len(active),baseline=sum(bool(r["current_issues"]) for r in active),
                proposed=sum(bool(r["proposed_issues"]) for r in active),
                new=sum(bool(r["introduced"]) for r in active),
                improved=sum(bool(r["improved"]) for r in active),
                new_title_ids=sorted({r["n"] for r in active if r["introduced"]},key=str),
                new_issues=Counter(i for r in active for i in r["introduced"].split("、") if i),
                enroute_new=sum(bool(r["introduced"]) and r["enroute"] for r in active))
    if letters:
        return {"letters.csv":sheet(rows)}
    return {"d1.json":js(summary),"d1-pairs.csv":sheet(rows),"d1-titles.csv":sheet(sorted(by_title.values(),key=lambda r:r["n"]))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    outputs(D/"layout",run(table(D/"proposals.csv")),args.record)
    outputs(D/"layout",run(letter_cases(),letters=True),args.record)
