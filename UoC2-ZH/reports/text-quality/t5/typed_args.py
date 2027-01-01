"""Replay E1's typed examples using a pinned lookup function, rebuilding every nested translation first."""
from collections import Counter
from datetime import date
from pathlib import Path
import json,locale,sys
from cross_inputs import D,Corpus,WORK,E1,STATUS,read,table,require,run,sheet,js,yaml,parts
sys.path.insert(0,str(E1/"phase2"))
from p2_shared import engine_get,load_packages


def overlay(corpus,values):
    mapping=yaml.load(WORK.read_bytes(),Loader=yaml.CSafeLoader)
    for n,v in values.items():
        k,_,suffix=corpus.rows[n]["k"].partition("/")
        if suffix:
            part=suffix
            require(mapping[k][part]==corpus.raw[n],("复数键",n))
            mapping[k][part]=v
        else:
            require(mapping[k]==corpus.raw[n],("单键",n))
            mapping[k]=v
    return mapping


def expand(context,item):
    dictionary,get=context
    k=item["key"]
    args=json.loads(item["args"])
    kinds=json.loads(item["types"])
    require(len(args)==len(kinds),"实参数量")
    for i,kind in enumerate(kinds):
        if kind=="date":
            args[i]=date.fromisoformat(args[i])
        elif kind=="tuple":
            args[i]=tuple(args[i])
        require(type(args[i]).__name__==kind,("类型",item["case_id"]))
    inner=json.loads(item["inner"])
    refs=[]
    for slot,word in inner.get("inner_keys",{}).items():
        refs.append(word)
        args[int(slot)]=get(word,*inner.get("inner_args",{}).get(str(slot),[]))
    for slot,words in inner.get("joined_keys",{}).items():
        refs.extend(words)
        args[int(slot)]=", ".join(get(word) for word in words)
    obj=dictionary[k]
    branch=""
    if isinstance(obj,dict):
        branch=args[0] if args and args[0] in obj else "default"
        obj=obj[branch]
    text=get(k,*args)
    require("ERR:" not in text and len(args)>=len(parts(obj)),("格式化出错",k,args))
    require(text==obj.format(*args),("查词与格式展开差异",k))
    state="unused" if len(args)>len(parts(obj)) else "ok"
    return dict(text=text,branch=branch,state=state,refs=" ".join(refs))


def verify(c,after):
    require(locale.setlocale(locale.LC_TIME,"C")=="C","冻结探针约定的日期区域")
    formal=yaml.load(load_packages()[0],Loader=yaml.CSafeLoader)
    work=overlay(c,c.raw)
    start=overlay(c,c.draft)
    draft=overlay(c,after)
    make=engine_get()
    snapshots=[(v,make(v,"chi")) for v in [formal,work,start,draft]]
    out=[]
    unresolved=[]
    data=table(E1/"phase2/arguments.csv")
    keys={c.rows[n]["k"].split("/")[0] for n in c.raw if parts(after[n])}
    require(keys=={r["key"] for r in data} and len(keys)==185,"格式键覆盖")
    for r in data:
        if r["evidence"]=="unresolved":
            unresolved.append({k:r[k] for k in ("case_id","key","state","note","source")})
            continue
        shipped,old,t4,new=[expand(s,r) for s in snapshots]
        require(shipped["text"]==r["chi"].replace("\\n","\n") and shipped["branch"]==old["branch"]
                and shipped["state"]==old["state"],("原版记录复跑",r["case_id"]))
        require(old["branch"]==t4["branch"]==new["branch"]==json.loads(r["chi_branch"]) and
                old["state"]==t4["state"]==new["state"]==r["chi_status"],("分支或用参状态",r["case_id"]))
        out.append(dict(case=int(r["case_id"]),n=r["n"],k=r["key"],evidence=r["evidence"],state=r["state"],
            branch=old["branch"],types=r["types"],inputs=r["args"],references=old["refs"],status=old["state"],
            e1=shipped["text"],working=old["text"],through_t4=t4["text"],reviewed=new["text"],
            delta_1_to_4=int(old!=t4),delta_5=int(t4!=new),source=r["source"]))
    require(len(out)==468 and len(unresolved)==4 and sum(x["evidence"]=="probe" for x in out)==110,"样本范围")
    require({x["case"] for x in out if x["status"]=="unused"}=={7,12,43},"多余实参")
    require(all("坚守阵地" in x["reviewed"] for x in out if x["case"] in (25,50)),"战斗修正内参")
    require({r["case"] for r in out if r["delta_1_to_4"]}=={25,50},"内层修正范围")
    require({r["case"] for r in out if r["working"]!=r["e1"]}=={35,128,251,329,330,331,391,392},"已发版本与工作稿")
    metrics=dict(key_count=len(keys),replays=len(out),business=358,probe=110,missing_context=len(unresolved),
        unchanged_status=Counter(v["status"] for v in out),t4_changed=[x["case"] for x in out if x["delta_1_to_4"]],
        t5_changed=[x["case"] for x in out if x["delta_5"]],prior_differences=[x["case"] for x in out if x["working"]!=x["e1"]],
        nested_business=sum(bool(x["references"]) and x["evidence"]!="probe" for x in out),
        date_format="LC_TIME=C, same as E1. No running game locale inferred.",live_game=False)
    return {"expanded.csv":sheet(out),"unknown-args.csv":sheet(unresolved),"expanded.json":js(metrics)}


def build():
    c=Corpus()
    return verify(c,c.stage5()[0])


if __name__=="__main__":
    run(build)
