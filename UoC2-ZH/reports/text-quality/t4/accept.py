"""Verify scope, numerical review, scene links, references and an in-memory overlay only."""
import argparse,json,re,sys
from collections import Counter
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STATUS,STAGE,WORK,PINS,sha,read,table,js,sheet,require,outputs,controls,parts
from delta import parse
from t4.compile_t4 import lines

# Every changed sequence of Arabic numeral tokens was referred back to the original string and the decision.
NUMERIC={22,27,29,31,33,35,37,40,43,44,57,61,73,75,86,93,99,107,108,113,115,116,132,146,149,177,183,
         607,7516,7765,7798,7799,7917,8901,8903,9061,9063,9077,9115,9131,9135,9145}


def validate():
    require(all(sha(p)==PINS[p] for p in (STATUS,WORK)),"冻结输入")
    originals={x["n"]:x for x in read(STATUS)["entries"]}
    inv=table(STAGE/"inventory.csv")
    protected={int(r["n"]) for r in inv if r["protected"]=="1"}
    prior={int(x["n"]):x for x in table(D.parent/"t1/decisions.csv")}
    decisions={}
    for g,count in enumerate((2905,8664,3990,1246),1):
        rows=table(D.parent/f"t{g}"/"decisions.csv")
        expected={int(x["n"]) for x in inv if x["group"]=="T"+str(g)}
        require(len(expected)==len(rows)==count and {int(r["n"]) for r in rows}==expected,"范围")
        for r in rows:
            n=int(r["n"])
            require(n not in decisions and originals[n]["k"]==r["k"],("重号或错键",n))
            decisions[n]=r["decision"]
    require(len(decisions)==16805 and len(inv)==16852,"英文字典范围")
    audit=table(D/"decisions.csv")
    reviews=table(D/"milestones/decisions.csv")
    for r in audit+reviews:
        item=originals[int(r["n"])]
        require(item["text"]==r["working"].replace("␠"," ") and item["en"]==r["english"].replace("␠"," "),
                ("英中底本不一致",r["n"]))
    follow={int(x["n"]) for x in reviews}
    require(len(follow)==len(reviews)==135 and follow=={n for n,v in prior.items() if v["followup"]=="T4 叙事连读"},"T1 回查")
    for x in reviews:
        n=int(x["n"])
        require(decisions[n]=="待补证" and x["k"]==originals[n]["k"],("重复回收",n))
        decisions[n]=x["decision"]
    layout=read(D/"layout/summary.json")
    base={k:v[0] for k,v in parse(WORK.read_bytes(),"work").items()}
    overlay=base.copy()
    changes={}
    current=set()
    for name in ("t1/proposals","t2/proposals","t3/proposals","t3/linked","t4/proposals","t4/linked"):
        for row in table(D.parent/(name+".csv")):
            n=int(row["n"])
            w=originals[n]
            path=tuple(row["k"].split("/"))
            draft=row["text"]
            require(row["k"]==w["k"] and n in decisions and n not in changes and
                    row["before"]==w["text"]==overlay[path] and draft.strip() and draft!=overlay[path]
                    and "\0" not in draft and "\r" not in draft and "\ufffd" not in draft
                    and parts(draft)==parts(w["en"]) and controls(draft)==controls(w["en"])
                    and draft.count("\n")==w["en"].count("\n") and draft.endswith("\n")==w["en"].endswith("\n"),("格式",n))
            if name.startswith("t4/"):
                require((n in follow)==(name=="t4/linked") and decisions[n]=="建议修改",("分表",n))
                current.add(n)
            decisions[n]="建议修改"
            changes[n]=overlay[path]=draft
    require(len(base)==len(overlay)==16852 and len(changes)==sum(base[k]!=v for k,v in overlay.items())
            ==400+len(current)==Counter(decisions.values())["建议修改"],"内存变更数")
    require(len(protected)==50 and protected&changes.keys()=={8368,8641} and not protected&current,"样本范围")
    require(current=={int(r["n"]) for r in audit+reviews if r["text"]} and
            not current&{60,117,626,7671,7672},"范围和未决项")
    require({int(x["n"]) for x in table(D/"numbers.csv")}==NUMERIC,"数字变化需复裁")
    require("23日" in changes[607] and all("6 月 4 日" in changes[n] for n in (8901,8903))
            and "第13军" in changes[9077] and "19 名将军" in changes[9115] and "中校" in changes[9177],"关键史实")
    require("第4回合" not in changes[7917] and "第1回合" in changes[7917] and "目标面板" in changes[7917]
            and "去你的！" in changes[8925] and "斯奈普" in changes[316] and "斯奈普" in originals[9043]["text"]
            and "怀尔德隘口" in changes[7798] and "远程沙漠大队" in changes[7798],"关卡联动")
    require(all("蓝色行动" in changes[n] for n in (7885,7893,9001,9015,9017)),"同一行动")
    require(len(table(D/"milestones/pairs.csv"))==135 and len(table(D/"baku.csv"))==16 and
            len(table(D/"werbomont.csv"))==2,"联动入口")
    # Validate every carried-forward branch, not just a sample of lengthy dispatches.
    reuse=[]
    evidence={}
    for batch,filename in (("army","contexts"),("dispatch","evidence"),("story","evidence")):
        for record in lines(D/batch/(filename+".jsonl")):
            n=record["n"]
            w=originals[n]
            require(n not in evidence and record["en"]==w["en"] and record.get("k",record.get("key"))==w["k"]
                    and record.get("text",record.get("zh"))==w["text"],("本批文本变化",n))
            evidence[n]=record
    require(len(evidence)==1246,"原始证据数")
    for row in audit:
        n=int(row["n"])
        proof=evidence[n]
        if row["decision"]!="沿用":
            continue
        require(not row["focus"] and proof["old"]["note"] and proof["uses"] and proof["e1"] and
                proof["old_stable"]==proof["stable"]==proof["text"]==row["working"].replace("␠"," "),("沿用内容变化",n))
        reuse.append(dict(n=n,k=row["k"],prior=proof["old"]["at"],same_published_and_working=True,
                     uses=len(proof["uses"]),controls=" ".join(sorted({k[0] for k in proof["e1"]})),basis=row["reason"]))
    require(len(reuse)==346,"沿用范围")
    widths=table(D/"layout/widths.csv")
    require(all(layout["inputs"][f]==sha(D/f) for f in ("proposals.csv","linked.csv")),"测量输入过期")
    require(len(widths)==layout["comparisons"] and len(current)==layout["suggestions"] and
            not any(layout[k] for k in ("live_game_tested","new_glyph_gaps","untested","no_confirmed","risks")),
            "排版结果需要复裁")
    require(Counter(r["draft_issue"] for r in widths)=={"未见异常":1272,"仅进位":84,"未超上界":6},
            "定稿排版状态")
    for scale in ("100","150","200"):
        for profile in ("base","enhanced"):
            subset=[r for r in widths if r["scale"]==scale and r["profile"]==profile]
            require({int(r["n"]) for r in subset}==current and all(r["risk_increased"]=="0" for r in subset),
                    ("覆盖或排版风险",scale,profile))
    totals=Counter(decisions.values())
    trial=table(D/"first-layout.csv")
    match=lambda r:tuple(r[k] for k in ("n","control","scale","profile","state","condition","source"))
    final={match(r):r for r in widths}
    require(len(trial)==52 and len({r["n"] for r in trial})==16 and
            all(r["draft_issue"]=="孤立标点" and r["risk_increased"]=="1"
                and final[match(r)]["risk_increased"]=="0" and final[match(r)]["draft_issue"]!="孤立标点"
                for r in trial),"首轮新增标点告警未消除")
    added_150=sorted({int(r["n"]) for r in widths if r["scale"]=="150" and int(r["added_lines"] or 0)>0})
    stats=dict(added_lines_at_150=added_150,working_sha256=sha(WORK),reviewed_english=len(decisions),dictionary_total=len(overlay),
               review_only=True,applied=0,t4_current=len(current),proposed_total=len(changes),t1_returns=len(follow),
               t1_to_t4_latest_dispositions=totals,numbers_reviewed=len(NUMERIC),prior_evidence=len(reuse),
               protected_in_t4=sum(int(x["n"]) in protected for x in audit),in_game=False,font_changes=0,
               exceptions_in_previous_stages=sorted(protected&changes.keys()),layout=layout["comparisons"],
               unresolved_originals=[117,7799],extra_lines=layout["line_growth"])
    return {"acceptance.json":js(stats),"reuse.csv":sheet(reuse)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,validate(),parser.parse_args().record)
