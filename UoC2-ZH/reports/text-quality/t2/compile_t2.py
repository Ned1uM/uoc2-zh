"""Integrate the four disjoint T2 groups. This script does not interact with the active review queue."""
from pathlib import Path
import argparse
from collections import Counter,defaultdict
import json
import re
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import (STATUS,WORK,STAGE,PINS,BASE,BUILD,sha,read,table,sheet,js,outputs,require,parts,controls)
from review_risk import sample

GROUPS={"entities":1398,"hqs":824,"units":6165,"units_focus":277}
METHODS={"逐条复核","规则复核","沿用证据","待补证","保护样本"}
DECISIONS={"保留","沿用","建议修改","待补证","保护样本"}
PILOT={"hqs":[4158,4178,4190,4197,4215,4280,4326,4333,4378,4379,4449,4456,4468,4539,4541,4614,4638,4660,4663,4670,4691,4708,4709,4742,4763,4846,4856,4952,4971,4981],"units_focus":[10378,10499,10500,11283,11508,11530,11537,11538,12576,12577,12648,13457,13683,13809,14572,14573,14931,15630,15803,15805,15821,15822,15997,16000,16281,16300,16547,16800]}


def load_rows(p):
    return [json.loads(line) for line in p.read_text(encoding="utf8").splitlines()]


def admissions(corpus,labels,pilot):
    result={}
    ctx={int(x["n"]):x for x in table(D/"units/contexts.csv")}
    for group in ("entities","hqs","units"):
        task="T2-"+group+"-verification"
        items=defaultdict(list)
        anchors={}
        for x in corpus:
            n=x["n"]
            if x["batch"]!=group or x["decision"] not in ("保留","沿用") or n in pilot.get(group,[]):
                continue
            r=labels[n]
            if r["focus"] or r["screening"] or not int(r["e1_confirmed"]):
                continue
            if group=="units":
                w=ctx[n]
                if not w["template"] or w["state"]!="关卡" or w["transition"] or w["same_id"]:
                    continue
                if len(w["nations"].split())!=1 or x["method"]!="规则复核":
                    continue
                key=w["template"]+"/"+w["nations"]
                if key not in anchors:
                    anchors[key]=n
                    continue
            elif x["method"]=="沿用证据" and len(x["english"])<=22 and "\n" not in x["english"]:
                key=x["k"].split("_")[1]
            else:
                continue
            items[key].append(n)
        percent=20 if group=="units" else 10
        selected=sample(task,items,percent)
        result[group]=dict(task=task,percent=percent,anchors=anchors,groups=dict(items),population=sum(map(len,items.values())),sample=selected)
    return dict(pilot=pilot,unchanged_checks=result)


def build():
    for f in (WORK,STATUS):
        require(sha(f)==PINS[f],"冻结数据变化")
    require(sha(STAGE/"inventory.csv")==read(STAGE/"summary.json")["evidence"]["inventory.csv"],"T0 变化")
    labels={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["group"]=="T2"}
    rows={r["n"]:r for r in read(STATUS)["entries"]}
    goals={int(r["n"]):r for r in table(D.parent/"t1/decisions.csv")}
    require(len(labels)==8664 and not labels.keys() & goals.keys(),"T2 归属")
    trial={**PILOT,"entities":[x["n"] for x in load_rows(D/"entities/trial.jsonl")]}
    decisions={}
    edits=[]
    for group,count in GROUPS.items():
        seq=load_rows(D/group/"findings.jsonl")
        require(len(seq)==count,("数量",group))
        for x in seq:
            n=x["n"]
            require(n in labels and n not in decisions,("重复或越界",n))
            meta=labels[n]
            w=rows[n]
            k=w["k"]
            expected="units_focus" if w["module"]=="units" and meta["focus"] else w["module"]
            require(expected==group and meta["path"]==k,("错组",n))
            decision,method=x["decision"],x["method"]
            require(decision in DECISIONS and method in METHODS,("未登记状态",n))
            proof=x["evidence"]
            if isinstance(proof,list):
                proof="；".join(proof)
            require(x["note"].strip() and proof.strip(),("空判断",n))
            protected=meta["protected"]=="1"
            require((w["batch"]=="A00")==protected==(decision=="保护样本"),("样本",n))
            require((decision=="建议修改")==("text" in x),("提案错位",n))
            draft=x.get("text","")
            priority=x.get("priority","")
            if decision=="建议修改":
                require(not protected and draft.strip() and "\x00" not in draft and draft!=w["text"],("改译范围",n))
                require(priority in ("P1","P2","P3"),("优先级",n))
                require(parts(draft)==parts(w["en"]) and controls(draft)==controls(w["en"]) and
                        draft.count("\n")==w["en"].count("\n") and draft.endswith("\n")==w["en"].endswith("\n"),("格式",n))
                if re.findall("[0-9]+",draft)!=re.findall("[0-9]+",w["text"]):
                    require((n==2771 and "38" in w["en"] and "38" in draft) or
                            (n==15805 and w["en"].startswith("I/") and "第1连" in draft),
                            ("数字变化",n))
                edits.append(dict(n=n,k=k,before=w["text"],text=draft,priority=priority))
            decisions[n]=dict(n=n,k=k,module=w["module"],batch=group,focus=meta["focus"],working_line=meta["working_line"],
                decision=decision,method=method,priority=priority,english=w["en"],working=w["text"],
                text=draft,reason=x["note"],evidence=proof)
    require(labels.keys()==decisions.keys(),"有漏项")
    require(all(len(v)==len(set(v))<=30 and all(decisions[n]["batch"]==k for n in v) for k,v in trial.items()),"试审范围")
    require(all(decisions[int(r["title"])]["working"] in r["text"] and not decisions[int(r["title"])]["text"]
                for r in table(D.parent/"t1/tutorial-units.csv")),"T1 教程与部队冲突")
    ordered=sorted(decisions.values(),key=lambda x:x["n"])
    edits.sort(key=lambda x:x["n"])
    focus=[x for x in ordered if x["focus"]]
    require(len(focus)==347 and sum(x["focus"]=="暂译" for x in focus)==22,"T2 优先项")
    checks=admissions(ordered,labels,trial)
    totals=Counter(r["decision"] for r in ordered)
    require(totals["保护样本"]==11 and len(edits)==totals["建议修改"],"T2 样本数")
    evidence=dict(build=BUILD,working=BASE,sha256=sha(WORK),entries=len(ordered),totals=totals,
        methods=Counter(x["method"] for x in ordered),
        focus=Counter(x["decision"] for x in focus),
        tentative=Counter(x["decision"] for x in focus if x["focus"]=="暂译"),
        priorities=Counter(x["priority"] for x in edits),
        batches={group:Counter(x["decision"] for x in ordered if x["batch"]==group) for group in GROUPS},
        examples={g:len(v) for g,v in trial.items()},samples={g:len(v["sample"]) for g,v in checks["unchanged_checks"].items()},
        approved_for_merge=False,merged=0,fonts_modified=False,live_game_tested=False)
    return {"decisions.csv":sheet(ordered),"summary.json":js(evidence),"proposals.csv":sheet(edits),
            "checks.json":js(checks),"pending.csv":sheet([r for r in ordered if r["decision"]=="待补证"])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,build(),parser.parse_args().record)
