"""Join the remaining confirmed or tentative E1 positions without inventing a width."""
from collections import Counter, defaultdict
from math import ceil
from p3_shared import PROFILES, SCALES, LANG, require
import p3_templates


def path_of(env,key):
    if key in env.rows:
        return key
    require(key+"/default" in env.rows,"未知复数键 "+key)
    return key+"/default"


def paths(env,record):
    keys=record.get("keys") or [record["key"]]
    return list(dict.fromkeys(record.get("path") if k==record["key"] and record.get("path")
                              else path_of(env,k) for k in keys))


def single(env,ctrl,key,scale,profile,text,frames,allow):
    c=env.controls[ctrl]
    cid=ctrl
    extra={}
    if ctrl.startswith("selector:hq#"):
        cid="selector:hq#"+("large_font" if len(text)<=2 else "small_font")
        text=text[:3]
        extra["selected"]=cid
    elif ctrl in ("map:hq#name","map:hq#general"):
        text=text[:15 if ctrl=="map:hq#name" else 25]
    file,px=env.face(cid,scale,profile)
    if not file:
        return None
    if ctrl.startswith("map:city#"):
        # Lower zoom bound from the game's billboard property, independent of desktop UI scale.
        box=c["billboard"]
        px=ceil(c["size"]*ceil(box["inner_h"]*box["min_total_h"]/box["total_h"])/box["inner_h"])
        extra["basis"]="地图标签最小高度样本，不代表当前镜头"
    elif ctrl.startswith("map:") and not px:
        px=c["size"]
        extra["basis"]="地图设计字号参考，镜头和贴图缩放未知"
    if not px or not text:
        return None
    limit=None
    rows=text.replace("\r\n","\n").replace("\r","\n").split("\n")
    if ctrl.startswith("card:"):
        if c.get("wrap")=="split_//":
            rows=text.split("//")
        # A centered run cannot have more room than twice the distance to the closer edge.
        canvas=180*scale//100
        if ctrl.endswith("#cost"):
            slot="free_pos" if key=="id_card_free" else "persistent_pos"
            anchor=c["placement"][slot][0]*scale//100
            canvas=2*min(anchor,canvas-anchor)
        if allow:
            limit=canvas
        extra["basis"]="卡面边界上限，不含卡面内部美术和邻列"
    elif len(rows)==1 and allow:
        frame=frames.get((cid,scale,"en" if profile=="en" else "chi"))
        if frame:
            limit=frame["room"]
            extra.update(box=frame["parent"],window=frame["root"])
    if len(rows)>1:
        extra.update(lines=rows)
        if c["wrap"]=="split_//":
            extra.update(line_limit=2,clipped=len(rows)>2)
        else:
            limit=None
            extra["basis"]="单行路径内含换行，仅按原始分段测量"
    lengths=[env.measure(file,px,s,c.get("decoration")=="line-through") for s in rows]
    return dict(text=text,used=max(lengths),limit=limit,px=px,**extra)


def entries(env,path,cid,groups,notices):
    row=env.rows[path]
    key=row["key"]
    if (path,cid) in notices:
        for trace in notices[path,cid]:
            sid=trace.get("case_id")
            item=env.cases[sid-1] if sid else None
            values={}
            for p in PROFILES:
                v=item["translations"][LANG[p]]["result"] if item else env.tr(key,p)
                if trace.get("prefix_key"):
                    prefix=env.tr(trace["prefix_key"],p)
                    v=prefix+": "+v if prefix and v else None
                values[p]=v
            require(values["base"]==trace["sample"],"组合消息重算不符 "+key)
            yield values,item,trace["state"]+" · 整段消息"
        return
    if row["params"]:
        for item in groups.get(path,[]):
            if item["evidence"]=="probe" and item["types"][0]!="str":
                continue
            lookup={p:item["translations"][LANG[p]]["result"] for p in PROFILES}
            yield lookup,item,item["state"]
    else:
        yield {p:env.tr(key,p) for p in PROFILES},None,"原文进位"


def collect(env,done):
    """Every (leaf, control) gets a disposition, including partial bindings and unknowns."""
    bound=defaultdict(dict)
    for item in env.bindings:
        key,cid=item["key"],item["control"]
        if cid not in bound[key] or (bound[key][cid]["confidence"]!="确认" and item["confidence"]=="确认"):
            bound[key][cid]=item
    groups=defaultdict(list)
    notices=defaultdict(list)
    for item in env.cases:
        if item["path"]:
            groups[item["path"]].append(item)
    for row in env.layouts:
        if row["group"]=="notifications" and row["scale"]==150:
            sid=row.get("case_id")
            path=env.cases[sid-1]["path"] if sid else path_of(env,row["key"])
            require(path in env.rows and env.rows[path]["key"]==row["key"],"通知参数与词典分支不符")
            notices[path,row["control"]].append(row)
    ids={cid for path,row in env.rows.items() for cid,b in bound[row["key"]].items()
         if b["confidence"]=="确认" and (path,cid,150) not in done}
    frames,stats=p3_templates.collect(env,ids)
    rows=[]
    gaps=Counter()
    for path,row in env.rows.items():
        key=row["key"]
        for cid,b in sorted(bound.get(key,{}).items()):
            scales=[z for z in SCALES if (path,cid,z) not in done]
            if not scales:
                continue
            candidate=b["confidence"]!="确认"
            fragment=(b["condition"].startswith("嵌入") or cid in ("message#text_content","transient_message#text_content",
                      "briefing#goodies","tooltip_theater#details_2_text") or "代入 " in b["condition"])
            if not env.controls[cid].get("font_file"):
                gaps["缺少可验证字体"]+=1
                continue
            examples=list(entries(env,path,cid,groups,notices))
            if not examples:
                gaps["未获得正确类型的参数"]+=1
                continue
            for values,case,state in examples:
                probe=case and case["evidence"]=="probe"
                for scale in scales:
                    allow=not (fragment or probe or candidate)
                    metrics={}
                    for p,v in values.items():
                        if v and not v.startswith("ERR:"):
                            m=single(env,cid,key,scale,p,v,frames,allow)
                            if m:
                                metrics[p]=m
                    if not metrics:
                        gaps["无可用显示串"]+=1
                        continue
                    limits=[v.get("limit") for v in metrics.values()]
                    if probe:
                        kind,detail="probe","数字字符串仅用于命中此形式。未确认这一分支在游戏中实际可达。"
                    elif candidate:
                        kind,detail="advance","第一阶段候选绑定，仅按假设位置的字体测量。"
                    elif all(x is None for x in limits):
                        kind,detail="advance","仅量当前文字或参数片段的进位，缺少固定净宽或完整同行依据。"
                    elif cid.startswith("card:"):
                        kind,detail="bound","卡面几何上限，未扣除美术内容。"
                    else:
                        kind,detail="model","原窗口模板用极短和极长输入独立回放，文字区分配相同。实际邻接内容可能改变分配。"
                    rec=dict(key=key,path=path,control=cid,scale=scale,state=state,evidence=kind,metrics=metrics,
                             source=b["source"],condition=b["condition"],detail=detail)
                    if case:
                        rec.update(case_id=case["id"],args=case["args"],source=case["source"]+" · "+rec["source"])
                    if candidate:
                        rec["candidate"]=True
                    rows.append(rec)
    return rows,dict(template=stats,gaps=gaps,by_type=Counter(x["evidence"] for x in rows))
