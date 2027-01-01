"""Reconcile specific T5 findings against the frozen T1–4 overlay, never the installed files."""
from collections import Counter
from cross_inputs import D,Corpus,T4_BASE,sha,table,js,sheet,require,valid,run

def editorial(c):
    for n,priority,s,reason,evidence in [
        (443,"P3","1944-45年","同为战役副题。采用另四处跨年副题的写法，保留两个年份。","#6844–6847，dates.csv"),
        (494,"P3",c.draft[494].replace("“蓝色”行动","“蓝色行动”"),"同一行动名称的引号范围与同战区简报统一。","#104、#7827、#7885、#7893、#9001、#9015、#9017"),
        (7530,"P3",c.draft[201].rstrip("\n"),"与战役选择页的教程形势同文，保留本栏没有末尾换行的结构。","#201，collisions.csv")]:
        yield n,dict(priority=priority,decision="建议修改",text=s,reason=reason,evidence=evidence)
    for n in (903,5445,5446):
        yield n,dict(priority="P2",decision="建议修改",text="阿瓦什",
            reason="东非两关的目标和标签共用 [56,59]。战时铁路线的 Awash 采用中文地名“阿瓦什”，伊朗 #819 仍作“阿瓦士”。",
            evidence="t3/map-objectives.csv #903、#5445–5446，T5 报告地名考据")

def build():
    c=Corpus()
    groups={}
    sources=dict(c.input_hashes)
    for grp in ("names","actions"):
        path=D/grp/"decisions.csv"
        sources["t5/"+grp+"/decisions.csv"]=sha(path)
        for r in table(path):
            n=int(r["n"])
            require(n in c.rows and r.get("overlay",c.draft[n])==c.draft[n] and
                    ("english" not in r or r["english"].replace("␠"," ")==c.eng[n]) and
                    r["reason"] and r["evidence"] and grp not in groups.get(n,{}),("组内输入",n))
            groups.setdefault(n,{})[grp]=r
    for n,r in editorial(c):
        groups.setdefault(n,{})["editorial"]=r
    require({n for n,grp in groups.items() if len(grp)>1}=={3831,5658,903},"重合范围")
    decisions=[]
    proposals=[]
    latest=c.latest.copy()
    for n,grp in sorted(groups.items()):
        r=list(grp.values())[-1]
        verdict,priority,s=r["decision"],r["priority"],r["text"]
        require(verdict in {"保留","待补证","建议修改"} and
                bool(s)==bool(priority)==(verdict=="建议修改"),("处置",n))
        require(all(not x["text"] or x["text"]==s for x in grp.values()),("改译冲突",n))
        if s:
            require(n in c.eng and n not in c.protected and priority in ("P1","P2","P3")
                    and s not in (c.raw[n],c.draft[n]) and valid(c.eng[n],s),("改动",n))
            latest[n]=verdict
            proposals.append(dict(n=n,k=c.rows[n]["k"],before=c.draft[n],text=s,priority=priority))
        note={3831:"两个入口都保留原文。",5658:"取教程实参结论，计分固定英文另记。",
              903:"同格关系无异议。补查中外文铁路地名后按三键处理。",4900:"MEC 极简码不改，仍待部署证据。",
              7799:"虎式数量另待证，维持 T4 的其余改动。",7662:"保留 T4 其余改动，本次只调整司令部名。"}.get(n,"")
        decisions.append(dict(n=n,k=c.rows[n]["k"],groups=" ".join(grp),
           t4=c.latest.get(n,"中文分支"),decision=verdict,priority=priority,before=c.draft[n],text=s,
           reason=r["reason"],evidence=r["evidence"],note=note,after_status=latest.get(n,"中文分支")))
    ids={r["n"] for r in proposals}
    require(len(ids)==31 and ids&c.initial.keys()=={7662} and
            {n for n in ids if c.latest[n]=="待补证"}=={5012,8173,8288,8672,9968},"与前期交叉")
    require(len(decisions)==230 and len({r["k"] for r in proposals})==31,"唯一编号与键")
    stats=dict(base=T4_BASE,sources=sources,examined=len(decisions),
        issues=Counter(r["decision"] for r in decisions),priorities=Counter(r["priority"] for r in proposals),
        proposed_by_group=Counter(list(groups[n])[-1] for n in sorted(ids)),refined=[7662],
        proposed=len(ids),additional=len(ids-c.initial.keys()),cumulative=len(ids|c.initial.keys()),
        overall=Counter(latest.values()),review_only=True)
    return {"decisions.csv":sheet(decisions),"proposals.csv":sheet(proposals),"summary.json":js(stats)}

if __name__=="__main__":
    run(build)
