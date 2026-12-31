"""Offline comparison of T3 place names, scenarios and the linked T1 and T2 drafts."""
from collections import defaultdict
from pathlib import Path
import json,re,sys,argparse

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import table,read,require,outputs,STAGE,STATUS


def view():
    rows=table(D/"decisions.csv")
    entries={str(x["n"]):x for x in read(STATUS)["entries"]}
    meta={x["n"]:x for x in table(STAGE/"inventory.csv")}
    widths={r["n"]:r for r in table(D/"layout/entry.csv")}
    info=defaultdict(list)
    holds=defaultdict(list)
    for r in table(D/"map-objectives.csv"):
        for item,other in (("city","objective"),("objective","city")):
            info[r[item]].append(f'对照 #{r[other]}　{r["reason"]}　{r["maps"]}　{r["scenes"]}')
    for r in table(D/"scenario_data/date-differences.csv"):
        holds[r["date_n"]].append(f'{r["owner"]}/{r["scenario"]} {r["variant"]}　日期标签 {r["label"]}，首回合 {r["turn1"]}。不自动更改。')
    for r in table(D/"layout/d1-pairs.csv"):
        if r["scale"]=="150" and r["introduced"]:
            holds[r["n"]].append(f'UI 150% 离线风险　{r["introduced"]}。边框净距 {r["frame"]} 像素，兵种文字净距 {r["label_gap"]} 像素，待实机。')
    for r in table(D/"linked.csv"):
        n=r["n"]
        info[r["linked_to"]].append("同步建议 #"+n+"　"+r["text"].strip())
        rows.append(dict(n=n,k=r["k"],module="linked",batch="linked",focus=meta[n]["group"]+" 联动",
                 working_line=meta[n]["working_line"],decision="建议修改",method="逐条复核",priority=r["priority"],
                 english=entries[n]["en"],working=r["before"],text=r["text"],
                 reason="与 #"+r["linked_to"]+" 联动。"+r["note"],evidence=r["evidence"]))
    data=[]
    for row in rows:
        n=row["n"]
        x={k:row[k] for k in ("n","k","module","batch","focus","working_line","decision","priority","reason","evidence","text")}
        if n in widths:
            info[n].insert(0,"UI 150%　"+widths[n]["status"]+"　"+widths[n]["observed"])
        x.update(before=row["working"],en=row["english"],followup=row["method"],layout="\n".join(info[n]),hold="\n".join(holds[n]))
        data.append(x)
    require(len(data)==3996 and set(widths)=={x["n"] for x in data if x["text"]},"对照页范围")
    groups=[["但泽","1206 5633 7176 7412 7439"],["战时名","1005 1171 1206 1637 1696 2282 5611 5633 5869 5927 5964 6391"],
            ["同名异地","1078 2383 2385 5534 6462 6463"],["斯海尔德河","5610 7327 8912"],
            ["目标和驻军","802 5382 14906 2282 6391 16657"],["D1 风险","1427 15655"],
            ["日期有差异"," ".join(sorted(set(r["date_n"] for r in table(D/"scenario_data/date-differences.csv"))))],
            ["六处联动"," ".join(r["n"] for r in table(D/"linked.csv"))]]
    page=(D.parent/"t1/review.template.html").read_text(encoding="utf8")
    page=page.replace("游戏机制与操作","地名、关名与作战目标").replace("精校　·　T1","精校　·　T3")
    page=page.replace("证据限于本地资料与离线验证。","包含 3,990 条本组记录和 6 条联动建议。未做游戏实测。")
    page=page.replace("“沿用”指已有依据的短标签。待补证和暂缓不计通过。","“沿用”指有前次证据支持的译文。待补证不计通过。")
    page=page.replace(',"暂缓"','').replace('<option value="P1">P1 影响判断</option>',"")
    page=page.replace('建议表</a>','本组建议</a>　·　<a href="linked.csv">联动建议</a>')
    page=re.sub(r"const modules=.*?;",'const modules={cities:"地图",objectives:"目标",scenario_data:"关名与日期",linked:"联动建议"};',page)
    page=page.replace('r.batch==="milestones"?"里程碑":modules[r.module]','modules[r.module]')
    page=re.sub(r"for\(const \[label,q\] of .*?\)\$\(",lambda m:"for(const [label,q] of "+json.dumps(groups,ensure_ascii=False)+")$(",page)
    page=page.replace('r.en,r.reason','r.en,r.layout,r.hold,r.reason')
    data_json=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    require(json.loads(data_json)==data and page.count("__ROWS__")==1,"页面数据")
    return {"review.html":page.replace("__ROWS__",data_json).encode()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(D,view(),p.parse_args().record)
