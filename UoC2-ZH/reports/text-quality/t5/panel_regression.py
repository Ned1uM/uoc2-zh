"""Replay the whole scoring panel using released assets. Allow only the audited #5658 literal change."""
from collections import Counter,defaultdict
from cross_inputs import D,Corpus,WORK,REPORTS,require,sheet,js,run,read
from t3 import panel_probe as prior

p=prior.p
KEY="id_objective_name_brief_Destroy_Unit"


class Audit(prior.Checks):
    def compare(self,group,profile,key,cid,state,a,b,origin,evidence,objective_key=""):
        if cid!=p.panel.SCORE or key!=KEY:
            return super().compare(group,profile,key,cid,state,a,b,origin,evidence,objective_key)
        require(self.table[key]==a["text"]=="Destroy 摧毁单位" and b["text"]=="Destroy 消灭单位" and
                key in self.env.changed and "tutorial_6" in origin["source"],"教程6计分模板与前缀")
        for field in ("side","side_px","value","value_px","limit","rail"):
            require(a.get(field)==b.get(field),("同排非标题变化",field))
        stats=self.count[profile][group]
        stats.update(checks=1,different=1,before_over=int(p.risk(a)),after_over=int(p.risk(b)),
                     new_over=int(p.risk(b) and not p.risk(a)),
                     worse=int(p.risk(b) and p.risk(a) and p.gap(b)<p.gap(a)))
        self.words.add(5658)
        strike=origin.get("strike",False)
        code=(profile,key,cid,strike)
        self.samples[code]+=1
        if code not in self.ui09 or self.ui09[code]["gap"]>p.gap(b):
            self.ui09[code]=dict(profile=profile,key=key,control=cid,scale=self.scale,before=a["text"],
                after=b["text"],gap=p.gap(b),strike=int(strike),source=origin["source"],state=state,
                old_gap=p.gap(a),width=b["used"],old_width=a["used"],limit=b["limit"])


def one(base,draft,scale,data,events,targets,literals,panels,headers):
    out=Audit(draft,scale,targets)
    _,pairs,rates,totals=panels
    runs={(profile,version):p.panel.Runs(obj,data,scale,profile) for profile in p.PROFILES
          for version,obj in (("stable",base),("working",draft))}
    try:
        p.panel._objectives(out,events,runs,{k:dict(samples=0,score_min={},objective_min={}) for k in literals})
        p.panel._labels(out,events,runs)
        p.panel._results(out,runs)
        p.panel._totals(out,runs,rates,totals)
        require(out.pairs==pairs and set(literals)=={p.LITERAL},"面板键与控件覆盖")
        for (key,event),example in events.items():
            if key!=p.LITERAL:
                continue
            require(not event.primary,"库尔兰目标属性变化")
            states={group:obj.objective(key,event) for group,obj in runs.items()}
            for i,cid in enumerate((p.panel.BONUS,p.panel.SCORE)):
                out.add(key,cid,event.status,{k:v[i] for k,v in states.items()},p.panel._origin(example,event))
        for profile in p.PROFILES:
            require(runs[profile,"stable"].summary()==runs[profile,"working"].summary(),"面板条件漂移")
        for a,b in headers[scale]:
            for profile in p.PROFILES:
                out.compare("header",profile,a["key"],a["control"],a["state"],a["metrics"][profile],
                            b["metrics"][profile],a,a["evidence"])
        return out,out.finish()
    finally:
        for obj in runs.values():
            obj.close()


def build():
    c=Corpus()
    after,edits=c.stage5()
    raised=[]
    changed=[]
    fixed=[]
    scales={}
    snapshot=read(REPORTS/"director-integration/panels.json")
    with p.open_env() as env:
        base=p.Working(env,WORK.read_bytes())
        # Whole scalar keys only. No plural branch may silently pass through this adapter.
        delta=c.delta(after)
        require(all("/" not in x["k"] for x in delta),"复数词形需单独回放")
        draft=prior.Draft(base,delta)
        targets=p.targets(env)
        data=p.panel.inputs(env)
        stats={}
        events=p.panel._rows(env,data,stats)
        panels=p.panel._inputs(env)
        masks=prior.masks(env,base,draft,data)
        headers=defaultdict(list)
        for a,b in zip(p.header_cases(base),p.header_cases(draft),strict=True):
            require(a.keys()==b.keys() and all(a[key]==b[key] for key in a if key!="metrics"),"页眉条件")
            headers[a["scale"]].append((a,b))
        for scale in p.SCALES:
            out,sc=one(base,draft,scale,data,events,targets,stats["literals"],panels,headers)
            prev=snapshot["scales"][str(scale)]
            for profile in p.PROFILES:
                for kind,v in sc["coverage"][profile].items():
                    ref=prev["coverage"][profile][kind]
                    require(v["checks"]==ref["checks"] and v["before_over"]==ref["after_over"],"与正式工作稿对照范围")
                    if v["new_over"] or v["worse"]:
                        raised.append([scale,profile,kind,v["new_over"],v["worse"]])
            require(sc["fixed_checks"]==prev["fixed_checks"] and sc["fixed_groups"]==104,"固定英文覆盖")
            for code,sample in out.ui09.items():
                if code[1]==KEY:
                    fixed.append(sample)
            for r in out.changes:
                if r["key"] in {x["k"] for x in edits.values()} or r["objective_key"] in {x["k"] for x in edits.values()}:
                    changed.append(r)
            scales[str(scale)]=sc
            print(scale,sc["coverage"]["enhanced"]["panel"],flush=True)
    require(len(fixed)==12,"固定计分整串普通与划线")
    report=dict(scales=scales,bonus=masks,additional_risks=raised,prototype_loaded=False,live_game=False,
                changed_literals=[KEY],release="v1.1.0",overlay_count=len(delta),t5=len(edits))
    return {"d2.json":js(report),"d2-rows.csv":sheet(changed),"fixed-changed.csv":sheet(fixed)}


if __name__=="__main__":
    run(build)
