"""原始详情窗、面板标题和战斗信息。只在文字路径与边界均有证据时给出净宽。"""
from collections import Counter, defaultdict
import struct
import sys
from types import FunctionType, SimpleNamespace as NS

from p3_shared import PROFILES, SCALES, LANG, STUDY, require, pinned, probe
from p2_special import D3, Face
from p2_unit import DRAW

CONDITION_IMG="3aa047c08d5f7ecff01327f7e5e4de5a8c53f39dd5acc9b311866671cf4119f3"
COMBAT="sheet:combat#"
COMBAT_MODULES={
    "lib/uoc2/state/game/combat.pyc":"732610916d66bf468b484783284e3683e8d135a804a0be5f179db6f0050eea84",
    "lib/uoc2/common/sheets/combat_sheet.pyc":"5ff51d1cc952bdfcfe841c671fd437bff861e930048692046dbad9c63cfbafab",
}
# The frozen input is kept as originally published. Standard attacker shifts are positive,
# and elastic defense reverses the sign without swapping the two dictionaries of causes.
REVISED={13:("id_combat_sheet_attacker_loss_shift","+1","veteran","常规攻击，老兵修正 +1"),
         14:("id_combat_sheet_attacker_loss_shift_elastic_defense","-1","green",
             "弹性防御，交换前守方为新兵且装甲修正为 1，交换后取负")}
TRACED_HEADERS={f"sheet:{panel}#{field}_font" for panel in ("objective","score","legend")
                for field in ("title","subtitle")}


def split_function(env):
    tree=probe.read_code(pinned(env.game/"lib/tools/draw.pyc",DRAW))
    code,=[c for c in probe.codes(tree) if c.co_qualname=="split_text"]
    def extents(text,**spec):
        return env.extents(spec["file"],spec["px"],text)
    return FunctionType(code,{"__builtins__":{"list":list},"app":NS(scratch=NS(text_extents_no_css=extents))})


def headers(env,links):
    split=split_function(env)
    for cid in sorted(TRACED_HEADERS):
        title=cid.endswith("#title_font")
        for key,source in links[cid].items():
            for scale in SCALES:
                metrics={}
                for profile in PROFILES:
                    t=env.tr(key,profile)
                    if t is None:
                        continue
                    if not title and "legend#" in cid:
                        t=t.upper()
                    cfg=env.style(cid,scale,profile=="enhanced")
                    file,px=env.face(cid,scale,profile)
                    raw=env.measure(file,px,t)
                    limit=(250*scale//100-scale//100-cfg["anchor"][0])
                    lines=[t]
                    if title:
                        require(limit==cfg["width"],"标题边界与 E1 不符")
                        if raw>=cfg["threshold"]:
                            px=cfg["small_px"]
                            lines=split(t,{"file":file,"px":px},cfg["threshold"])
                    # Only two positions are emitted by the caller, even if split_text returned more.
                    widths=[env.measure(file,px,line) for line in lines]
                    metrics[profile]=dict(text=t,used=max(widths,default=0),limit=limit,px=px,
                        before=raw,threshold=cfg.get("threshold"),lines=lines,line_widths=widths,
                        line_limit=2 if title else None,clipped=bool(title and len(lines)>2))
                yield dict(control=cid,key=key,scale=scale,state="面板大标题" if title else "面板副标题",
                    source=source+" · lib/tools/draw.pyc:185-211",evidence="replay",metrics=metrics,
                    detail="达到对称阈值后换用小字号，按原始分词函数拆行。水平边界取实际左锚点到内框右沿。"
                    if title else "副标题单独绘制，图例副标题先转为大写。只比较横向进位。")


def headquarters(env,links):
    for name,digest in D3.items():
        pinned(STUDY/name,digest)
    paths=sys.path[:]
    try:
        sys.path.insert(0,str(STUDY/"d3"))
        import d3_layout
    finally:
        sys.path[:]=paths
    sizes={}
    records=[]
    try:
        for lang in ("en","base"):
            f=Face(env)
            f.file=env.face("hq_sheet#hq_name",150,lang)[0]
            # No language-specific stylesheet exists for this original window. Font substitution
            # still changes the natural width of /6 and therefore the remaining label allocation.
            for scale in SCALES:
                rect=d3_layout.layout(env.game,f,scale)
                sizes[lang,scale]=(f,rect)
        for name in ("hq_name","general_name"):
            cid="hq_sheet#"+name
            for k,source in links[cid].items():
                for scale in SCALES:
                    metrics={}
                    for p in PROFILES:
                        text=env.tr(k,p)
                        if not text:
                            continue
                        f,layout=sizes["en" if p=="en" else "base",scale]
                        file,px=env.face(cid,scale,p)
                        require((f.file,layout["font_px"][name])==(file,px),"详情标题字形配置漂移")
                        out=d3_layout.layout(env.game,f,scale,**{"title" if name=="hq_name" else "general":text})
                        limit=out["rects"][name][2]
                        if p!="en":
                            require(limit==env.controls[cid]["reference_rects"][str(scale)][2],"详情页几何漂移")
                        metrics[p]=dict(text=text,used=out["sprites"][name][2],limit=limit,px=px,
                            visible_px=out["visible"][name][2],paint_text=out["paint_text"][name])
                    records.append(dict(key=k,control=cid,scale=scale,source=source+" · d3_layout.layout",
                        evidence="replay",state="司令部详情 · 标题" if name=="hq_name" else "司令部详情 · 将领",
                        detail="同源布局与字体的文字精灵横向尺寸。透明边缘、字面像素、下沿和阴影另验。未启用 D3。",
                        metrics=metrics))
    finally:
        d3_layout._window.cache_clear()
        d3_layout._sprite.cache_clear()
    return records


def combat(env,links):
    for name,digest in COMBAT_MODULES.items():
        pinned(env.game/name,digest)
    img=env.game/"_packages/base/assets/surfaces/sheet/x_condition.png"
    badge=struct.unpack(">I",pinned(img,CONDITION_IMG)[16:20])[0]
    cases=defaultdict(list)
    for x in env.cases:
        if x["evidence"] in ("resource","model"):
            cases[x["key"]].append(x)
    for role in ("condition","info_font","title_font"):
        cid=COMBAT+role
        for key,src in links[cid].items():
            if env.rows.get(key,{}).get("params") and not cases[key]:
                continue
            for sample in cases[key] or [None]:
                if sample and sample["evidence"]=="unresolved":
                    continue
                revised=REVISED.get(sample["id"]) if sample else None
                if revised:
                    require(revised[0]==key and sample["args"]==["-1","老兵"],"战斗修订与冻结样本不符")
                for scale in SCALES:
                    metrics={}
                    for p in PROFILES:
                        if revised:
                            t=env.tr(key,p,revised[1],env.tr("id_combat_sheet_"+revised[2],p))
                        else:
                            t=(sample["translations"][LANG[p]]["result"] if sample else env.tr(key,p))
                        if t is None:
                            continue
                        cfg=env.style(cid,scale)
                        inner=250*scale//100-2*(scale//100)
                        x=cfg["anchor"][0]
                        used=env.pxwidth(cid,scale,p,t)
                        offset=(badge*scale//200+4) if role=="condition" else 0
                        if role=="title_font":
                            width=2*min(x,inner-x)
                            placement={}
                        else:
                            # Row.render uses the span for centering; it does not clip at either end.
                            span=cfg["width"]
                            require(span+2*x==inner,"居中跨度与内框几何不符")
                            width=inner
                            start=x+int((span-used-offset)/2)
                            placement=dict(alignment_span=span,group_start=start,group_end=start+used+offset)
                        metrics[p]=dict(text=t,used=used,limit=width-offset,row_width=width,
                                        reserved=offset,px=cfg["px"],**placement)
                    records=dict(key=key,control=cid,scale=scale,metrics=metrics,evidence="bound",
                        state=sample["state"] if sample else "战斗面板 · "+role,
                        source=src+" · lib/uoc2/common/sheets/combat_sheet.pyc:91,545–625 · tools/draw.pyc:312–370",
                        detail="居中跨度只用于对齐。上界按内框宽扣图标及间距，只对应选入前五条的情形。"
                        if role!="title_font" else "居中绘制，仅检查到左右内框的几何上限。")
                    if sample:
                        records.update(conditional=sample["evidence"]=="model",source=records["source"]+" · "+sample["source"])
                        if revised:
                            records.update(replaces_case=sample["id"],state=revised[3],args=[revised[1],env.tr(
                                "id_combat_sheet_"+revised[2],"base")],source=records["source"]+" · combat.pyc:474–475,520–523,864–878")
                        else:
                            records.update(case_id=sample["id"],args=sample["args"])
                    yield records


def collect(env):
    links=defaultdict(dict)
    for row in env.bindings:
        if row["confidence"]=="确认" and not row["condition"].startswith("嵌入"):
            links[row["control"]].setdefault(row["key"],row["source"])
    items=[*headers(env,links),*headquarters(env,links),*combat(env,links)]
    return items,dict(counts=Counter(x["control"] for x in items),badge_sha256=CONDITION_IMG,
                      hq_modules=D3,draw_sha256=DRAW,combat_modules=COMBAT_MODULES,combat_revisions=REVISED)
