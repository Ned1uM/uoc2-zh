"""Independent receipts for T5 cross-checks, changes, regressions and pending cases."""
from collections import Counter
from pathlib import Path
import sys,json,subprocess
from cross_inputs import D,Corpus,STATUS,WORK,read,table,require,valid,sha,sheet,js,run
from structure_check import balanced,iso

def subset(rows):
    import hashlib
    keep=[r for r in rows if r["decision"]=="保留"]
    return sorted(keep,key=lambda r:hashlib.sha256(("T5-"+str(r["n"])).encode()).digest())[:max(10,(len(keep)+4)//5)]

def scope(c,rows):
    unique={int(r["n"]):r for r in rows}
    require(len(rows)==len(unique)==31,"重复或缺失")
    require(all(n in c.eng and n not in c.protected and r["k"]==c.rows[n]["k"] and
            c.draft[n]==r["before"] and r["text"] not in (c.raw[n],c.draft[n]) and
            valid(c.eng[n],r["text"]) and balanced(r["text"]) for n,r in unique.items()),"越界或格式错误")
    return unique

def guards(c,rows):
    tests=[]
    def reject(name,f):
        try:
            f()
        except (ValueError,KeyError):
            tests.append(name)
        else:
            raise ValueError("未检出 "+name)
    reject("重复编号",lambda:scope(c,rows+rows[:1]))
    for name,n,update in [
        ("旧稿覆盖",7662,dict(before=c.raw[7662])),
        ("越界键",494,dict(k="id_absent")),
        ("保护样本",443,dict(n="8641",k=c.rows[8641]["k"],before=c.draft[8641])),
        ("匿名实参缺失",5012,dict(text="第{}警卫分遣队")),
        ("实参位置标记",5012,dict(text="第{1}{0}警卫分遣队")),
        ("控制符",5658,dict(text="消灭//单位")),
        ("尾换行",8672,dict(text=next(r["text"]for r in rows if r["n"]=="8672").rstrip("\n"))),
        ("右引号",494,dict(text=c.draft[494].replace("”","")))]:
        reject(name,lambda:scope(c,[r|update if int(r["n"])==n else r for r in rows]))
    reject("日期错位",lambda:iso("April 15th, 1942","1942年5月14日"))
    return tests

def actions(c,after):
    for cmd,file in [(("replay_min3.py",),"movement-evidence.json"),(("replay_scope.py","--references"),"scope-evidence.json")]:
        raw=subprocess.check_output((sys.executable,"-B","-X","utf8",*cmd),cwd=D/"actions")
        require(json.loads(raw)==read(D/"actions"/file),"原生实参回放 "+file)
    proof=read(D/"actions/movement-evidence.json")
    require(proof["armored_positioning_assumed"] and proof["A_after_moving"] is None and
            proof["A_at_full_movement"]["remaining"]==0 and len(proof["synthetic_controls"])==14,"雪地特殊规则")
    for x in proof["records"]:
        on=x["count"]==3 and x["visible"]
        require(on==x["min_3"] and x["movement"]==("A" if x["weather"]=="snow" else 3 if on else 2),"移动标记")
    require(after[8173]==after[9968] and after[8173]in after[8288] and "特殊规则" in after[8672],"图例联动")
    require(all(after[n]=="阿瓦什" for n in (903,5445,5446)) and after[819]=="阿瓦士","地名")
    require(after[201].rstrip()==after[7530] and after[8800]!=after[8814],"同文和异义")
    require(after[7662]==c.draft[7662].replace("德军南线总司令部","德军南方司令部"),"只改 T4 译名")
    for a,b in [(11673,11460),(13287,13170),(14886,14816),(15982,3180),(4457,4665),(4665,4666)]:
        require(after[a]==after[b],("交叉称谓",a,b))
    require(after[15983]==after[15982]+"“A”中队","中队")
    for n,ref in [(5946,7880),(6711,7713),(4457,486),(3570,9175),(3502,7525)]:
        require(after[n] in after[ref],("正文一致性",n,ref))

def build():
    c=Corpus()
    after,edits=c.stage5()
    stats=read(D/"summary.json")
    props=table(D/"proposals.csv")
    require(scope(c,props)==edits,"提案一致")
    tests=guards(c,props)
    full=table(D/"decisions.csv")
    require(len(full)==len({r["n"]for r in full})==230 and
        {int(r["n"]) for r in full if r["decision"]=="建议修改"}==edits.keys() and
        all(r["reason"] and r["evidence"] and c.draft[int(r["n"])]==r["before"] and
            (r["text"]or r["before"])==after[int(r["n"])]for r in full),"交叉复核表")
    latest={n:"建议修改" if n in edits else d for n,d in c.latest.items()}
    require(Counter(latest.values())==stats["overall"]==dict(建议修改=600,保留=9999,沿用=5831,待补证=317,
            暂缓=10,保护样本=48) and len(c.delta(after))==600,"累计处置")
    require(c.protected&{n for n,v in after.items() if v!=c.raw[n]}=={8368,8641}
            and not c.protected&edits.keys(),"确认样本")
    samples=[]
    moved=[]
    for grp in ("names","actions"):
        base=table(D/grp/"decisions.csv")
        current={r["n"]:r for r in base}
        pilot=table(D/grp/"pilot.csv")
        require(len(pilot)==30 and all(r["n"] in current for r in pilot),"试审")
        moved.extend(int(r["n"])for r in pilot if r["decision"]!=current[r["n"]]["decision"])
        for r in subset(base):
            samples.append(dict(group=grp,n=r["n"],disposition=current[r["n"]]["decision"],
                    overall=latest.get(int(r["n"]),"中文分支"),evidence=r["evidence"]))
    require(sorted(moved)==[8173,8288,8672,9968],"试审回查")
    actions(c,after)
    form=read(D/"format.json")
    refs=read(D/"references.json")
    expanded=read(D/"expanded.json")
    require(form["leaves"]==16852 and form["english"]==16805 and form["additional"]==36 and
            form["supplements"]==11 and form["structure"]["format_leaves"]==240 and form["dates"]["scenarios"]==411
            and form["changed_here"]==[443,8672],"结构核查")
    require(expanded["t5_changed"]==[196,197] and expanded["replays"]==len(table(D/"expanded.csv"))==468
            and expanded["key_count"]==185 and expanded["missing_context"]==4,"参数展开")
    require(len(table(D/"missing.csv"))==refs["configured"]["unbound_references"]==62 and
            refs["configured"]["unbound"]==44 and refs["static_constants"]["unique"]==51 and
            not refs["new_keys"] and not refs["runtime_patched"],"缺键")
    fixed=read(D/"fixed.json")
    layout=read(D/"layout/results.json")
    win=layout["increment"]
    require(not layout["live_game"] and layout["inputs"]["t5/proposals.csv"]==sha(D/"proposals.csv")
        and layout["overlay_count"]==len(c.initial)==570 and layout["known_e1"]["keys_with_e1_samples"]+len(layout["known_e1"]["without_e1_samples"])==600 and len(win["coverage"])==31 and
        len(win["samples"])==win["summary"]["comparisons"]==426 and not win["summary"]["risks"] and
        not win["summary"]["line_growth"] and win["summary"]["unmeasured"]==[4457,5012] and
        not win["summary"]["new_missing_glyphs"] and not layout["overlay_windows"]["summary"]["risks"],"E1 增量")
    d1=read(D/"d1.json")
    d2=read(D/"d2.json")
    require(d1["working"]==sha(WORK)==layout["working_sha256"] and not d1["live_game"] and not d2["live_game"]
        and not d2["prototype_loaded"] and d1["changed_pairs"]==215 and d1["t2_t3_unchanged"]==630 and
        d1["t5_comparisons"]==15 and len(table(D/"d1-pairs.csv"))==645,"部队配对")
    require(d2["overlay_count"]==600 and d2["t5"]==31 and d2["changed_literals"]==[c.rows[5658]["k"]]
        and fixed["requires_recheck"]==[5658] and len(table(D/"fixed-changed.csv"))==12,"固定英文")
    pairs=table(D/"d1-increment.csv")
    gaps={}
    for level in ("100","150","200"):
        require(d1["t5_risks"][level]==[15983],"D1 观察")
        row,=[r for r in pairs if r["n"]=="15983"and r["scale"]==level]
        gaps[level]=int(row["frame"])
        require(int(row["hits"])>int(row["before_hits"]) and not int(row["label_hits"]),"模型与蓝字")
        for profile in ("base","enhanced"):
            cov=d2["scales"][level]["coverage"][profile]
            require(cov["panel"]["checks"]==78402 and cov["header"]["checks"]==561 and
                    all(not x["new_over"] and not x["worse"] for x in cov.values()),"面板增量")
        require(d2["bonus"]["scales"][level]["counts"]==dict(after=1706,after_padded=16,before=1710,
                before_padded=16,identical=1684,identical_padded=16),"普通、划线、补空格")
    require(gaps["150"]==0 and gaps["200"]<0,"D1 边框")
    result=dict(review_only=True,applied=0,in_game=False,font_changes=0,working_sha256=sha(WORK),
        proposals_sha256=sha(D/"proposals.csv"),dictionary_total=form["leaves"],reviewed_english=len(c.eng),
        linked_checks=len(full),overall=stats["overall"],proposed=len(props),proposed_total=len(c.delta(after)),
        t5_issues=stats["issues"],resolved_from_pending=sorted(n for n in edits if c.latest[n]=="待补证"),
        existing_exceptions=[8368,8641],new_exceptions=[],negative_tests=tests,trial_revisited=sorted(moved),
        retention_sample=Counter(r["group"]for r in samples),layout=win["summary"],
        d1_150=d1["scale"]["150"],d1_t5_risk=[15983],frame_margin_px=gaps,d2_new_over=0,
        fixed_english_watch=fixed["requires_recheck"])
    return {"acceptance.json":js(result),"sample.csv":sheet(samples)}

if __name__=="__main__":
    run(build)
