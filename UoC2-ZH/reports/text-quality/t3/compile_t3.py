"""Collate geography reviews. Require proof and preserve control strings, samples and ordinals."""
import argparse
import json
import re
import sys
from pathlib import Path
from collections import Counter,defaultdict

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import (STAGE,STATUS,WORK,PINS,BASE,BUILD,sha,read,table,sheet,js,outputs,
                      require,parts,controls)
from review_risk import sample
from t3.place_decisions import decide

SCOPE={"cities":1972,"objectives":1458,"scenario_data":560}
CITIES=[802,903,1068,1162,1206,1227,1246,1323,1427,1439,1548,1553,1669,1856,1859,
        1918,2000,2069,2107,2112,2142,2170,2234,2281,2354,2383,2385,2431,2572,2690]


def lines(p):
    return [json.loads(s) for s in p.read_text(encoding="utf8").splitlines()]


def build():
    require(all(sha(p)==PINS[p] for p in (WORK,STATUS)),"冻结输入有变化")
    require(sha(STAGE/"inventory.csv")==read(STAGE/"summary.json")["evidence"]["inventory.csv"],"T0 清单")
    meta={int(x["n"]):x for x in table(STAGE/"inventory.csv") if x["group"]=="T3"}
    entries={x["n"]:x for x in read(STATUS)["entries"]}
    pilot={"cities":CITIES,"objectives":[x["n"] for x in lines(D/"objectives/trial.jsonl")],
        "scenario_data":[int(s.split("\t")[0]) for s in (D/"scenario_data/pilot.tsv").read_text(encoding="utf-8-sig").splitlines()]}
    require([len(set(pilot[g])) for g in SCOPE]==[30,29,30],"试审范围")
    cases={}
    tests={}
    for group,total in SCOPE.items():
        findings=lines(D/group/"findings.jsonl")
        require(len(findings)==total and set(pilot[group])<={r["n"] for r in findings},("分组",group))
        pool=defaultdict(list)
        for r in findings:
            n=r["n"]
            require(n in meta and n not in cases,("漏项或重复",n))
            w=entries[n]
            m=meta[n]
            require(group==m["module"]==w["module"] and w["k"]==m["path"],("键",n))
            outcome,method=r["decision"],r["method"]
            require(outcome in {"建议修改","待补证","保留","沿用","保护样本"}
                    and method in {"逐条复核","规则复核","沿用证据","待补证","保护样本"},("未知结论",n))
            proof=r["evidence"]
            if isinstance(proof,list):
                proof=" / ".join(proof)
            require(r["note"].strip() and proof.strip(),("缺证据",n))
            require((w["batch"]=="A00")==(m["protected"]=="1")==(outcome=="保护样本"),("样本",n))
            draft=r.get("text","")
            priority=r.get("priority","")
            require((outcome=="建议修改")==("text" in r)==bool(priority),("改译与判定",n))
            if outcome=="建议修改":
                require(priority in ("P1","P2","P3") and draft.strip() and "\0" not in draft and draft!=w["text"]
                        and parts(draft)==parts(w["en"]) and controls(draft)==controls(w["en"])
                        and draft.count("\n")==w["en"].count("\n") and draft.endswith("\n")==w["en"].endswith("\n"),
                        ("格式",n))
                require(re.findall(r"\d+",draft)==re.findall(r"\d+",w["text"]) or
                        (n==7241 and draft==w["text"].replace("第一次","第1次") and "1st" in w["en"]),("数字变化",n))
            elif (outcome in ("沿用","保留") and method in ("沿用证据","规则复核") and not m["focus"]
                  and not m["screening"] and int(m["e1_confirmed"]) and n not in pilot[group]
                  and "\n" not in w["text"] and len(w["text"])<=15 and len(w["en"])<=30):
                pool[method+"/"+w["k"].split("_")[1]].append(n)
            cases[n]=dict(n=n,k=w["k"],module=group,batch=group,focus=m["focus"],working_line=m["working_line"],
                         decision=outcome,method=method,priority=priority,english=w["en"],working=w["text"],
                         text=draft,reason=r["note"],evidence=proof)
        name="T3-"+group+"-verification"
        selected=sample(name,pool,10) if pool else []
        require(all(set(v)&set(selected) for v in pool.values()),"抽样漏组")
        tests[group]=dict(task=name,percent=10,population=sum(map(len,pool.values())),groups=dict(pool),sample=selected)
    require(len(meta)==3990 and cases.keys()==meta.keys(),"T3 完整性")
    changes=decide(D,cases)
    for n,r in cases.items():
        if not r["text"]:
            continue
        require(parts(r["text"])==parts(r["english"]) and controls(r["text"])==controls(r["english"])
                and r["text"].count("\n")==r["english"].count("\n")
                and r["text"].endswith("\n")==r["english"].endswith("\n")
                and (n==7241 or re.findall(r"\d+",r["text"])==re.findall(r"\d+",r["working"])),("终稿格式",n))
    rows=[cases[n] for n in sorted(cases)]
    edits=[dict(n=r["n"],k=r["k"],before=r["working"],text=r["text"],priority=r["priority"]) for r in rows if r["text"]]
    focus=[x for x in rows if x["focus"]]
    require(len(focus)==18 and {x["n"] for x in rows if x["decision"]=="保护样本"}=={5361,5657},"保护及变更范围")
    checked=[cases[n] for g in tests.values() for n in g["sample"]]
    summary=dict(build=BUILD,working=BASE,sha256=sha(WORK),entries=len(rows),
        totals=Counter(r["decision"] for r in rows),methods=Counter(r["method"] for r in rows),
        focus=Counter(x["decision"] for x in focus),priorities=Counter(x["priority"] for x in edits),
        batches={g:Counter(r["decision"] for r in rows if r["module"]==g) for g in SCOPE},
        examples={g:len(v) for g,v in pilot.items()},samples={g:len(v["sample"]) for g,v in tests.items()},
        approved_for_merge=False,merged=0,fonts_modified=False,live_game_tested=False)
    return {**changes,"decisions.csv":sheet(rows),"summary.json":js(summary),"checks.json":js(dict(pilot=pilot,unchanged_checks=tests)),
            "proposals.csv":sheet(sorted(edits,key=lambda r:r["n"])),"sample.csv":sheet(checked),
            "pending.csv":sheet([r for r in rows if r["decision"]=="待补证"])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,build(),parser.parse_args().record)
