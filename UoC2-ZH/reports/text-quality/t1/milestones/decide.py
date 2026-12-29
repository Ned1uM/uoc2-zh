"""Apply the lead's reviewed milestone conditions to the locked, height-preserving report rows."""
from pathlib import Path
import sys
import argparse
import json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from baseline import table, read, require, STATUS, outputs

FOLDER=Path(__file__).resolve().parent
# Hand decisions only. All surrounding metadata comes from the original records.
CHANGES={
    8902: ("P2","在第4次卡西诺战役关卡中获胜。","罗马是主要目标之一。只夺取罗马、未达成其他主要目标时不解锁。没有单列的罗马条件。"),
    8914: ("P2","在“市场花园行动”关卡中获胜，但未达成“阿纳姆”目标。","反向检查目标的结算标志，不能推断整场一次也没有进过该格。"),
    8956: ("P1","在“水星行动”关卡中获胜。","原提示将马莱迈写成必要条件。机场为额外目标 1，主线胜利且未取得机场时仍解锁。"),
    8968: ("P2","在莫斯科大门关卡中获胜，但未达成“诺金斯克”目标","条件对应该目标的最终未达成，与 8966 正向目标相对。"),
    8974: ("P2","在叶尔尼亚关卡中获胜，但未守住叶尔尼亚","反向条件仍要本关获胜。保留与正向 8976 相反的守住要求。"),
    9010: ("P1","在“冬季风暴行动”关卡中获胜，但未达成“会合”目标","原提示只有会合失败。失利时即使会合失败也不会解锁。"),
    9012: ("P2","在顿河大劫关卡中获胜，并达成“保全匈牙利军”目标","原提示只给出目标题名。实际绑定该关卡的损失限制目标，未对损失阈值另下断言。"),
    9036: ("P1","在“战斧行动”关卡中获胜，但未达成“哈法雅山口”目标","完成条件为本关获胜且该目标未达成，不能建议玩家单纯放弃进攻或直接失败。"),
    9082: ("P1","在阿拉曼的灾难关卡中获胜，但未达成限制装甲损失的“轴心国装甲”目标","负向条件是未达成损失限制目标，仍须赢得关卡。"),
    9088: ("P1","在卡塞林隘口战役关卡中获胜","泰贝萨为额外目标 6，获胜且未取泰贝萨时照常解锁。与 9089 的历史叙述分开。"),
    9156: ("P2","在“堡垒行动南线”关卡中获胜，但未按时占领普罗霍罗夫卡","保留原文的按时条件，反向目标失败和关卡获胜须同时成立。"),
}
DETAIL_NOTES={
    8907:"与 8906 的卡昂目标分开。保留现有全城时间订正，不能由关卡目标时间推算实际日期。",
    8957:"德国伞兵叙述不参与马莱迈机场达成判断，8956 的改动不替换本段战史。",
    9003:"保留保卢斯和第6集团军。‘停下来’是渡河前暂停推进，不能理解成从未过河，后续与 9005 连读。",
    9005:"与 9003 跨关连读，里程碑只取本关结果。战役级机动与城内逐屋争夺的转换保留。",
    9065:"歌曲背景与德军部队的后续使用属于叙述内容，保留传闻语气，不作为解锁条件。",
    9079:"开罗胜利游行是当时的预想，后段说明未能抵达，需与架空战役路线分开。",
    9089:"隆美尔对泰贝萨的判断为背景说明，不是 9088 触发时需要额外检查的城市。",
    9129:"沿用已测的捷克语暗号转写，不恢复正式简中字库缺字的附标字符。另见 recheck-152/runtime.md。",
    9141:"与 9140 的消灭单位条件相对照。这里讲的是该部队的战役处境，不是另一条任务判定。",
    9151:"地名与 9150 同关，铁路和锰矿说明是战史上下文，不作为机制条件重复计入。",
}


def findings():
    words = {r["n"]:r for r in read(STATUS)["entries"]}
    hits=table(FOLDER/"triggers.csv")
    result=[]
    def add(n, note, links, decision="保留", text=None, severity=None):
        row=dict(n=n,decision=decision,note=note,evidence=links)
        if text is not None:
            row.update(priority=severity, text=text)
        result.append(row)
    for r in hits:
        n=int(r["n"])
        src=[r["source"]+"#"+r["scene"],"t1/milestones/triggers.csv#"+str(n),
             "lib/uoc2/state/campaign/campaign.pyc:1356–1377"]
        require(words[n]["text"].rstrip()==r["prompt"],n)
        if n in CHANGES:
            severity,new,note=CHANGES[n]
            if n in (8902,8956,9088):
                src+=["t1/milestones/evidence.json#contrasts/"+str(n)]
            add(n,note,src,"建议修改",new+"\n",severity)
        elif r["objective"]:
            require(r["exclude"]=="False" and r["ok_with"]=="1" and r["ok_without"]=="0",n)
            require(r["goal"] in r["prompt"] or n==9140,n)
            detail=f"在《{r['name']}》取得胜利的前提下检查目标 {r['ids']}（{r['models']}）。"
            if n==9140:
                note="原文 Destroy 和目标标题‘击败’在此都指消灭骷髅师。"
            elif n==9148:
                note="塔曼仅核对俘获撤退部队这一目标的标识；截止回合继续延期。"
            else:
                note=f"说明指向“{r['goal']}”，与原生正向触发相符。未另判定该目标的完成过程。"
            add(n,detail+note,src)
        else:
            require(r["ok_with"]==r["ok_without"]=="1" and r["name"] in r["prompt"],n)
            require(("完成" in r["prompt"] or "获胜" in r["prompt"]) and
                    any(w in words[n]["en"].lower() for w in ("complete ","win ","winning ")), n)
            add(n, f"《{r['name']}》的战役里程碑没有独立目标条件。通关成立才登记。"+
                ("舰队为叙事结果，无额外沉舰数值要求。" if n==9020 else "关卡标题与工作词典相符。"),src)
        if r["details"]:
            k=int(r["details"])
            require(words[k]["k"]==words[n]["k"]+"_details",k)
            src=src+["reports/recheck-152/exec.md", "translation_status.json#"+str(k)]
            if k in (9153,9167):
                before=words[k]["text"]
                if k==9153:
                    text=before.replace("红军从第聂伯河柳季日和布克林弯曲部桥头堡突围时遇\n到一些困难，",
                                        "红军从第聂伯河的柳季日和布克林河湾两处桥头堡\n突围时遇到一些困难，")
                    note="Bukrin Bend 与 5554、7853 同一对象。统一为布克林河湾，同时消除遇／到拆词。"
                else:
                    text=before.replace("柳捷日","柳季日")
                    note="两处 Lyutezh 与本关里程碑标题 9166、目标 6033 及 7852、9153 同地。"
                require(text!=before,k)
                add(k,note,src+["5554 / 6033 / 7852–7853 / 9153 / 9166–9167"],"建议修改",text,"P2")
            elif k in DETAIL_NOTES:
                add(k,DETAIL_NOTES[k],src)
            else:
                add(k,f"已核《{r['name']}》的解锁条件归属 {n}。本段只作叙述展示，T4 连读时核对史实、措辞和路线。",src,"待补证")
    add(9188,"首次解锁是共用提示，仅表示第一次，不另加解锁门槛。",
        ["reports/layout-e1/bindings.csv#id_super_tooltip_milestone_first_time"])
    require({r["n"] for r in result}==set(range(8889,9189)) and len(result)==300,"coverage")
    return sorted(result,key=lambda r:r["n"])


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    args=p.parse_args()
    outputs(FOLDER,{"findings.jsonl":b"".join((json.dumps(r,ensure_ascii=False)+"\n").encode() for r in findings())}, args.record)
