"""从第一阶段锁定输入生成第二阶段数据。默认只核验。"""
import argparse
import base64
from collections import Counter, defaultdict
import csv
import gzip
from io import StringIO
import json
from pathlib import Path
import re
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from p2_shared import HERE, E1, GAME, LIBS, STAGE1, SCALES, open_env, sha, pinned, require
from e1_inputs import fingerprint, RESEARCH_PINS, PINS

PACK="data.json.gz"
VIEW="动态宽度与参数.html"


def encode(value,pretty=False):
    return (json.dumps(value,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2 if pretty else None,
                       separators=None if pretty else (",",":"))+"\n").encode("utf8")


def compact(x):
    return encode(x).decode("utf8").rstrip()


def csv_file(fields,rows):
    text=StringIO(newline="")
    writer=csv.writer(text,lineterminator="\r\n")
    writer.writerow(fields)
    for r in rows:
        writer.writerow([x.replace("\r",r"\r").replace("\n",r"\n") if isinstance(x,str) else x for x in r])
    return text.getvalue().encode("utf-8-sig")


def verify_inputs():
    for name,h in json.loads(pinned(E1/"sha256.json",STAGE1)).items():
        pinned(E1/name,h)
    expected=json.loads((E1/"evidence.json").read_bytes())["game"]
    require(fingerprint(GAME)==expected,"Build 资源变化，请先复核第一阶段")
    return dict(e1="65f6521ff41198f24f0cef5303e4f59b0b0cc393",e1_manifest=STAGE1,game=expected,
                packages={k:PINS[k] for k in ("base","enhanced","yaml")},research=RESEARCH_PINS,dll=LIBS)


def provenance(item):
    if "key" in item:
        return [item["key"]]
    if "keys" in item:
        return item["keys"]
    if item.get("sample_key"):
        return [item["sample_key"]]
    return []


def evidence_table(env,groups):
    valid={(b["key"],b["control"]) for b in env.bindings if b["confidence"]=="确认"}
    entries=[]
    for name,records in groups.items():
        for r in records:
            cid=r["control"]
            require(cid in env.controls and r["scale"] in SCALES and r["state"] and r["source"]
                    and r["evidence"] in ("model","replay"),"未登记的回放 "+cid)
            require(all((k,cid) in valid for k in provenance(r)), "缺第一阶段对应 "+str((provenance(r),cid)))
            if r["width"] is not None:
                require(type(r["width"]) is int and r["width"]>=0 and
                        r["width"]+r["reserved"]==r["row_width"],"净宽不能闭合 "+cid)
                require(r.get("width_max",r["width"])>=r["width"],"宽度范围颠倒")
            if name=="panels":
                require(type(r["enhanced"]) is bool,"必须明确基础或增强")
            elif any(env.controls[cid].get("enhanced",{}).values()):
                raise ValueError("共享处理意外涉及增强差异 "+cid)
            entries.append({"group":name,**r})
    return entries


def summarize(env,cases,spans,layouts):
    branch_count=Counter(r["key"] for r in env.rows.values())
    controls=defaultdict(set)
    for b in env.bindings:
        if b["confidence"]=="确认":
            controls[b["control"]].add(b["key"])
    require(len(controls)==1080,"第一阶段确认位置数量变化")
    counts=Counter()
    observed=defaultdict(list)
    for r in layouts:
        counts[r["group"]]+=1
        if r["scale"]==150:
            observed[r["control"]].append(r)
    spans_at=Counter(row["control"] for row in spans if row["scale"]==150)
    regs=[]
    static=set()
    repeated=set()
    sample=set()
    for cid,keys in sorted(controls.items()):
        c=env.controls[cid]
        items=observed[cid]
        known=c.get("available_width")
        if known is not None:
            static.update((k,cid) for k in keys)
        fixed=[r for r in items if r["evidence"]=="replay" and r["width"] is not None]
        for r in fixed:
            pairs={(k,cid) for k in provenance(r)}
            if r["group"]=="hq":
                # The original engine allocates these two columns before the replacement text is supplied.
                pairs={(k,cid) for k in keys}
            repeated.update(pairs)
            sample.add(cid)
        lohi=[]
        for flag in (False,True):
            same=[r for r in fixed if r.get("enhanced",flag)==flag]
            lohi.extend([min((r["width"] for r in same),default=None),
                         max((r.get("width_max",r["width"]) for r in same),default=None)])
        if fixed:
            status="有净宽回放"
        elif any(r.get("behavior")=="intrinsic" for r in items):
            status="随内容扩展"
        elif any("occupied_by_turn" in r for r in items):
            status="仅同排占位"
        elif items:
            status="仅条件模型"
        elif known is not None:
            status="仅沿用第一阶段净宽"
        elif spans_at[cid]:
            status="仅参数串测宽"
        else:
            status="本阶段未回放"
        regs.append((cid,len(keys),sum(branch_count[k] for k in keys),status,c["width_basis"],known,
                     len(items),len(fixed),spans_at[cid],*lohi))
    def totals(pairs):
        keyset={k for k,cid in pairs}
        return dict(controls=len({cid for _,cid in pairs}),pairs=len(pairs),
                    keys=len(keyset),branches=sum(branch_count[k] for k in keyset))
    active=[c for c in cases if c["translations"] and c["evidence"]!="probe"]
    ok=[c for c in active if c["translations"]["text"]["status"] in ("ok","unused")]
    return dict(confirmed_controls=len(controls),controls_by_status=Counter(r[3] for r in regs),
                first_stage=totals(static),sampled=totals(repeated),either=totals(static|repeated),
                added_controls=len(sample-{c for _,c in static}),observed_controls=len({r["control"] for r in layouts}),
                layout_rows=len(layouts),groups=counts,measurements=len(spans),
                measurement_controls=len(spans_at),measurement_samples=len({r["id"] for r in spans}),
                by_scale=Counter(str(r["scale"]) for r in layouts),
                formatted_samples=len(ok), attempted_samples=len(active)),regs


def collect(env):
    import p2_panels,p2_windows,p2_special,p2_domains,p2_unit,p2_compose,p2_args
    stats={}
    raw,stats["domains"]=p2_domains.collect(env)
    cases,arguments=p2_args.collect(env,raw)
    spans=p2_args.spans(env,cases)
    groups={}
    for name,fn in (("panels",p2_panels.collect),("windows",p2_windows.collect),("hq",p2_special.headquarters),
                    ("unit",p2_unit.collect),("combined",p2_compose.collect)):
        groups[name],stats[name]=fn(env)
    groups["notifications"],stats["notifications"]=p2_special.notifications(env,cases)
    layouts=evidence_table(env,groups)
    coverage,regs=summarize(env,cases,spans,layouts)
    summary=dict(build=25892462,language="chi",base="v1.5.3",enhanced="v1.1.0",stage="E1-2",
                 reference_ui_scale=150,auxiliary_scales=[100,200],ignore_system_ui_scaling=True,
                 coverage=coverage,parameters=arguments,live_game_tested=False,
                 full_text_measured=False,shipped_changes=False,modified_game=False)
    # Restrict the viewer to the keys and controls actually discussed here.
    touched={r["key"] for r in cases}
    mapping=defaultdict(set)
    selected={r["control"] for r in layouts}
    for r in layouts:
        touched.update(provenance(r))
    for b in env.bindings:
        if b["confidence"]=="确认":
            mapping[b["key"]].add(b["control"])
            if b["control"] in selected:
                touched.add(b["key"])
    keys={}
    for row in env.rows.values():
        k=row["key"]
        if k not in touched:
            continue
        info=keys.setdefault(k,dict(text=row["text"],n=[],controls=sorted(mapping[k]),module=row["module"]))
        if row["n"]:
            info["n"].append(int(row["n"]))
        if row["branch"]=="default":
            info["text"]=row["text"]
    selected.update(c for k in keys for c in mapping[k])
    summary["viewer_keys"]=len(keys)
    return dict(summary=summary,keys=keys,controls={k:env.controls[k] for k in sorted(selected)},
                cases=cases,spans=spans,layouts=layouts), stats, regs


def arguments(env,cases):
    for c in cases:
        translations=c["translations"]
        detail=[x for lng in ("text","official","en") for x in (
            compact(translations[lng]["branch"]) if lng in translations else "",
            translations.get(lng,{}).get("status",""),translations.get(lng,{}).get("result",""))]
        keys={k:c[k] for k in ("inner_keys","inner_args","joined_keys") if k in c}
        yield [c["id"],c["key"],env.rows.get(c["path"],{}).get("n",""),c["evidence"],c["state"],
               compact(c["args"]),compact(c["types"]),compact(keys),*detail,c.get("note",""),c["source"]]


def group_rows(rows):
    """One entry per Chinese display context, not per source-file occurrence."""
    for r in rows:
        if r["scale"]!=150:
            continue
        key=" ".join(provenance(r))
        variant="v1.1.0" if r.get("enhanced") else ("基础" if "enhanced" in r else "两包相同")
        yield (r["group"],key,r["control"],variant,r["state"],r["evidence"],r.get("row_width"),
               r.get("reserved"),r["width"],r.get("width_max",r["width"]),r.get("allocated",r.get("allocated_width")),
               r.get("scene",""),r.get("turn"),r.get("side",""),r.get("value",""),r.get("occurrences"))


def pack(payload):
    return gzip.compress(encode(payload),compresslevel=6,mtime=0)


def render(env,payload,stats,regs,inputs):
    files={PACK:pack(payload),"summary.json":encode(payload["summary"],True),
           "evidence.json":encode(dict(inputs=inputs,details=stats),True)}
    files["arguments.csv"]=csv_file(
        ["case_id","key","n","evidence","state","args","types","inner",
         "chi_branch","chi_status","chi","official_branch","official_status","official","en_branch","en_status","en",
         "note","source"],arguments(env,payload["cases"]))
    files["controls.csv"]=csv_file(["control","keys","branches","coverage","phase1","phase1_width",
        "records150","width_records150","argument_runs150","base_min","base_max","v110_min","v110_max"],regs)
    files["widths-150.csv"]=csv_file(["group","keys","control","version","state","evidence","row_width","reserved",
        "net_min","net_max","allocated","scene","turn","side","value","occurrences"],group_rows(payload["layouts"]))
    files["runs.csv"]=csv_file(["case_id","control","scale","px","base_runs","v110_runs"],
        ((r["id"],r["control"],r["scale"],r["px"],compact(r["base"]),compact(r["enhanced"])) for r in payload["spans"]))
    view=(HERE/"viewer.template.html").read_text("utf8")
    require(view.count("/*P2_DATA*/")==1,"界面模板占位符不唯一")
    files[VIEW]=view.replace("/*P2_DATA*/",compact(base64.b64encode(files[PACK]).decode("ascii"))).encode()
    for f,raw in files.items():
        if f==PACK:
            raw=gzip.decompress(raw)
        require(not re.search(rb"(?i)(?:(?<![A-Z])[A-Z]:[\\/]([\\/]|Users|Steam|UOC2ZH)|file:///|0x[0-9a-f]{12,16}>)",raw),
                "可疑的本机路径或临时内存定位 "+f)
    files["sha256.json"]=encode({k:sha(v) for k,v in files.items()},True)
    return files


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--write",action="store_true")
    mode.add_argument("--verify",action="store_true")
    opt=parser.parse_args()
    inputs=verify_inputs()
    with open_env() as env:
        payload,stats,regs=collect(env)
        files=render(env,payload,stats,regs,inputs)
    if opt.write:
        for name,raw in files.items():
            (HERE/name).write_bytes(raw)
    for name,raw in files.items():
        require((HERE/name).read_bytes()==raw,"无法逐字节复现 "+name)
    print("E1-2",len(files),"份文件一致。",compact(payload["summary"]["coverage"]))


if __name__=="__main__":
    main()
