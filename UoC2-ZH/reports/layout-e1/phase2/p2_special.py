"""司令部标题列的动态约束与按内容扩展的通知。只读正式样式，不加载 D3 试装包。"""
from collections import Counter, defaultdict
import ctypes as ct
from pathlib import Path
import sys

from p2_shared import STUDY, SCALES, pinned, require
from e1_inputs import BASE

D3 = {"d3/d3_layout.py":"f4a4de6e8d535b9c18b28ddd7d9945d7364f38f541c26ccc0992cd8acc06a503",
      "d3/d3_css.py":"16e1bc219ff9de778647c3ba38bc5dbcee45f35b3f5f9605efe68a3bfade9116",
      "d3/d3_cp.py":"0e6b173258a01a9fd72601135e99c618ab961726f00508d35d075e46ec70e4ab"}


class Face:
    """D3 原布局适配器要求宋体粗体。由共享运行环境提供同一个字体句柄。"""
    def __init__(self,env):
        self.env=env
        self.file=env.controls["hq_sheet#hq_name"]["font_file"]
        require(self.file==env.controls["hq_sheet#general_name"]["font_file"]=="assets/fonts/NotoSerifCJKsc-Bold.otf",
                "司令部字族变化")

    def glyph_metrics(self,char,px):
        r=self.env.raster
        x,advance=ct.c_int(),ct.c_int()
        require(ord(char)<=65535 and r.ttf.TTF_GlyphMetrics(r.handle(self.file,px),ord(char),
                ct.byref(x),None,None,None,ct.byref(advance))==0,"字面左边距未知")
        return x.value,advance.value

    def size(self,text,px):
        return self.env.extents(self.file,px,text)


def headquarters(env):
    for name,digest in D3.items():
        pinned(STUDY/name,digest)
    original=sys.path[:]
    try:
        sys.path.insert(0,str(STUDY/"d3"))
        import d3_layout, d3_cp
        for mod in (d3_layout,d3_layout.d3_css,d3_cp):
            require(Path(mod.__file__).resolve().parent==STUDY/"d3","研究输入路径不符")
    finally:
        sys.path[:]=original
    face=Face(env)
    stats=d3_cp.verify(env.game,BASE)
    pairs=sorted({exp[:2] for _,exp in d3_cp._cases()})
    require(len(pairs)==55 and stats["source_rows"]==1468,"指挥点原始域漂移")
    records=[]
    stats.update(distinct_cp_pairs=len(pairs),adapter_pins=D3,by_scale={})
    for scale in SCALES:
        rects=set()
        maxima=Counter()
        for rem,total in pairs:
            rec=d3_layout.layout(env.game,face,scale,cp_remaining=rem,cp_total=total,title="中",general="")
            box=rec["rects"]
            rects.add(tuple(tuple(box[k]) for k in ("title_row","cp_remaining","cp_total","title_right","hq_name","general_name")))
            for field in ("cp_remaining","cp_total"):
                sprite=rec["sprites"][field]
                maxima[field]=max(maxima[field],sprite[2])
                require(sprite[0]>=box[field][0] and sprite[0]+sprite[2]<=box[field][0]+box[field][2],
                        "数字横向越界，须改为条件净宽")
        require(len(rects)==1,"标题列随数字状态移动")
        row,remaining,total,column,title,general=next(iter(rects))
        require(remaining[0]+remaining[2]<=total[0] and total[0]+total[2]<=column[0],
                "数字与标题列在水平方向相交")
        require(column[0]+column[2]<=row[0]+row[2] and title[0::2]==column[0::2]==general[0::2],"标题双行几何异常")
        stats["by_scale"][str(scale)]=dict(rects=box,largest_numeric_sprites=maxima)
        for label in ("hq_name","general_name"):
            cid="hq_sheet#"+label
            width=box[label][2]
            require(width==env.controls[cid]["reference_rects"][str(scale)][2],"与历史参考框宽不一致")
            records.append(dict(control=cid,scale=scale,evidence="replay",state="原版详情页 · 55 组指挥点显示",
                width=width,row_width=row[2],reserved=row[2]-width,cp_remaining=remaining[2],cp_total=total[2],
                spacing=row[2]-remaining[2]-total[2]-width,
                source="lib/uoc2/game_world/hq_ctrl.pyc:135-146 · d3_layout.layout / d3_cp.verify",
                detail="按当前中文样式回放。两列各自分配，数字变短不会把空位返还标题。仅计横向文字框。"))
    d3_layout._sprite.cache_clear()
    d3_layout._window.cache_clear()
    return records,stats


WORLD="lib/uoc2/game_world/ctrl.pyc:"
MESSAGE="message#text_content"
TRANSIENT="transient_message#text_content"
DING="transient_ding#text_content@positive"
# Some individual lookups are only fragments. Exercise a complete concatenation instead.
PREFIXES={"idp_n_stragglers_reorgd":"hq","id_stragglers_free_reorg":"hq",
          "idp_n_enemy_units_located":"hq","id_no_enemy_units_to_locate":"hq",
          "id_supply_dump_exhausted":"unit","id_oversupply_exhausted":"unit","idp_unit_delayed":"unit"}


def notifications(env,samples):
    from p2_window_native import Runtime,by_name,at_own_box
    runtime=Runtime(env)
    incoming=defaultdict(list)
    for item in samples:
        if item["evidence"]=="probe" or not item["path"]:
            continue
        chi=item["translations"]["text"]
        if chi["status"]=="ok":
            incoming[item["key"]].append((item["id"],item["state"],chi["result"],item["evidence"]))
    links={(b["key"],b["control"]):b for b in env.bindings
           if b["control"] in (MESSAGE,TRANSIENT,DING) and b["confidence"]=="确认"}
    prefixes={label:next(r["key"] for r in env.rows.values() if r["n"]==n)
              for label,n in (("hq","4197"),("unit","15397"))}
    records=[]
    for (key,cid),b in sorted(links.items()):
        if key.startswith("id_hq_branch_") and key!="id_hq_branch_recovered":
            continue
        if cid==TRANSIENT and key!="id_transient_message_reorg":
            continue
        if key in incoming:
            runs=incoming[key]
        elif key in env.rows and not env.rows[key]["params"]:
            runs=[(None,"固定消息",env.lookup(key),"resource")]
        else:
            continue
        stem=cid.partition("#")[0]
        css="transient_ding_positive" if cid==DING else stem
        for sid,state,text,origin in runs:
            prefix=prefixes.get(PREFIXES.get(key))
            if prefix:
                text=env.lookup(prefix)+": "+text
                origin="model"
            for scale in SCALES:
                record=runtime.template(stem)
                by_name(record,"text_content").raw["text"]=text
                trial=runtime.replay(stem,css,scale,record)
                rects={k:at_own_box(obj) for k,obj in trial.objects.items()}
                window=rects[stem+"#@root"][2]
                widget=rects[stem+"#text_content"]
                run=rects[stem+"#text_content/text"][2]
                glyphs=env.width(cid,scale,False,text)
                icon=rects.get("message#icon",[0,0,0,0])[2]
                require(glyphs==run and glyphs<=widget[2] and icon+run<=window,"通知组件尺寸无法闭合 "+key)
                records.append(dict(key=key,control=cid,scale=scale,state=state,source=b["source"],evidence="replay",
                    input_kind=origin,case_id=sid,sample=text,prefix_key=prefix,row_width=window,
                    icon=icon,allocated=widget[2],run_px=glyphs,width=None,reserved=None,behavior="intrinsic",
                    detail="按内容扩展。给出本次分配与图标宽，屏幕空间和最终裁切未知。"
                    +("前缀引用实际名称构造，不代表发生过该战局。" if prefix else "")))
    return records,dict(keys=len({r["key"] for r in records}),cases=len(records)//3,layouts=len(records),
                        controls=sorted({r["control"] for r in records}),no_fixed_limit=True)
