"""E1-3 离线扫描。默认逐字节验证，只在 --write 时写入本目录。"""
from collections import Counter
from pathlib import Path
import argparse
import base64
import csv
import gzip
import io
import json
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from p3_shared import HERE,P2,E1,SCALES,PROFILES,open_env,require,sha,pinned,STAGE2,LATIN
from p2_build import verify_inputs,csv_file
from p3_risk import alert,coverage,prepare,priority,risk_stats
from p3_other import paths

VIEW="排版风险扫描.html"
SIZE=256


def encode(value,pretty=False):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2 if pretty else None,
                      separators=None if pretty else (",",":")).encode("utf8")


def inputs():
    base=verify_inputs()
    for name,digest in json.loads(pinned(P2/"sha256.json",STAGE2)).items():
        pinned(P2/name,digest)
    return dict(phase1=base,phase2="07d00b90b14bdde30cccb863f394abf3a8dd3f76",phase2_hash=STAGE2,
                english_fonts=LATIN)


def profile_numbers(items,level):
    return {profile:Counter((r["metrics"].get(profile) or {}).get("issue","未测") for r in items
                             if r["evidence"]==level) for profile in PROFILES}


def previous_controls(ledger):
    with (P2/"controls.csv").open(encoding="utf-8-sig",newline="") as stream:
        prior={row["control"] for row in csv.DictReader(stream)
               if row["coverage"] in ("有净宽回放","仅沿用第一阶段净宽")}
    require(len(prior)==95,"前两阶段已知控件数不符")
    modes=("净宽回放","条件模型","仅上界","仅进位","仅探针","未测")
    best={}
    for _,_,cid,binding,basis,*_ in ledger:
        if binding=="确认":
            best[cid]=min(best.get(cid,len(modes)),modes.index(basis))
    return dict(all_confirmed=Counter(modes[k] for k in best.values()),
                previous_95=Counter(modes[best[c]] for c in prior),
                previous_without_replay={c:modes[best[c]] for c in sorted(prior) if best[c]!=0})


def metadata(env,rows,records,ledger):
    out=dict(build=25892462,language="chi",base="v1.5.3",enhanced="v1.1.0",stage="E1-3",
             ignore_system_ui_scaling=True,reference_ui_scale=150,live_game_tested=False,modified_game=False,
             rendering="离线字体和布局，未做全量像素对照",
             branches=len(rows),keys=len({r["key"] for r in rows}),
             branch_states=Counter(r["state"] for r in rows),
             confirmed_pairs=sum(x[3]=="确认" for x in ledger),candidate_pairs=sum(x[3]=="候选" for x in ledger),
             confirmed_controls=len({x[2] for x in ledger if x[3]=="确认"}),
             position_basis=Counter(x[4] for x in ledger if x[3]=="确认"),controls150=previous_controls(ledger),
             records=len(records),groups=Counter(r["group"] for r in records),
             scales={})
    for scale in SCALES:
        items=[r for r in records if r["scale"]==scale]
        counts={"branches":Counter(r["scope"][str(scale)] for r in rows),
                "records":len(items),"evidence":Counter(r["evidence"] for r in items)}
        for kind in ("replay","model","bound"):
            selected=[r for r in items if r["evidence"]==kind]
            counts[kind]=risk_stats(selected)
        hq=[r for r in items if r["control"]=="hq_sheet#hq_name"]
        counts["hq_titles"]={}
        for profile in PROFILES:
            counts["hq_titles"][profile]=dict(
                distinct=len({r["metrics"][profile]["text"] for r in hq if r["metrics"][profile]}),
                over=len({r["metrics"][profile]["text"] for r in hq if alert(r,profile)}),
                branches=sum(alert(r,profile) for r in hq))
        counts["any_basis"]=risk_stats(items)
        counts["by_module"]={name:risk_stats([r for r in items if r["group"]==name]) for name in out["groups"]}
        counts["outcomes"]={level:profile_numbers(items,level) for level in ("replay","model","bound","advance","probe")}
        out["scales"][str(scale)]=counts
    return out


def analyze(env):
    import p3_panels,p3_units,p3_multiline,p3_direct,p3_other
    raw,stats,done=[],{},set()
    for mod in (p3_panels,p3_units,p3_multiline,p3_direct,p3_other):
        name=mod.__name__.removeprefix("p3_")
        group,stats[name]=(mod.collect(env,done) if name=="other" else mod.collect(env))
        encode(stats[name])
        for r in group:
            r["group"]=name
            done.update((p,r["control"],r["scale"]) for p in paths(env,r))
        raw.extend(group)
        print(name,len(group),flush=True)
    prepare(env,raw)
    rows,ledger=coverage(env,raw)
    summary=metadata(env,rows,raw,ledger)
    return rows,raw,ledger,summary,stats


def pack(raw):
    return base64.b64encode(gzip.compress(raw,compresslevel=6,mtime=0)).decode("ascii")


def branch_table(rows,records):
    for r in rows:
        counts=[len(r[k]) for k in ("controls","candidates")]
        preferred=[records[i] for i in r["ids"] if records[i]["scale"]==150]
        ids=[str(item["id"]) for item in preferred if alert(item)]
        yield [r["path"],r["n"],r["module"],r["text"],r["state"],r["reason"],*counts,r["scope"]["150"],
               *(" / ".join(r["flags"][str(z)]) for z in SCALES),len(preferred)," ".join(ids)]


def alerts(env,records):
    for r in sorted((r for r in records if r["scale"]==150 and alert(r)),key=priority):
        columns=[]
        for profile in PROFILES:
            m=r["metrics"].get(profile) or {}
            columns.extend([m.get(k) for k in ("used","limit","gap","issue","text")])
        yield [r["id"]," ".join(r["paths"])," ".join(env.rows[p]["n"] for p in r["paths"]),
               r["control"],r["state"],r["evidence"],r["origin"],r["change"],*columns,r["source"]]


def render(env,rows,records,ledger,summary,stats,pins):
    files={}
    for name,module in (("summary",summary),("evidence",dict(inputs=pins,latin=env.latin_pins,groups=stats))):
        files[name+".json"]=encode(module,True)+b"\n"
    files["branches.csv"]=csv_file(["path","n","module","text","state","reason","controls","candidates",
        "basis150","flags150","flags100","flags200","rows150","risk_ids150"],branch_table(rows,records))
    files["positions.csv"]=csv_file(["path","n","control","binding","basis150","rows150","base_risks","enhanced_risks"],ledger)
    fields=[f"{p}_{field}" for p in PROFILES for field in ("used","limit","gap","issue","text")]
    files["risks-150.csv"]=csv_file(["id","paths","n","control","state","evidence","origin","change",*fields,"source"],
                                      alerts(env,records))
    cfg={k:env.controls[k] for k in sorted({x[2] for x in ledger})}
    main=encode(dict(rows=rows,summary=summary,controls=cfg))
    bundle={"index":pack(main),"size":SIZE,"blocks":[]}
    store=io.BytesIO()
    leak=re.compile(rb"(?i)(?:(?<![A-Z])[A-Z]:[\\/]([\\/]|Users|Steam|UOC2ZH)|file:///|0x[0-9a-f]{12,16}>)")
    with gzip.GzipFile(filename="",mode="wb",fileobj=store,compresslevel=5,mtime=0) as stream:
        for i in range(0,len(records),SIZE):
            lines=[encode(r) for r in records[i:i+SIZE]]
            raw=b"\n".join(lines)+b"\n"
            require(not leak.search(raw),"记录包含机器路径或内存地址")
            stream.write(raw)
            bundle["blocks"].append(pack(b"["+b",".join(lines)+b"]"))
    files["records.jsonl.gz"]=store.getvalue()
    template=(HERE/"viewer.template.html").read_text("utf8")
    require(template.count("/*P3_DATA*/")==1,"索引模板占位符错误")
    files[VIEW]=template.replace("/*P3_DATA*/",encode(bundle).decode("ascii")).encode()
    for name,body in files.items():
        if not name.endswith(".gz"):
            require(not leak.search(body),"文件包含机器路径或内存地址 "+name)
    files["sha256.json"]=encode({name:sha(body) for name,body in files.items()},True)+b"\n"
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    option=parser.add_mutually_exclusive_group()
    option.add_argument("--write",action="store_true")
    option.add_argument("--verify",action="store_true")
    args=parser.parse_args()
    pins=inputs()
    with open_env() as env:
        rows,records,ledger,summary,stats=analyze(env)
        files=render(env,rows,records,ledger,summary,stats,pins)
    if args.write:
        for f,body in files.items():
            (HERE/f).write_bytes(body)
    failed=[f for f,body in files.items() if not (HERE/f).exists() or (HERE/f).read_bytes()!=body]
    require(not failed,"未能逐字节复现 "+str(failed))
    print("E1-3",len(files),"份产物一致",len(records),"条记录",summary["scales"]["150"]["branches"])


if __name__=="__main__":
    main()
