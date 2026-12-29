"""Limits of the two approved exceptions. Never edit the 50 original sample records."""
from pathlib import Path
from baseline import ZH, read, sha, table, require

HERE=Path(__file__).resolve().parent
SAMPLES={8368:32,8641:31}
PAIRS={8368:8370,8641:8744}
CLOSED=set(SAMPLES)|set(PAIRS.values())
LOSS="每损失 1 个普通兵力点，相应人员就会阵亡或失散。\n损失的配属分队不会转为失散官兵。\n"
POOL="预备兵力池清空，失散官兵数量受周围格子容量限制"
APPROVED={8368:LOSS,8370:LOSS,8641:"• 第 3 回合：所有指挥点受压制，"+POOL,
          8744:"已连续 3 回合缺乏补给，所有指挥点受压制。\n"+POOL+"。\n若下回合仍缺乏补给，司令部将被摧毁。\n"}


def evidence(rows):
    samples=ZH.parent/"UoC2-phase1/samples.csv"
    require(sha(samples)=="88bd66265e66503ffe468f98f23d82cf785c4431e83b565fba436950412fae9b","原确认样本变化")
    original=table(samples)
    require(len(original)==50 and set(APPROVED)==CLOSED, "例外范围")
    for n,pos in SAMPLES.items():
        rec=original[pos-1]
        require((rec["词条 ID"],rec["英文原文"],rec["精校译文"])==
                (rows[n]["k"],rows[n]["en"],rows[n]["text"]),("样本不符",n))
    loss=read(HERE/"tooltips/combat-evidence.json")["losses_kia_sup_stragglers"]
    pool=read(HERE/"cross/cross.json")["hq_pool"]
    require(loss=={"step":[1,0,1],"specialist":[1,0,0],"mixed":[2,0,1]},"战损路径变化")
    require([v["total"] for v in pool]==[0,3,1,0,5,3,0,5] and all(v["pool_cleared"] for v in pool),
            "预备兵力池路径变化")
    require(rows[8368]["en"]==rows[8370]["en"] and "same goes for specialists" in rows[8368]["en"]
            and "all force pool steps" in rows[8641]["en"] and "turned to stragglers" in rows[8744]["en"],
            "英文上游已变，需复核")
    return [dict(n=n,k=rows[n]["k"],sample=SAMPLES.get(n,""),en=rows[n]["en"],
                 before=rows[n]["text"],text=APPROVED[n],
                 test="tooltips/combat-evidence.json#losses_kia_sup_stragglers" if n<8400 else "cross/cross.json#hq_pool",
                 status="确认订正，待集中合并") for n in sorted(CLOSED)]


def apply_to_draft(x):
    n=x["n"]
    if n not in CLOSED:
        return
    note=("官方英文将普通兵力点的失散规则套给配属分队。只损失配属时不进入失散抽取。攻防同改，保留人员作为阵亡或失散的主语。"
          if n<8400 else "第三次缺补清空预备池，仅处理合格兵力。周围没有可用位置时可放下 0 点，一个空格可放 3 点，不能保证全部转为失散官兵。")
    x.update(decision="建议修改",text=APPROVED[n],priority="P1",reason=note,followup="确认订正，待集中合并")
    x["evidence"]+="；t1/confirmed.csv；"+("t1/tooltips/combat-evidence.json#losses_kia_sup_stragglers" if n<8400 else "t1/cross/README.md")
