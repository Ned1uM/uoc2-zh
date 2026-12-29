"""按实际类型回放查词。将测试分支选择的探针与可参与后续评估的业务样本分离。"""
from collections import Counter, defaultdict
from datetime import date, datetime
import json
import locale
from string import Formatter

from p2_shared import LANG, SCALES, require


def value(v):
    # Keep date and coordinate inputs distinct from their printed representations.
    if isinstance(v,(datetime,date)):
        return v.isoformat()
    if isinstance(v,tuple):
        return [value(x) for x in v]
    if v is None or type(v) in (int,float,str,bool):
        return v
    raise TypeError("没有定义的实参类型 "+type(v).__name__)


def serialize(items):
    return json.dumps(items,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False)


def native(env,lang,key,args):
    """Call exactly once with the unmodified outer arity. No fallback or string-to-int casting."""
    selected=env.branch(lang,key,args)
    if selected is None:
        return dict(branch=None,result=None,status="missing")
    v=env.values[lang][key]
    template=v[selected] if isinstance(v,dict) else v
    count=sum(name is not None for _,name,_,_ in Formatter().parse(template))
    try:
        text=env.getters[lang](key,*args)
    except (ValueError,TypeError,IndexError,KeyError) as exc:
        return dict(branch=selected,result=None,status=type(exc).__name__,fields=count)
    if text.startswith("ERR:"):
        status="ERR"
    elif len(args)>count:
        status="unused"
    else:
        status="ok"
    return dict(branch=selected,result=text,status=status,fields=count)


def replay(env,case):
    sample=case.copy()
    args=case["args"]
    if args is None:
        sample.update(types=[],translations={},path=None)
        return sample
    key=case["key"]
    inner=case.get("inner_keys",{})
    out={}
    for lang in LANG:
        translated=list(args)
        unavailable=[]
        for i,k in inner.items():
            idx=int(i)
            params=case.get("inner_args",{}).get(str(i),[])
            v=env.lookup(k,*params)
            require(v==args[idx] and not v.startswith("ERR:"),f"嵌套键和实参不同 {key} → {k}")
            if k not in env.values[lang]:
                unavailable.append(k)
            else:
                translated[idx]=env.getters[lang](k,*params)
        for i,keys in case.get("joined_keys",{}).items():
            require(args[int(i)]==", ".join(env.lookup(k) for k in keys),"拼接名单与实参不同 "+key)
            unavailable.extend(k for k in keys if k not in env.values[lang])
            if not unavailable:
                translated[int(i)]=", ".join(env.getters[lang](k) for k in keys)
        if unavailable:
            out[lang]=dict(branch=None,result=None,status="missing_inner",missing=unavailable)
        else:
            out[lang]=native(env,lang,key,translated)
    branch=out["text"]["branch"]
    path=key+("/"+str(branch) if branch!="" else "")
    require(path in env.rows and env.rows[path]["params"],"实际选择的分支未登记 "+path)
    sample.update(args=[value(x) for x in args],types=[type(x).__name__ for x in args],
                  translations=out,path=path)
    return sample


def typed_probes(env,cases):
    """Change only arg 0. Exercise both the raw integer and literal string select paths."""
    first={}
    for c in cases:
        if c["key"].startswith("idp_") and c["args"] and type(c["args"][0]) is int:
            first.setdefault(c["key"],c)
    probes=[]
    for row in env.rows.values():
        if not row["branch"].isdigit() or not row["params"]:
            continue
        key=row["key"]
        require(key in first,"缺少可对照的复数原参 "+key)
        for x in (int(row["branch"]),row["branch"]):
            sample=first[key]
            args=[x,*sample["args"][1:]]
            item=replay(env,dict(key=key,args=args,inner_keys=sample.get("inner_keys",{}),
                                 state="仅验证分支选择",source="lib/tools/localization.pyc:223-226",evidence="probe"))
            require(item["translations"]["text"]["branch"]==("default" if isinstance(x,int) else x),
                    "数字字符串分支判定变化 "+key)
            probes.append(item)
    return probes


def collect(env,raw):
    require(locale.setlocale(locale.LC_TIME)=="C","重放日期需要独立 Python 进程的 C 时间区域")
    wanted={r["key"] for r in env.rows.values() if r["params"]}
    require(len(wanted)==185 and {r["key"] for r in raw}==wanted,"格式键台账没有闭合")
    items=[]
    for case in sorted(raw,key=lambda r:(r["key"],r["state"],r["source"],repr(r["args"]))):
        require(case["source"] and case["state"] and case["evidence"] in {"resource","model","unresolved"},
                "缺少取值依据 "+case["key"])
        require((case["args"] is None)==(case["evidence"]=="unresolved"),"待查样本不可伪造参数")
        items.append(replay(env,case))
    probes=typed_probes(env,raw)
    all_rows=items+probes
    for i,item in enumerate(all_rows):
        item["id"]=i+1
    paths={r["path"] for r in items if r["path"]}
    ppaths={r["path"] for r in probes}
    by_key=defaultdict(set)
    for r in items:
        by_key[r["key"]].add(r["evidence"])
    summary=dict(keys=len(wanted),branches=sum(bool(r["params"]) for r in env.rows.values()),
                 samples=len(items), evidence=Counter(r["evidence"] for r in items),
                 key_basis=Counter("resource" if "resource" in s else "model" if "model" in s else "unresolved"
                                   for s in by_key.values()),
                 native_results={lng:Counter(x["translations"][lng]["status"] for x in items if x["path"]) for lng in LANG},
                 native_paths=len(paths), nested_samples=sum(bool(r.get("inner_keys") or r.get("joined_keys")) for r in items),
                 probes=len(probes), probe_only_paths=len(ppaths-paths), combined_paths=len(paths|ppaths),
                 missing_paths=sorted(k for k,r in env.rows.items() if r["params"] and k not in (paths|ppaths)),
                 typed_branch_examples=sum(x["translations"]["text"]["branch"]!=x["translations"]["en"]["branch"]
                                           for x in probes))
    return all_rows,summary


def spans(env,cases):
    """Single-run advance before wrapping, exclusively for final chi template results."""
    mapping=defaultdict(set)
    for b in env.bindings:
        if b["confidence"]=="确认":
            mapping[b["key"]].add(b["control"])
    results=[]
    for row in cases:
        if not row["translations"] or row["evidence"]=="probe":
            continue
        t=row["translations"]["text"]
        if t["status"] not in ("ok","unused"):
            continue
        sites=mapping[row["key"]].copy()
        if row["key"]=="id_sheet_turn" and "score_sheet.pyc" in row["source"]:
            sites.intersection_update({"sheet:score#objective_font_turns"})
        if row["key"]=="idp_n_turns":
            if "2991" in row["source"]:
                sites.intersection_update({"briefing#scenario_len"})
            else:
                sites.discard("briefing#scenario_len")
        for cid in sorted(sites):
            control=env.controls[cid]
            if not control.get("px") or not control.get("font_file"):
                continue
            runs=t["result"].replace("\r\n","\n").replace("\r","\n").split("\n")
            for scale in SCALES:
                style=env.style(cid,scale)
                strike=style.get("decoration")=="line-through"
                plain=[env.width(cid,scale,False,text,strike) for text in runs]
                active=[env.width(cid,scale,True,text,strike) for text in runs]
                results.append(dict(id=row["id"],control=cid,scale=scale,px=style["px"],base=plain,enhanced=active))
    return results
