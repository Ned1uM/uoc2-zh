"""按相同词条、控件、渲染状态比较。余量为负只表示水平进位超过该证据的边界。"""
from collections import Counter,defaultdict
from p3_shared import PROFILES, SCALES, require
from p3_other import paths

ISSUES={"超宽","超出上界","截行","孤立标点"}
RANK={"replay":0,"model":1,"bound":2,"advance":3,"probe":4}
CAPTIONS={"replay":"净宽回放","model":"条件模型","bound":"仅上界",
          "advance":"仅进位","probe":"仅探针","candidate":"仅候选","none":"未测"}


def metric(m,bound=False):
    used=m.get("used")
    limit=m.get("limit")
    m["gap"]=None if used is None or limit is None else limit-used
    if used is None:
        return "未测"
    if m.get("clipped"):
        return "截行"
    if limit is None:
        return "仅进位"
    if bound:
        return "超出上界" if used>limit else "未超上界"
    if used>limit:
        return "超宽"
    if m.get("tail"):
        return "孤立标点"
    return "未见异常"


def severity(m):
    if not m or m["issue"] in ("仅进位","未测"):
        return None
    weight={"未见异常":0,"未超上界":0,"孤立标点":1,"超宽":2,"超出上界":2,"截行":3}[m["issue"]]
    if weight==3:
        return weight,len(m["lines"])-m["line_limit"]
    if weight==2:
        return weight,-m["gap"]
    return weight,len(m.get("tail_lines",[])) if weight else 0


def assess(record):
    ms=record["metrics"]
    bound=record["evidence"]=="bound"
    for p in PROFILES:
        m=ms.get(p)
        if m is not None:
            m["issue"]=metric(m,bound)
        else:
            ms[p]=None
    en,orig,base,enhanced=(severity(ms[p]) for p in PROFILES)
    if not base:
        origin="仅进位" if ms["base"] and ms["base"]["issue"]=="仅进位" else "未测"
    elif not orig:
        origin="归因待定" if base[0] else "未见异常"
    elif base[0] and not orig[0]:
        origin="精校新增"
    elif not base[0] and orig[0]:
        origin="精校消除"
    elif base[0]:
        origin="精校加重" if base>orig else "精校减轻" if base<orig else "原版已有"
    else:
        origin="仅英文风险" if en and en[0] else "未见异常"
    if base and enhanced:
        if enhanced[0]:
            change="增强仍有风险" if base[0] else "增强新增"
        else:
            change="增强消除" if base[0] else "未见异常"
    else:
        change="仅进位" if origin=="仅进位" else "未测"
    if bound:
        origin={"精校消除":"精校后未超上界","未见异常":"未超上界"}.get(origin,origin)
        change={"增强消除":"增强后未超上界","未见异常":"未超上界"}.get(change,change)
    record.update(origin=origin,change=change)


def signs(r):
    marks={r["origin"],r["change"]}
    if r["evidence"] in ("model","bound","probe"):
        marks.add(CAPTIONS[r["evidence"]])
    if r.get("conditional"):
        marks.add("条件模型")
    if r.get("candidate"):
        marks.add("仅候选")
    for p in PROFILES:
        m=r["metrics"].get(p)
        if m and m["issue"] in ISSUES:
            marks.add(m["issue"])
    if marks & ISSUES:
        marks.difference_update(("未见异常","未超上界"))
    return marks


def alert(r,profile=None):
    return any((r["metrics"].get(p) or {}).get("issue") in ISSUES for p in ([profile] if profile else PROFILES))


def priority(r):
    if r["change"]=="增强新增":
        risk=0
    elif r["origin"] in ("精校新增","精校加重") and alert(r,"enhanced"):
        risk=1
    elif alert(r,"enhanced"):
        risk=2
    elif alert(r,"base"):
        risk=3
    elif alert(r):
        risk=4
    else:
        risk=5
    return (risk,RANK[r["evidence"]],min((m["gap"] for m in r["metrics"].values()
            if m and m.get("gap") is not None),default=0))


def prepare(env,records):
    """Assign stable IDs. Shared clauses point to a single record, not duplicate events."""
    for r in records:
        require(r["evidence"] in RANK and r["source"] and r["state"] and r["scale"] in SCALES,"证据不完整")
        r["paths"]=paths(env,r)
        r["path"]=r["paths"][0]
        require(all(p in env.rows for p in r["paths"]),"引用了未知分支 "+r["path"])
        if r.get("case_id"):
            sample=env.cases[r["case_id"]-1]
            require(sample["id"]==r["case_id"] and sample["path"] in r["paths"],
                    "参数样本归属错误 "+str((r["case_id"],r["paths"])))
        if r.get("candidate") or r["evidence"]=="probe":
            require(all(m is None or m.get("limit") is None for m in r["metrics"].values()),
                    "候选或探针不能作为净宽证据")
        assess(r)
    order={p:i for i,p in enumerate(env.rows)}
    records.sort(key=lambda r:(order[r["path"]],SCALES.index(r["scale"]),priority(r),r["control"],
                  r["state"],r["source"],r.get("case_id") or 0))
    for i,r in enumerate(records):
        r["id"]=i


def risk_stats(records):
    """Sets overlap across conditions; report both position and branch cardinalities."""
    def counts(seq):
        n=0
        positions=set()
        leaves=set()
        keys=set()
        for rec in seq:
            n+=1
            for p in rec["paths"]:
                positions.add((p,rec["control"]))
                leaves.add(p)
                keys.add(p.partition("/")[0])
        return dict(records=n,positions=len(positions),branches=len(leaves),keys=len(keys))
    flagged=[r for r in records if alert(r)]
    by_profile={}
    for profile in PROFILES:
        sub=[r for r in flagged if alert(r,profile)]
        by_profile[profile]={"any":counts(sub)}
        for flag in sorted(ISSUES):
            by_profile[profile][flag]=counts(r for r in sub if r["metrics"][profile]["issue"]==flag)
    return dict(total=counts(flagged),profiles=by_profile,
        origin={flag:counts(r for r in flagged if r["origin"]==flag) for flag in sorted({r["origin"] for r in flagged})},
        change={flag:counts(r for r in flagged if r["change"]==flag) for flag in sorted({r["change"] for r in flagged})},
        new_or_worse=counts(r for r in flagged if r["origin"] in ("精校新增","精校加重")),
        still_new_or_worse=counts(r for r in flagged if r["origin"] in ("精校新增","精校加重") and alert(r,"enhanced")))


def coverage(env,records):
    confirmed=defaultdict(set)
    possible=defaultdict(set)
    for b in env.bindings:
        (confirmed if b["confidence"]=="确认" else possible)[b["key"]].add(b["control"])
    by_path=defaultdict(list)
    for r in records:
        for path in r["paths"]:
            k=env.rows[path]["key"]
            require(r["control"] in (possible[k] if r.get("candidate") else confirmed[k]),
                    "记录越出绑定 "+str((path,r["control"])))
            by_path[path].append(r["id"])
    rows=[]
    ledger=[]
    for path,entry in env.rows.items():
        key=entry["key"]
        ids=by_path[path]
        links=sorted(confirmed[key])
        candidates=sorted(possible[key]-confirmed[key])
        item={k:entry[k] for k in ("key","branch","text","en","official","module","state","reason")}
        item.update(path=path,n=int(entry["n"]) if entry["n"] else None,controls=links,candidates=candidates,
                    ids=ids,flags={},scope={})
        for scale in SCALES:
            marks=set()
            groups=defaultdict(list)
            for i in ids:
                r=records[i]
                if r["scale"]==scale:
                    marks.update(signs(r))
                    groups[r["control"]].append(r)
            ranks=[]
            for cid in links+candidates:
                bundle=groups[cid]
                seen=[r for r in bundle if (r["metrics"].get("base") or {}).get("used") is not None]
                best=min((RANK[r["evidence"]] for r in seen),default=5)
                level=list(RANK)[best] if best<5 else "none"
                if cid in candidates:
                    level="candidate"
                else:
                    ranks.append(best)
                if scale==150:
                    ledger.append((path,entry["n"],cid,"候选" if cid in candidates else "确认",
                        CAPTIONS[level],len(bundle),sum(alert(r,"base") for r in bundle),
                        sum(alert(r,"enhanced") for r in bundle)))
            best=min(ranks,default=5)
            level=list(RANK)[best] if best<5 else ("candidate" if not links and candidates else "none")
            if not marks:
                marks.add("未测")
            if level=="candidate":
                marks.add("仅候选")
            if marks & ISSUES:
                marks.difference_update(("未见异常","未超上界"))
            item["flags"][str(scale)]=sorted(marks)
            item["scope"][str(scale)]=CAPTIONS[level]
        rows.append(item)
    require(len(rows)==16851 and sum(x[3]=="确认" for x in ledger)==38921,"第一阶段登记范围不完整")
    return rows,ledger
