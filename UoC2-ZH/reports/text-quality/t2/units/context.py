"""Rebuild white-title / combat-type / blue-label references from the stock YAML, outside the runtime."""
from collections import Counter, defaultdict
import argparse
from pathlib import Path
import json
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]))
from baseline import STATUS, WORK, STAGE, PINS, REPORTS, ZH, read, sha, require, sheet, js, outputs, table, BUILD
import unit_contexts_152 as stock


def numbers(n,s):
    return re.findall(r"[0-9]+",s)


def signature(w):
    a,b=w["en"],w["text"]
    numbers_a,numbers_b=numbers(w["n"],a),numbers(w["n"],b)
    if len(numbers_a)==1 and numbers_a==numbers_b:
        return re.sub("[0-9]+","#",a),re.sub("[0-9]+","#",b)


def allof(refs,key):
    return sorted({str(x[key]) for x in refs if x.get(key) is not None})


def make():
    require(all(sha(p)==PINS[p] for p in (WORK,STATUS)), "冻结词典或快照不符")
    source=read(STATUS)["entries"]
    units={r["n"]:r for r in source if r["module"]=="units"}
    idx={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["module"]=="units"}
    raw=stock.collect(entries=source)
    loc=raw["units"]
    require(loc.keys()==units.keys()==idx.keys() and len(loc)==6442, "部队范围变化")
    require(len(raw["packages"])==11 and len(raw["unlinked"])==31, "资料包或未关联数变化")
    names={r["k"]:r["n"] for r in source}
    neighbours=defaultdict(set)
    catalogue=defaultdict(set)
    transitions=defaultdict(set)
    records=[]
    for n,item in loc.items():
        require(item["key"]==units[n]["k"] and units[n]["text"]==item["chinese"],("译文",n))
        for r in item["occurrences"]+item["catalogue"]:
            owner=r["owner"].split("/")[-1].removesuffix(".usc")
            ident=r["owner"]+"#"+str(r["unit_id"])
            if r["unit_id"] is not None:
                catalogue[ident].add(n)
                neighbours[n].add(ident)
        for r in item["occurrences"]:
            require(r["key"]==item["key"],("引用",n))
    for x in raw["renames"]:
        a,b=names.get(x.get("old")),names.get(x.get("new"))
        if a and b and a!=b:
            transitions[a].add(b)
            transitions[b].add(a)
    templates=defaultdict(list)
    for n,r in units.items():
        sig=signature(r)
        if sig:
            templates[sig].append(n)
    groups={code:ns for code,ns in templates.items() if len(ns)>1}
    pairs=[]
    reverse={}
    count=Counter()
    for i,((en,zh),nums) in enumerate(groups.items(),1):
        for n in nums:
            digits=numbers(n,units[n]["en"])[0]
            require(en.replace("#",digits)==units[n]["en"] and zh.replace("#",digits)==units[n]["text"],("模板",n))
            reverse[n]=i
        nat={c for n in nums for c in allof(loc[n]["occurrences"] or loc[n]["catalogue"],"nationality")}
        pairs.append(dict(group=i,english=en,working=zh,count=len(nums),nations=" ".join(sorted(nat)),members=" ".join(map(str,nums))))
    for n,entry in sorted(units.items()):
        info=raw["units"][n]
        actual,catalog=info["occurrences"],info["catalogue"]
        refs=actual or catalog
        days=allof(actual,"appearance_date")
        blue=sorted({names[key] for key in allof(refs,"blue_key") if key in names})
        ids=neighbours[n]
        same=set().union(*(catalogue[k] for k in ids))-{n}
        path=entry["k"]
        source="关卡" if actual else "仅名册" if catalog else "未定位"
        count[source]+=1
        count["full" if path.startswith("id_unit_name_full") else "brief"]+=1
        count["multi_type"]+=len(allof(actual,"type"))>1
        count["shared_id"]+=bool(same)
        count["multi_date"]+=len(allof(actual,"date"))>1
        count["rename"]+=bool(transitions[n])
        count["occurrences"]+=len(actual)
        count["catalogue"]+=len(catalog)
        records.append(dict(n=n,key=path,en=entry["en"],text=entry["text"],state=source,
            origin="units_focus" if idx[n]["focus"] else "units", template=reverse.get(n,""),
            first=days[0] if days else "",last=days[-1] if days else "",count=len(actual),catalogue=len(catalog),
            nations=" ".join(allof(refs,"nationality")),types=" ".join(allof(refs,"type")),
            labels=" ".join(map(str,blue)),unit_ids=" ".join(sorted(set(v.split("/")[-1] for v in ids))),
            same_id=" ".join(map(str,sorted(same))),transition=" ".join(map(str,sorted(transitions[n]))),
            scenario=" ".join(allof(actual,"scenario")),kind=" ".join(allof(actual,"kind")),
            exact=" ".join(allof(actual,"segment_match")),resolution=" ".join(allof(refs,"resolution"))))
    require((count["关卡"],count["仅名册"],count["未定位"])==(5866,557,19),"已有覆盖变化")
    scope=[ZH/"tools/unit_contexts_152.py",REPORTS/"recheck-152/units.md",
           REPORTS/"v1.5.2-unit-review.csv",REPORTS/"v1.5.3-military.csv",REPORTS/"director-integration/approved.csv"]
    return {"contexts.csv":sheet(records),"templates.csv":sheet(pairs),"coverage.json":js(dict(
        build=BUILD, title_entries=len(records), sources={p.relative_to(ZH).as_posix():sha(p) for p in scope},
        types=len(raw["types"]), keys=len(raw["blue"]), unlinked=len(raw["unlinked"]),
        changes=len(raw["renames"]),templates=len(pairs),templated=len(reverse),counts=count,live_game=False))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(HERE,make(),p.parse_args().record)
