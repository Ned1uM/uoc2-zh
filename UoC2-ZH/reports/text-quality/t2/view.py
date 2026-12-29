"""Produce the portable T2 comparison with the T1 page components."""
from collections import defaultdict
import argparse
import json
from pathlib import Path
import re
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import require,table,read,outputs


def view():
    rows=table(D/"decisions.csv")
    widths={r["n"]:r for r in table(D/"layout/entry.csv")}
    labels={r["n"]:r for r in table(D/"units/contexts.csv")}
    warnings=defaultdict(list)
    risk=read(D/"layout/d1.json")
    for r in table(D/"layout/d1-pairs.csv"):
        if not r["introduced"]:
            continue
        if r["scale"]=="150":
            warnings[r["n"]].append("150% 普通面板"+("配对" if r["deployed"]=="1" else "条件对照")+"　"+r["kind"]+"　"+r["introduced"])
        if r["scale"]=="200" and r["enroute"]=="1":
            warnings[r["n"]].append("增援内部画布　"+r["kind"]+"　"+r["introduced"])
    data=[]
    for row in rows:
        n=row["n"]
        x={k:row[k] for k in ["n","k","module","batch","working_line","decision","priority","focus","reason","evidence","text"]}
        x.update(before=row["working"],en=row["english"],followup=row["method"],layout="",hold="")
        if n in widths:
            spec=widths[n]
            x["layout"]="UI 150%　"+spec["status"]+"　"+spec["observed"]
            if warnings[n]:
                x["hold"]="现有 D1 字体离线风险，待译名冻结后处理。"+ "　/　".join(warnings[n])
        if n in labels:
            label=labels[n]
            x["layout"]+="\n"+"　".join([s for s in [label["state"],label["unit_ids"],label["types"],
                "兵种序号 "+label["labels"] if label["labels"] else "",label["scenario"]] if s])
        data.append(x)
    require(len(data)==8664 and len(widths)==len([x for x in data if x["text"]]),"对照页范围")
    groups=[
        ["司令部与选择器","4333 4614 4541 4708 4762"],
        ["T部队","11624 12555 13264"],["旧暂译补证","15805"],["美军团营","13140 13282 13281"],
        ["炮种与型号","2771 2925 2926 3121 3308 3309 3386 3387 3412 3413 3936 3937"],
        ["普雷绍夫","15545 15586"],["地名与编组","14897 15488 15829 16045 16510"],
        ["150% 标题风险"," ".join(map(str,risk["scale"]["150"]["new_title_ids"]))],
        ["增援风险"," ".join(sorted(n for n,info in warnings.items() if any("增援" in item for item in info)))],
    ]
    template=(D.parent/"t1/review.template.html").read_text(encoding="utf8")
    template=template.replace("游戏机制与操作","军事专名").replace("精校　·　T1","精校　·　T2")
    template=template.replace("证据限于本地资料与离线验证。","已对照游戏配置和历史资料，未实机验证。")
    template=template.replace("“沿用”指已有依据的短标签。","“沿用”指有现成证据支持的译文。")
    template=template.replace(',"暂缓"','').replace('<option value="P1">P1 影响判断</option>',"")
    template=re.sub(r"const modules=.*?;",'const modules={entities:"装备、配属及其他实体",hqs:"司令部",units:"部队"};',template)
    template=template.replace('r.batch==="milestones"?"里程碑":modules[r.module]','modules[r.module]')
    template=re.sub(r"for\(const \[label,q\] of .*?\)\$\(",lambda m:"for(const [label,q] of "+json.dumps(groups,ensure_ascii=False)+")$(",template)
    template=template.replace('r.en,r.reason','r.en,r.layout,r.reason').replace('id="query" placeholder="搜编号、中文、英文或词条键"','id="query" placeholder="搜编号、译文、英文、词条键或关卡"')
    blob=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    require(json.loads(blob)==data and template.count("__ROWS__")==1,"对照页编码")
    return {"review.html":template.replace("__ROWS__",blob).encode()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(D,view(),p.parse_args().record)
