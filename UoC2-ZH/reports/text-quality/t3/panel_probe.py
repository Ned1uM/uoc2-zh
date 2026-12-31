"""Replay only original game UI routines and released D2 resources, substituting T3 vocabulary in memory."""
from collections import defaultdict,Counter
from hashlib import sha256
from pathlib import Path
import argparse
import json
import sys
import csv

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import WORK,STAGE,PINS,sha,read,js,table,sheet,outputs,require,REPORTS
sys.path.insert(0,str(REPORTS/"director-integration"))
import panels as p
from panels_shared import Pixels,details
from p3_panels import BONUS
from p2_shared import engine_get


class Draft(p.Working):
    def __init__(self,old,edits):
        self.original=old
        text=old.values["text"].copy()
        self.changed=set()
        for row in edits:
            k=row["k"]
            require(k not in self.changed and text[k]==row["before"]!=row["text"],("本轮输入",k))
            text[k]=row["text"]
            self.changed.add(k)
        self.values=old.values|{"text":text}
        self.lookup=engine_get()(text,"chi")


class Checks(p.Checks):
    def finish(self):
        # The inherited 12 edited keys are specific to the earlier director-integration delta.
        # T3 must match the new changed-key inventory and still exercise every frozen English case.
        expected={(profile,key,p.panel.SCORE,flag) for profile in p.PROFILES
                  for key in self.table for flag in (False,True)}
        expected.update((profile,p.LITERAL,p.panel.BONUS,flag) for profile in p.PROFILES for flag in (False,True))
        require(set(self.ui09)==expected,"固定英文覆盖不完整")
        allowed={int(self.env.rows[k]["n"]) for k in self.env.changed}
        require(self.words<=allowed,"非 T3 的面板行变化")
        for code,r in self.ui09.items():
            r["represented"]=self.samples[code]
        return dict(coverage=self.count,affected=sorted(self.words),fixed_checks=self.samples.total(),
                    fixed_groups=len(self.ui09))


def masks(env,work,draft,data):
    vocab=[]
    for obj in (work,draft):
        items=[r for r in data.d2.cases(env.game,obj.values["text"]) if r["panel"]=="bonus"]
        names={r["name"] for r in items}
        require(len(items)==9203 and {(r["name"],r["strike"]) for r in items}
                =={(n,s) for n in names for s in (False,True)},"额外目标条件")
        vocab.append(names)
    old,new=vocab
    require(len(old)==855,"工作稿额外目标数量")
    formal=read(REPORTS/"director-integration/panels.json")["sharing"]["bonus_masks"]
    pixel=Pixels(env.raster)
    f=env.face(BONUS,150,"enhanced")[0]
    require(f=="assets/fonts/UoC2D2Bonus4-Bold.ttf","D2 字体")
    twin="independent/"+f
    env.raster.files[twin]=env.raster.files[f]
    result={}
    for scale in p.SCALES:
        font,px=env.face(BONUS,scale,"enhanced")
        require(font==f and px==14*scale//100,"D2 字号")
        counts=Counter()
        before,after=sha256(),sha256()
        samples=[]
        for strike in (False,True):
            a,b=[env.raster.handle(path,px,strike) for path in (f,twin)]
            require(a!=b,"须使用独立字库句柄")
            same={}
            for face,names,digest,other,tag in ((a,old,before,new,"before"),(b,new,after,old,"after")):
                for name in sorted(names):
                    counts[tag]+=1
                    left=pixel.left(face,name)
                    for prefix in ((""," ") if left<0 else ("",)):
                        if prefix:
                            counts[tag+"_padded"]+=1
                        value=pixel.mask(face,prefix+name)
                        digest.update(sha256(value[2]).digest())
                        if name in other:
                            if tag=="before":
                                same[name,prefix]=value
                            else:
                                require(value==same.pop((name,prefix)),("未改目标像素差异",name,px,strike))
                                counts["identical_padded" if prefix else "identical"]+=1
                        else:
                            require(value[:2]==env.extents(f,px,prefix+name,strike),("字形与进位",name))
                            samples.append(dict(group=tag,name=name,strike=strike,padded=bool(prefix),mask=details(value)))
            require(not same,"未改动的补空格状态缺失")
        require(counts["before"]==1710 and counts["before_padded"]==16
                and before.hexdigest()==formal[str(scale)]["new_ordered_sha256"],"D2 当前稿历史摘要不匹配")
        require(counts["identical"]==len(old&new)*2 and counts["after"]==len(new)*2,"目标样本数")
        result[str(scale)]=dict(px=px,counts=counts,before_sha=before.hexdigest(),after_sha=after.hexdigest(),
                                exclusive=samples)
    return dict(scales=result,prior=len(old),draft=len(new),common=len(new&old),
                dropped=sorted(old-new),added=sorted(new-old))


def one(env,draft,scale,data,events,targets,literals,panels,headers):
    out=Checks(draft,scale,targets)
    _,pairs,rates,totals=panels
    runs={(profile,version):p.panel.Runs(obj,data,scale,profile) for profile in p.PROFILES
          for version,obj in (("stable",env),("working",draft))}
    try:
        p.panel._objectives(out,events,runs,{k:dict(samples=0,score_min={},objective_min={}) for k in literals})
        p.panel._labels(out,events,runs)
        p.panel._results(out,runs)
        p.panel._totals(out,runs,rates,totals)
        require(out.pairs==pairs and set(literals)=={p.LITERAL},"面板键与控件覆盖")
        for (key,event),example in events.items():
            if key!=p.LITERAL:
                continue
            require(not event.primary,"固定额外目标入口变化")
            states={group:run.objective(key,event) for group,run in runs.items()}
            for i,cid in enumerate((p.panel.BONUS,p.panel.SCORE)):
                out.add(key,cid,event.status,{key_:v[i] for key_,v in states.items()},p.panel._origin(example,event))
        layouts={}
        for profile in p.PROFILES:
            layouts[profile]=runs[profile,"stable"].summary()
            require(layouts[profile]==runs[profile,"working"].summary(),"面板调度或布局漂移")
        for a,b in headers[scale]:
            for profile in p.PROFILES:
                out.compare("header",profile,a["key"],a["control"],a["state"],a["metrics"][profile],
                            b["metrics"][profile],a,a["evidence"])
        return out,out.finish()|{"layout":layouts}
    finally:
        for run in runs.values():
            run.close()


def run(edits):
    require(sha(WORK)==PINS[WORK],"工作词典变化")
    changed=[]
    targets_report=read(REPORTS/"director-integration/panels.json")
    result=dict(working=sha(WORK),in_game=False,enhanced="v1.1.0",scales={},ui09_prototype=False)
    with p.open_env() as env:
        base=p.Working(env,WORK.read_bytes())
        draft=Draft(base,edits)
        targets=p.targets(env)
        data,stats=p.panel.inputs(env),{}
        events=p.panel._rows(env,data,stats)
        panels=p.panel._inputs(env)
        result["bonus_masks"]=masks(env,base,draft,data)
        headers=defaultdict(list)
        for a,b in zip(p.header_cases(base),p.header_cases(draft),strict=True):
            require(a.keys()==b.keys() and all(a[key]==b[key] for key in a if key!="metrics"),"页眉条件不同")
            headers[a["scale"]].append((a,b))
        for scale in p.SCALES:
            out,summary=one(base,draft,scale,data,events,targets,stats["literals"],panels,headers)
            prev=targets_report["scales"][str(scale)]
            for profile in p.PROFILES:
                for kind,values in summary["coverage"][profile].items():
                    prior=prev["coverage"][profile][kind]
                    require(values["checks"]==prior["checks"] and values["before_over"]==prior["after_over"],
                            ("前次工作稿面板口径变化",scale,profile,kind))
            require(summary["fixed_checks"]==prev["fixed_checks"],"固定英文回归规模")
            result["scales"][str(scale)]=summary
            changed.extend(out.changes)
            print(scale,summary["coverage"]["enhanced"]["panel"],flush=True)
    require(sum(s["coverage"]["enhanced"]["panel"]["checks"] for s in result["scales"].values())
            ==235206,"面板规模")
    return {"d2.json":js(result),"d2-changed.csv":sheet(changed)}


def experiment():
    edits=table(D/"proposals.csv")
    long,=[x for x in table(D/"adjudication.csv") if x["n"]=="5610"]
    trial=[{**r,"text":long["first"]} if r["n"]=="5610" else r for r in edits]
    first=run(trial)
    final=run(edits)
    import csv,io
    def read_rows(output):
        raw=output["d2-changed.csv"].decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(raw,newline="")))
    def pairs(rows):
        return [r for r in rows if r["n"]=="5610" and r["control"]=="sheet:score#objective_font"]
    rows=[]
    for x,y in zip(pairs(read_rows(first)),pairs(read_rows(final)),strict=True):
        keys=("scale","profile","scene","source","state","faction","level","rank","turn","old_gap")
        require(all(x[k]==y[k] for k in keys),"斯海尔德回放位置不匹配")
        rows.append({**{k:x[k] for k in keys},"initial":x["after"],"initial_gap":x["gap"],
                     "final":y["after"],"final_gap":y["gap"]})
    require(sum(int(r["old_gap"])>=0>int(r["initial_gap"]) for r in rows)==6,"长稿新增越界数")
    require(not any(int(r["old_gap"])>=0>int(r["final_gap"]) for r in rows),"短稿新增越界")
    return {**final,"alternatives.csv":sheet(rows)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    outputs(D/"layout",experiment(),args.record)
