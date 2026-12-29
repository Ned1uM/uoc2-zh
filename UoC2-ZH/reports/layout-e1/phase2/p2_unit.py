"""部队面板中经验、移动与补给同排占位。头衔与模型的墨迹交叠应另行处理。"""
from collections import Counter
from math import ceil
import struct
from types import FunctionType, SimpleNamespace as NS

from p2_shared import SCALES, pinned, probe, require, sha, yaml

DRAW="1bd5d4587f4a778d77d8f359ffa2c38ba1db4a4b9c5d5b69e0a38a66e4f8ecfe"
SHEET="lib/uoc2/common/sheets/unit_sheet.pyc:"
LEVELS=("green","regular","veteran","elite")


def operations(env):
    codes={c.co_qualname:c for c in probe.codes(probe.read_code(pinned(env.game/"lib/tools/draw.pyc",DRAW)))}
    def extent(text,**config):
        strike=config.get("text_decoration_line")=="line-through"
        return env.extents("assets/fonts/NotoSerifCJKsc-Bold.otf",config["font_size"],text,strike)
    safe=dict(__builtins__={"list":list},SimpleNamespace=NS,
              app=NS(scratch=NS(text_extents_no_css=extent)),scale_int=lambda n,f:int(n*f))
    return {name:FunctionType(codes["Row."+name],safe) for name in
            ("__init__","add_text","add_surface","add_spacing")}


def units(root):
    xp,supply={},{}
    for path in sorted(root.glob("*/data/*/*.usc/scenarios/*/units.yml")):
        for unit in yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader) or []:
            ref=path.relative_to(root).as_posix()+"#"+str(unit["id"])
            if "xp" in unit:
                xp.setdefault(unit["xp"],ref)
            if "supply" in unit:
                supply.setdefault(unit["supply"],ref)
    return xp,supply


def collect(env):
    root=env.game/"_packages"
    xp,supplies=units(root)
    config=yaml.safe_load((root/"base/config/ui/sheets/unit.yml").read_bytes())
    draw=operations(env)
    data={}
    def icon(name):
        if name not in data:
            file="base/assets/surfaces/sheet/"+name+".png"
            raw=(root/file).read_bytes()
            require(raw[:8]==b"\x89PNG\r\n\x1a\n" and raw[12:16]==b"IHDR","图像格式漂移 "+name)
            data[name]=dict(path=file,sha256=sha(raw),size=list(struct.unpack(">II",raw[16:24])))
        return data[name]["size"][0]
    # All faction-specific badges in this build have identical dimensions at the same level.
    for i in (2,3):
        require(len({icon(f"exp_{nation}_{i}") for nation in ("axis","allies","soviet","neutral")})==1,
                "经验图标须按阵营分别处理")
    out=[]
    for sheet in ("unit","enroute_unit"):
        for scale in SCALES:
            cid=f"sheet:{sheet}#exp_font"
            style=env.style(cid,scale)
            internal=style["scale_applied"]
            require(internal==(200 if sheet=="enroute_unit" else scale),"内部缩放变化")
            factor=internal/100
            gap=int(config["text_spacing"]*factor)
            width=style["width"]
            require(width==int(250*factor)-2*(int(factor)+int(config["waist"]*factor)),
                    "面板边框和行宽不一致")
            for font in ("exp_font","movement_value_font"):
                require(config[font]["font_family"]=="LiberationSerif" and config[font]["font_weight"]=="bold",
                        "部队状态栏字体变化")
            def evaluate(parts,state,line,ref="",model=False,kind=""):
                # parts use (root_key, display_value, font) for text; empty root = number.
                obj=NS()
                draw["__init__"](obj,None,(width,style["row_height"]),factor,"left","center",False)
                chips=[]
                for part in parts:
                    if part=="gap":
                        draw["add_spacing"](obj,gap)
                        chips.append(("","",str(gap)+"px","gap"))
                    elif isinstance(part,str):
                        tex=NS(get_width=lambda:icon(part))
                        draw["add_surface"](obj,tex,None,True,factor/2)
                        chips.append(("","",part,"icon"))
                    else:
                        key,text,field=part
                        draw["add_text"](obj,config[field],text,None,True,None)
                        chips.append((key,f"sheet:{sheet}#{field}",text,"text"))
                require(len(obj.ops)==len(chips),"绘制记录不完整")
                for i,(key,node,text,what) in enumerate(chips):
                    if not key:
                        continue
                    others=[(chip,op.w) for j,(chip,op) in enumerate(zip(chips,obj.ops)) if i!=j]
                    taken=ceil(sum(w for _,w in others))
                    out.append(dict(key=key,control=node,scale=scale,state=state,width=width-taken,
                        source=SHEET+line+" + lib/tools/draw.pyc:245-309"+(" + "+ref if ref else ""),
                        evidence="model" if model else "replay",row_width=width,reserved=taken,kind=kind,
                        scale_applied=internal,sample=text,icon_px=sum(w for c,w in others if c[3]=="icon"),
                        peers=[(c[2],w) for c,w in others],
                        detail="按同排各项实际顺序合计非目标项，最后才上取整。"
                        +("在途按内部 200% 绘制，外窗裁切另查。" if sheet=="enroute_unit" else "")))
            def text(key,field="exp_font"):
                return key,env.lookup(key),field
            for number in sorted(xp):
                level=number//100
                badge=["exp_0"] if level==0 else [] if level==1 else ["exp_axis_"+str(level)]
                evaluate([text("id_sheet_experience"),"gap",("",str(number),"exp_font"),*badge,
                          text("id_sheet_xp_"+LEVELS[level])],f"经验 {number} · {LEVELS[level]}","282-301",
                         xp[number],kind="experience")
            for supply in range(3):
                key="idp_sheet_out_of_supply_n_turns"
                evaluate([(key,env.lookup(key,3-supply),"exp_font"),"supply_"+str(supply)],
                         f"补给 {supply}/3","346-355",supplies.get(supply,""),supply not in supplies,"supply")
            for name in ("supply_dump","oversupply"):
                key="idp_sheet_extra_supplies_n_turns"
                evaluate([(key,env.lookup(key,1),"exp_font"),"gap",name],name+" · 额外 1 回合","361-371",
                         model=True,kind="supply")
            for move in ("infantry","mobile","cavalry","mountain"):
                key="id_sheet_movement_"+move
                evaluate([text("id_sheet_movement"),"gap",text(key)],"当前移动方式 · "+move,
                         "309-339",kind="movement")
                for token in ("motor_pool","lci","para_plane"):
                    # Preserve only configurations of the original branch. Icons need not be reachable for every type.
                    if token=="motor_pool":
                        parts=[text(key,"movement_value_font"),"gap","movement_motor_pool"]
                    else:
                        parts=[text(key,"movement_value_font"),"gap","movement_"+token]
                    evaluate([text("id_sheet_movement"),"gap",*parts],move+" · "+token+" 条件占位",
                             "309-339",model=True,kind="movement")
    return out,dict(samples_by_category=Counter(r["kind"] for r in out),images=data,draw= DRAW,
                    xp_in_base_scenarios=sorted(xp),initial_supplies=sorted(supplies),
                    source="lib/uoc2/state/entities/unit.pyc:131,337 · unit_sheet.pyc:45,50-55,64,136,184-186,282-375",
                    notes="按配置与基础场景实值构造各行，图标按原图宽和内部缩放计算。经验等级由 XP 整除 100 取得。"
                          "同一内部资源用于普通与在途面板，条件样本不保证出场或行动可达。")
