"""Trace title, map and objective records independently. Same-cell records are evidence, not substitutions."""
import argparse
from collections import Counter,defaultdict
from pathlib import Path
import sys
import json

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STAGE,STATUS,WORK,PINS,read,table,sheet,js,outputs,require,sha
from prepare import P
from delta import yaml

EXCEPTIONS={
  (1078,5534):"布列斯特（东线）和布雷斯特（法国）共用一个目标键。不得全局替换。",
  (2610,6627):"爱沙尼亚 Valga 和拉脱维亚 Valka 为双城，保留各自译名。",
  (2450,6785):"完整名 Prise de Koufra 保留法文所指。目标短名是斯特拉斯堡，另有库夫拉誓言的历史回指。",
  (1246,5674):"图元与第聂伯河桥梁在同一格。该关城市目标 5673 是相邻格。",
  (2267,6686):"鲁尔工业区和伍珀塔尔城市对象不同。",
  (2287,5556):"目标指本茨劳。图元萨根是另一地，不能只凭同一格换名。",
  (1541,5489):"桥梁目标和卡霍夫卡城市标记各自保留。",
  (1152,6334):"城市图元的工厂类别和作战目标专名分开。",
  (1081,6248):"布达佩斯和其中的佩斯范围不同。",
  (2492,6615):"塔曼与图兹拉沙嘴不是同一实体。",
  (2112,6246):"跨地图共用，五一城的语义译法与目标的音译需先核全部地理对象。",
  (2112,6774):"与 6246 为一组。核实图元共用者前不直接覆盖。"
}
FEATURES={6113,6491,5482,6779,5569,5620,5636,5668,5915,6780,6781,6777,6321,6015,5393,6782,
          5725,6796,6673,5803,6783,6785,6543,6544,6354,6672,6169,6741}
FUNCTION={6735,6424,6816,6750,6332,5435,6720,6756,6804,6811,5715,6751,6329,6525,6813,6722,5368,6523,6803,6752}


def load(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def link(rows):
    milestones={int(r["n"]):r for r in table(D.parent/"t1/milestones/triggers.csv")}
    mapping={
        8912:(5610,"在“进军安特卫普”关卡中打通斯海尔德河口。\n","和设在安特卫普进路的目标同文口径，保留关卡条件。"),
        8926:(7319,"赢得“鲁尔攻势”关卡。\n","按登记条件须获胜，与进军鲁尔分开。"),
        8970:(7330,"在“强攻塞瓦斯托波尔”关卡中占领塞瓦斯托波尔\n","保留单独占领条件并与新关名同步。"),
        14906:(5382,"阿迪乌格里驻军","原版东非部署第 165 号与目标、城市同格，使用同一战时地名。"),
        15655:(1427,"格里姆斯比本土防卫队","架空《米德兰兹闪电战》1940 年 9 月第 792 号单位。与英国沿海地图同一地名。"),
        16657:(2282,"萨尔劳滕西墙","1944 年《洛林》和《萨尔河谷-孚日山脉进攻战》的第 475 号单位。与同名地图、目标一致，保留西墙指称。"),
    }
    home,=[r for r in table(D.parent/"t2/units/contexts.csv") if r["n"]=="15655"]
    require(home["key"]==rows[15655]["k"] and home["unit_ids"]=="blitzkrieg.usc#792" and
            home["scenario"]=="rule_britannia","英军本土防卫队部署")
    west,=[r for r in table(D.parent/"t2/units/contexts.csv") if r["n"]=="16657"]
    require(west["unit_ids"]=="france.usc#475 west.usc#475" and west["key"]==rows[16657]["k"] and
            west["scenario"]=="alsace_lorraine lorraine" and west["last"]=="1944-11-08","萨尔劳滕部署")
    east=P/"dlc6/data/campaigns/desert.usc/scenarios/amba_alagi"
    field=lambda filename:yaml.load((east/filename).read_bytes(),Loader=yaml.CSafeLoader)
    unit,=[r for r in field("units.yml") if r["id"]==165]
    obj,=[r for r in field("objectives.yml") if r["id"]==5]
    require(unit["name_brief"]==rows[14906]["k"] and obj["name_brief"]==rows[5382]["k"]
            and unit["uv"]==obj["model"]["uv"]==[51,34],"驻军联动")
    out=[]
    for n,(parent,changed,note) in mapping.items():
        w=rows[n]
        if n in milestones:
            proof=milestones[n]
            require(w["text"].strip()==proof["prompt"].strip() and
                    rows[parent]["text"] in (proof["name"],proof["goal"]),("里程碑",n))
        out.append(dict(n=n,k=w["k"],before=w["text"],text=changed,priority="P2",
                       linked_to=parent,note=note,
                       evidence="t1/milestones/triggers.csv#"+str(n) if n in milestones else
                                "t2/units/contexts.csv#"+str(n) if n in (15655,16657) else
                                "dlc6/data/campaigns/desert.usc/scenarios/amba_alagi/units.yml#165"))
    return out


def group(n,m,old,after):
    if after[n]==after[m]:
        return "同文" if old[n]==old[m] else "本轮对齐"
    if (n,m) in EXCEPTIONS:
        return EXCEPTIONS[n,m]
    if m==6767:
        return "全名占位，不覆盖地点"
    if m in FEATURES:
        return "设施、通路或限定名，分别看目标实际含义"
    if m in FUNCTION:
        return "行动要求或用途说明"
    if after[n] in after[m] or after[m] in after[n]:
        return "专名与组合名、局部名或含动作的目标"
    return "同格差异待核"


def concordance(working,after):
    lookup={x['n']:x for x in load(D/'objectives/evidence.jsonl')}
    maps=load(D/'cities/evidence.jsonl')
    pairs=defaultdict(list)
    for x in maps:
        n=x["n"]
        require(working[n]==x["text"],("地图工作稿",n))
        for geo in x["refs"]:
            for hit in geo["targets"]:
                m=hit["n"]
                require(working[m]==hit["text"],("目标工作稿",m))
                correct=[r for r in lookup[m]["definitions"]
                         if r["path"]+"#"+str(r["id"])==hit["source"] and r["map"]==geo["map"]
                         and r["field"]==hit["field"] and r["model"].get("uv")==geo["uv"]]
                require(len(correct)==1,("坐标或关卡不一致",n,m))
                pairs[n,m].append(dict(map=geo["map"],uv=geo["uv"],scene=correct[0]["scenario"],
                                       field=geo["field"],target=hit["field"],origin=hit["source"]))
    require(len(maps)==1972 and len(lookup)==1458 and len(pairs)==898
            and sum(map(len,pairs.values()))==1530,"地图、目标关联范围")
    records=[]
    for (n,m),matches in sorted(pairs.items()):
        points=sorted({r["map"]+"@"+",".join(map(str,r["uv"])) for r in matches})
        records.append(dict(city=n,objective=m,old_city=working[n],old_objective=working[m],
                            city_draft=after[n],objective_draft=after[m],reason=group(n,m,working,after),
                            maps=" / ".join(points),sites=len(matches),
                            conditions=" ".join(sorted({r["field"]+"+"+r["target"] for r in matches})),
                            scenes=" ".join(sorted({r["scene"] for r in matches})),
                            files=" | ".join(sorted({r["origin"] for r in matches}))))
    confirmed=pairs[1206,5633]
    require(len(confirmed)==4 and all(z["uv"]==[237,154] for z in confirmed)
            and {z["scene"] for z in confirmed}=={"danzig_corridor","east_pommern","sonnenwende","unthinkable"},
            "但泽四处引用")
    return records


def result():
    require(sha(WORK)==PINS[WORK] and sha(STATUS)==PINS[STATUS],"工作稿变化")
    rows={r["n"]:r for r in read(STATUS)["entries"]}
    base={n:w["text"] for n,w in rows.items()}
    after=base.copy()
    linked=link(rows)
    edits=table(D/"proposals.csv")
    for r in edits+linked:
        n=int(r["n"])
        require(after[n]==r["before"]==base[n] and rows[n]["k"]==r["k"],("底本",n))
        after[n]=r["text"]
    require(after[1206]==after[5633]=="但泽" and after[7176]=="但泽走廊"
            and "但泽附近" in after[7439] and "波兰走廊" in after[7412],"但泽及波兰走廊")
    require(after[2383]==after[6462]==after[6463]!=after[2385],"斯拉维扬斯克同名异地")
    require(all(after[x["linked_to"]] in after[x["n"]] for x in linked),"回指未对齐")
    require(all(after[a]==after[b] for a,b in ((802,5382),(1005,5869),(1171,5611),(1647,5934),
        (1637,5927),(1696,5964),(2282,6391),(1679,5954),(2000,6168),(2069,6214),(2431,6498),(2572,6606),(5882,5883),(1226,5649),(5649,5652))),
        "同一实体未对齐")
    records=concordance(base,after)
    summary=dict(total=len(records),associations=sum(x["sites"] for x in records),
        before_equal=sum(x["old_city"]==x["old_objective"] for x in records),
        after_equal=sum(x["city_draft"]==x["objective_draft"] for x in records),
        changed=[(x["city"],x["objective"]) for x in records if x["reason"]=="本轮对齐"],
        open_pairs=[(x["city"],x["objective"]) for x in records if x["reason"]=="同格差异待核"],
        danzig=[x for x in records if x["city"]==1206 and x["objective"]==5633][0])
    return {"linked.csv":sheet(linked),"map-objectives.csv":sheet(records),"relations.json":js(summary)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(D,result(),p.parse_args().record)
