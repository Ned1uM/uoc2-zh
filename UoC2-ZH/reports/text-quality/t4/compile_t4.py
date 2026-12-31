"""Compile T4 and the T1 narrative returns. Source decisions are never edited in place."""
import argparse,csv,json,re,sys
from pathlib import Path
from collections import Counter,defaultdict

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STAGE,STATUS,WORK,PINS,BUILD,BASE,read,sha,table,js,sheet,require,parts,controls,outputs
from delta import yaml
from prepare import P
from t4.lead import resolve

SCOPE={"army":174,"story":514,"dispatch":558}


def lines(path):
    return [json.loads(s) for s in path.read_text(encoding="utf8").splitlines()]


def tsv(path):
    with path.open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def make(n,w,meta,group,x):
    decision=x["decision"]
    require(decision in ("保留","保护样本","建议修改","待补证","沿用"),("判定",n))
    require(x["method"] in ("逐条复核","保护样本","沿用证据","待补证"),("核查方式",n))
    require((decision=="保护样本")==(meta["protected"]=="1")==(w["batch"]=="A00"),("确认样本",n))
    require((decision=="建议修改")==("text" in x)==bool(x.get("priority")),("建议格式",n))
    evidence=x["evidence"]
    if isinstance(evidence,list):
        evidence=" / ".join(evidence)
    require(x["note"].strip() and evidence.strip() and meta["path"]==w["k"],("缺依据或词键",n))
    return dict(n=n,k=w["k"],module=w["module"],batch=group,focus=meta["focus"],working_line=meta["working_line"],
                decision=decision,method=x["method"],priority=x.get("priority",""),english=w["en"],working=w["text"],
                text=x.get("text",""),reason=x["note"],evidence=evidence)


def milestones(live,meta,cases):
    source=defaultdict(list)
    for item in tsv(D/"milestones/sources.tsv"):
        for n in item["ids"].split():
            source[int(n)].append(item["source"]+" "+item["url"])
    returns={int(r["n"]) for r in table(D.parent/"t1/decisions.csv") if r["batch"]=="milestones"
             and r["decision"]=="待补证" and r["followup"]=="T4 叙事连读"}
    index={int(x["details"]):x for x in table(D.parent/"t1/milestones/triggers.csv") if x["details"].isdigit()}
    configs={}
    titles={v["k"]:n for n,v in cases.items() if v["batch"]=="story"}
    prior={int(r["n"]):r["text"] for f in ("t1/proposals","t3/proposals","t3/linked") for r in table(D.parent/(f+".csv"))}
    rows={}
    pairs=[]
    scenes=table(D.parent/"t3/scenario_data/contexts.csv")
    for order in tsv(D/"milestones/review.tsv"):
        n=int(order["n"])
        require(n in returns and n not in rows and n not in prior,("T1 联动范围",n))
        w=live[n]
        link=index[n]
        s=link["source"]
        if s not in configs:
            configs[s]=yaml.load((P/s).read_bytes(),Loader=yaml.CSafeLoader)["milestones"]
        code=w["k"].removeprefix("id_super_tooltip_milestone_"+link["campaign"]+"_").removesuffix("_details")
        obj=configs[s][code]
        require(obj["scenario_name"]==link["scene"],("实际场景",n))
        t=titles[obj["name_brief"]]
        title=cases[t]
        trigger=int(link["n"])
        require(live[trigger]["text"].strip()==link["prompt"],("原提示",n))
        status=order["status"]
        proposed=status in ("P1","P2","P3")
        require(proposed==(order["draft"]!="-") and (status!="P1" or source[n]),("详情",n))
        x=dict(decision="建议修改" if proposed else status,method="待补证" if status=="待补证" else "逐条复核",
               note=order["reason"],evidence=[s+"#"+code,"t1/milestones/triggers.csv#"+str(trigger),"标题 #"+str(t),*source[n]])
        if proposed:
            x.update(priority=status,text=order["draft"].replace("|","\n")+"\n")
        rows[n]=make(n,w,meta[n],"milestones",x)
        refs=[r for r in scenes if r["owner"]==link["campaign"] and r["scenario"]==link["scene"] and not r["variant"]]
        require(len(refs)==1,("场景缺失",n))
        ctx=refs[0]
        pairs.append(dict(n=n,campaign=link["campaign"],scenario=link["scene"],source=s,trigger=trigger,
                          condition=prior.get(trigger,live[trigger]["text"]).strip(),title_id=t,
                          title=title["text"] or title["working"],scene_title=prior.get(int(ctx["title"]),link["name"]),
                          situation=ctx["situation"],dispatch=ctx["dispatch"],decision=x["decision"]))
    require(returns==rows.keys() and len(returns)==135 and set(source)<=returns,"里程碑回收范围")
    return rows,pairs


def readable(rows):
    # Make source padding inside multi-line CSV fields explicit without changing dictionary bytes.
    out=[]
    for row in rows:
        r=row.copy()
        for k in ("english","working"):
            require("␠" not in r[k],"原文已含空格记号")
            r[k]=re.sub(r" +(?=\n)",lambda m:"␠"*len(m[0]),r[k])
            require(r[k].replace("␠"," ")==row[k],"空格转写")
        out.append(r)
    return sheet(out)


def build():
    require(all(sha(p)==PINS[p] for p in (WORK,STATUS)),"工作底本指纹变化")
    require(sha(STAGE/"inventory.csv")==read(STAGE/"summary.json")["evidence"]["inventory.csv"],"T0 范围变化")
    live={x["n"]:x for x in read(STATUS)["entries"]}
    meta={int(x["n"]):x for x in table(STAGE/"inventory.csv") if x["n"]}
    cases={}
    pilot={}
    for g,count in SCOPE.items():
        items=lines(D/g/"findings.jsonl")
        trial=[x["n"] for x in lines(D/g/"pilot.jsonl")]
        require(len(items)==count and len(set(trial))==len(trial)==30 and set(trial)<={x["n"] for x in items},("试审及扩批",g))
        pilot[g]=trial
        for x in items:
            n=x["n"]
            w=live[n]
            expected="army" if w["module"]=="army_text" else "dispatch" if w["module"].startswith("scenarios") else "story"
            require(meta[n]["group"]=="T4" and n not in cases and g==expected,("越界或重复",n))
            cases[n]=make(n,w,meta[n],g,x)
    require(set(cases)=={n for n,x in meta.items() if x["group"]=="T4"},"主表不完整")
    changes=resolve(cases)
    linked,pairs=milestones(live,meta,cases)
    numeric=[]
    def extract(batch):
        edits=[]
        for n,x in sorted(batch.items()):
            if not x["text"]:
                continue
            en,before,after=x["english"],x["working"],x["text"]
            require(after!=before and after.strip() and "\0" not in after and "\r" not in after
                    and parts(after)==parts(en) and controls(after)==controls(en)
                    and after.count("\n")==en.count("\n") and after.endswith("\n")==en.endswith("\n")
                    and x["priority"] in ("P1","P2","P3"),("格式",n))
            edits.append(dict(n=n,k=x["k"],before=before,text=after,priority=x["priority"]))
            nums=lambda s:" ".join(re.findall(r"[0-9]+",s))
            if nums(before)!=nums(after):
                numeric.append(dict(n=n,batch=x["batch"],source_numbers=nums(en),working_numbers=nums(before),
                                    draft_numbers=nums(after),reason=x["reason"],evidence=x["evidence"]))
        return edits
    primary,extra=extract(cases),extract(linked)
    require(len(cases)==1246 and sum(bool(x["focus"]) for x in cases.values())==86 and
            sum(x["decision"]=="保护样本" for x in cases.values())==16,"T4 重点与样本")
    require(cases[117]["decision"]=="待补证" and cases[7672]["decision"]=="待补证","争议项不得误入建议")
    all_items={**cases,**linked}
    counts=lambda seq:Counter(x["decision"] for x in seq.values())
    summary=dict(build=BUILD,working=BASE,sha256=sha(WORK),entries=len(cases),totals=counts(cases),
        methods=Counter(x["method"] for x in cases.values()),focus=counts({n:x for n,x in cases.items() if x["focus"]}),
        batches={g:counts({n:x for n,x in cases.items() if x["batch"]==g}) for g in SCOPE},
        pilots=pilot,t1_linked=counts(linked),numeric_changes=len(numeric),
        priorities=Counter(x["priority"] for x in primary),linked_priorities=Counter(x["priority"] for x in extra),
        decisions_including_t1=len(all_items),proposed_including_t1=len(primary)+len(extra),
        pending_including_t1=sum(r["decision"]=="待补证" for r in all_items.values()),
        merged=0,fonts_modified=False,live_game_tested=False)
    ordered=lambda data:[data[n] for n in sorted(data)]
    return {"decisions.csv":readable(ordered(cases)),"milestones/decisions.csv":readable(ordered(linked)),
        "milestones/pairs.csv":sheet(pairs),"proposals.csv":sheet(primary),"linked.csv":sheet(extra),
        "summary.json":js(summary),"numbers.csv":sheet(numeric),"adjudication.csv":sheet(changes),
        "pending.csv":readable([r for r in ordered(all_items) if r["decision"]=="待补证"])}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,build(),parser.parse_args().record)
