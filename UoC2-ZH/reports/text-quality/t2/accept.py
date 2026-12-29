"""Independent, read-only scope, sampling, title reuse and side-by-side layout checks."""
import argparse
from collections import Counter,defaultdict
from copy import deepcopy
import json
from pathlib import Path
import sys
import re
from itertools import combinations

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import (STATUS,WORK,STAGE,PINS,read,table,sha,sheet,js,outputs,require,parts,controls)
from delta import yaml,parse
from unit_contexts_152 import collect


def identity(edited,rows):
    context=collect(entries=list(rows.values()))
    after=defaultdict(set)
    before=defaultdict(set)
    counts=Counter()
    for n,item in context["units"].items():
        title=edited.get(n,rows[n]["text"])
        for p in item["occurrences"]:
            if p["unit_id"] is None or p["field"]!="name_brief":
                continue
            event=(p["owner"],p["scenario"],p.get("variant") or "")
            before[event,rows[n]["text"]].add((p["unit_id"],n))
            after[event,title].add((p["unit_id"],n))
            if n in edited:
                counts[p["kind"]]+=1
    hits=[]
    for (event,name),cases in after.items():
        if len(cases)<2:
            continue
        for (a,n),(b,m) in combinations(sorted(cases),2):
            if a!=b and n!=m and (n in edited or m in edited) and rows[n]["text"]!=rows[m]["text"]:
                hits.append(dict(event=event,units=[a,b],numbers=[n,m],title=name))
    return dict(affected=counts,original_sets=len(before),proposed_sets=len(after),new_same_scenario_names=hits)


def validate():
    require(all(sha(p)==PINS[p] for p in (WORK,STATUS)),"工作稿变化")
    live={w["n"]:w for w in read(STATUS)["entries"]}
    labels={int(x["n"]):x for x in table(STAGE/"inventory.csv") if x["n"]}
    before={k:v[0] for k,v in parse(WORK.read_bytes(),"work").items()}
    overlay=deepcopy(before)
    frozen={n for n,x in labels.items() if x["protected"]=="1"}
    changes={}
    t2=set()
    for folder in (D.parent/"t1",D):
        for x in table(folder/"proposals.csv"):
            n=int(x["n"])
            path=tuple(x["k"].split("/"))
            item=live[n]
            require(item["k"]==x["k"] and n not in changes and before[path]==item["text"]==x["before"],("底本",n))
            new=x["text"]
            require(new.strip() and new!=item["text"] and parts(new)==parts(item["en"])
                    and controls(new)==controls(item["en"]) and "\0" not in new
                    and new.count("\n")==item["en"].count("\n") and new.endswith("\n")==item["en"].endswith("\n"),
                    ("占位符或换行",n))
            if folder==D:
                t2.add(n)
            changes[n]=overlay[path]=new
    require(set(changes)&frozen=={8368,8641} and not (t2&frozen) and len(frozen)==50,"样本范围")
    require(len(overlay)==len(before)==16852 and sum(overlay[k]!=v for k,v in before.items())==len(changes),"改动范围")
    require(changes[8368]==changes[8370] and changes[8641].split("，",1)[1] in changes[8744],"T1 同步说明")
    require(all(live[k]["text"] in changes[n] for n,k in ((9561,12562),(9563,12561),(9619,12562))),"教程")
    require(all("加农炮" in changes[n] for n in (3308,3309,3386,3387,3412,3413,3936,3937)),"火炮分类")
    require(changes[4762]=="英第2" and changes[4541]==changes[4708] and 4452 not in changes,"司令部")
    data=table(D/"decisions.csv")
    ids={int(r["n"]) for r in data}
    require(len(data)==len(ids)==8664 and ids=={n for n,x in labels.items() if x["group"]=="T2"},"范围")
    require(t2=={int(x["n"]) for x in data if x["decision"]=="建议修改"},"提案")
    lookup={int(x["n"]):x for x in data}
    checks=read(D/"checks.json")["unchanged_checks"]
    selected=[]
    for group,test in checks.items():
        drawn=set(test["sample"])
        require(len(drawn)*100>=test["population"]*test["percent"],"样本下界")
        for code,numbers in test["groups"].items():
            require(drawn.intersection(numbers),("抽样漏组",code))
            for n in sorted(drawn.intersection(numbers)):
                x=lookup[n]
                require(x["decision"] in ("保留","沿用") and not x["text"] and x["working"]==live[n]["text"],("抽样",n))
                anchor=test["anchors"].get(code)
                if group=="units":
                    for k in ("english","working"):
                        require(re.sub("[0-9]+","#",x[k])==re.sub("[0-9]+","#",lookup[anchor][k]),("模板错配",n))
                    require(re.findall("[0-9]+",x["english"])==re.findall("[0-9]+",x["working"]),("番号",n))
                selected.append(dict(n=n,group=group,template=code,anchor=anchor or "",english=x["english"],working=x["working"]))
    roster=table(D/"units/us-regiments.csv")
    require(len(roster)==len({x["regiment"] for x in roster})==108 and
            Counter(Counter(x["reference_division"] for x in roster).values())=={3:36},"战序编组")
    require(all(changes[int(x["n"])]==x["proposal"] and x["label"]=="4050" for x in roster),"战序身份")
    geometry=table(D/"layout/d1-pairs.csv")
    d1=read(D/"layout/d1.json")
    require(d1["working"]==PINS[WORK] and not d1["live_game"] and
            all(item["viewport_covers_title_strip"] for item in d1["viewport"].values()),"D1 视口")
    for scale in ("100","150","200"):
        measured=[r for r in geometry if r["scale"]==scale]
        require(len(measured)==d1["changed_pairs"] and
                sum(bool(r["introduced"]) for r in measured)==d1["scale"][scale]["new"],"D1 统计")
        require(all(r["title"]==changes.get(int(r["n"]),live[int(r["n"])]["text"]) for r in measured),"D1 题名")
    require({int(x["n"]) for x in table(D/"layout/entry.csv")}==t2,"入口遗漏")
    require({r["key"] for r in table(D/"layout/d1-titles.csv")}==
            {live[n]["k"] for n in t2 if live[n]["k"].startswith("id_unit_name_brief_")},"短名遗漏")
    seen=identity({n:v for n,v in changes.items() if n in t2},live)
    require(not seen["new_same_scenario_names"],"新同场重名")
    report=dict(dictionary_keys_after_simulation=len(overlay),reviewed_drafts=len(changes),t2=len(t2),
      protected_unchanged_in_t2=len(frozen),t1_original_sample_exceptions=sorted(frozen & changes.keys()),
      checked_by_group=Counter(r["group"] for r in selected),unit_reuse=seen,
      d1_150=d1["scale"]["150"],working_sha256=sha(WORK),saved_or_installed=False,
      test_kind="in-memory text overlays and offline D1 image metrics only",live_game_tested=False)
    return {"acceptance.json":js(report),"sample.csv":sheet(sorted(selected,key=lambda x:x["n"]))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(D,validate(),p.parse_args().record)
