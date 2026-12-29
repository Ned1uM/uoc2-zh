"""Create a local, self-contained read-only comparison. Check draft values against the E1 replay."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR.parent))
from baseline import BUILD, PINS, WORK, STAGE, js, outputs, read, require, sha, table, sheet

HOLD = {
    8368: "原确认样本，已核准订正。进攻损失 1 点普通兵力，有机会形成失散官兵。只损失 1 支配属分队时，这条途径不会让它回来。与 8370 一起看。",
    8370: "与 8368 的情况相同。这是防守一方的说明，与进攻说明一同订正，尚未合并。",
    8641: "原确认样本，已核准订正。预备池会清空。以 5 点步兵为例，附近只有一个空格时只放得下 3 点。与 8744 一起看。",
    8744: "与 8641 说的是同一次断补。两处已一同订正，尚未合并。",
}
TIERS={"replay":"离线回放","model":"条件模型","bound":"仅几何上界","advance":"仅文字进位"}


def punctuation(row):
    result=[]
    for i,line in enumerate(row.get("lines",[])):
        s=line.strip()
        if s and (s == "•" or re.match(r"[、）！？。：”，：%；]",s) or re.search("[（“]$",s)):
            result.append([i+1,s])
    return result


def verify():
    trace=read(DIR/"layout/replay.json")
    proposals={int(r["n"]):r for r in table(DIR/"proposals.csv")}
    require(trace["working_sha256"] == PINS[WORK] and trace["build"] == BUILD and not trace["live_game_tested"]
            and trace["proposals_sha256"] == sha(DIR/"proposals.csv"),"排版基线与建议表不同")
    layout={p["n"]:p for p in trace["proposals"]}
    require(layout.keys()==proposals.keys() and len(layout)==len(trace["proposals"]),"排版覆盖")
    measurements=trace["comparisons"]
    grid={}
    for z in (100,150,200):
        grid[z]={}
        for style in ("base","enhanced"):
            cases=[r for r in measurements if r["scale"]==z and r["profile"]==style]
            require(cases and len(cases)==trace["totals"][str(z)][style]["相关样本"],"同条件对照样本")
            grid[z][style]=dict(count=len(cases),quality=Counter(r["evidence"] for r in cases),
                               increased_lines=sum(r["line_increase"]>0 for r in cases),
                               new_or_worse=sum(r["risk_increased"] for r in cases))
    issues=[dict(n=r["n"],scale=r["scale"],style=r["profile"],control=r["control"],
                 before=punctuation(r["before"]),after=punctuation(r["after"]))
            for r in measurements if punctuation(r["after"])]
    require(not any(r["risk_increased"] for r in measurements),"新显示风险待处理")
    require(all(not g["introduced"] for p in layout.values() for g in p["glyphs"]),"新增缺字")
    scores=[dict(n=r["n"][0],points=r["args"][0],gap=r["after"]["gap"])
            for r in measurements if r["scale"]==150 and r["profile"]=="enhanced"
            and r["n"][0] in (9927,9928) and abs(r["args"][0])==9999]
    require({r["n"] for r in scores}=={9927,9928},"计分栏缺口")
    positions=[]
    for n,p in layout.items():
        require(p["path"]==proposals[n]["k"] and p["priority"]==proposals[n]["priority"],"建议身份")
        trials=[r for r in measurements if n in r["n"] and r["scale"]==150 and r["profile"]=="enhanced"]
        tiers=sorted({TIERS[r["evidence"]] for r in trials})
        if p["confirmed"]:
            require(tiers and all("未测" not in states for c in p["controls"]
                    for profiles in c["scales"].values() for states in profiles.values()),("入口缺样",n))
        else:
            require(not tiers,("入口需重核",n))
        positions.append(dict(n=n,coverage="、".join(tiers) or "入口待证，仅查参考字形",
            at_150=" / ".join(p["confirmed"]),added_lines=max([0]+[r["line_increase"] for r in trials]),
            signal=" / ".join(sorted({r["after"]["issue"] for r in trials}))))
    metrics=dict(build=BUILD,proposals=len(proposals),counts=Counter(r["coverage"] for r in positions),
        no_confirmed_position=[r["n"] for r in positions if not r["at_150"]],
        advance_only=[r["n"] for r in positions if r["coverage"]=="仅文字进位"],
        grid=grid,score_150=scores,additional_glyph_gaps=0,line_edge_alerts=issues,
        source=sha(DIR/"layout/replay.json"),live_game_tested=False)
    return positions,metrics


def bundle():
    positions,metrics=verify()
    coverage={str(p["n"]):p for p in positions}
    source={str(r["n"]):r for r in map(json.loads,(STAGE/"t1.input.jsonl").read_text(encoding="utf8").splitlines())}
    proposals={r["n"]:r for r in table(DIR/"proposals.csv")}
    decisions=table(DIR/"decisions.csv")
    data=[]
    for r in decisions:
        n=r["n"]
        w=source[n]
        require(r["k"]==w["k"] and (r["decision"]=="建议修改")== (n in proposals),"对照页身份")
        x={key:r[key] for key in ("n","k","module","batch","working_line","decision","priority","focus",
                                   "followup","reason","evidence")}
        x.update(en=w["en"],before=w["text"],text="",hold=HOLD.get(int(n),""),layout="")
        if n in proposals:
            p=coverage[n]
            x["text"]=proposals[n]["text"]
            x["layout"]="UI 150% 增强组合 · "+p["coverage"]
            if p["at_150"]:
                x["layout"]+=" · "+p["signal"]+" · "+p["at_150"]
            if p["added_lines"]:
                x["layout"]+=" · 最多增加 "+str(p["added_lines"])+" 行"
        data.append(x)
    require(len(data)==len({r["n"] for r in data})==2905 and sum(bool(r["hold"]) for r in data)==4,"对照页覆盖")
    template=(DIR/"review.template.html").read_text(encoding="utf8")
    require(template.count("__ROWS__")==1,"模板槽")
    blob=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    require(json.loads(blob)==data and "</script" not in blob.lower(),"嵌入编码")
    return {"layout/coverage.csv":sheet(positions),"layout/summary.json":js(metrics),
            "review.html":template.replace("__ROWS__",blob).encode("utf8")}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(DIR,bundle(),parser.parse_args().record)
