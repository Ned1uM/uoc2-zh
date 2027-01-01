"""Inspect cross-module collisions in both directions before and after T5. Do not modify any key by spelling alone."""
from collections import defaultdict,Counter
import re
from cross_inputs import D,Corpus,table,require,run,sheet,js

# The first ID of each normalized English cluster identifies the entire group.
NOTES={
 201:"同一段教程战役开场。两个完整形势框采用同文，保留各自末尾换行。",
 443:"同为阿登和法国战役副题的起止年份。按四个已有跨年副题的省写终年格式统一。",
 570:"#570 与 #571 分行组成炮火准备。#8116 为作战栏的火炮类别。",
 576:"卡牌、配属、命令、部队同指 LRDG。另联查 #15983 下属中队。",
 1676:"地点与以该城为名的战斗。关名保留“之战”。",
 1807:"城市与行动代号分开。#7283 保留“行动”，对照 #7516。",
 2385:"库班的聚落与顿巴斯的城市分开，不因英文同形覆盖。",
 3388:"兵种、装备特性与地形修正分别是滑雪兵和滑雪能力。",
 3637:"组织、国别与作战部队的所指不同。自由法国与自由法军分用。",
 3679:"战区方向为西线，苏军的具体建制为西方方面军。",
 3793:"类别用工兵，特定美军单位在实体名称中保留国别和完整建制。",
 3829:"国家与语言选择的含义不同。德国和德语分用。",
 3831:"分支是否启用与配属兵力是否可战是两个开关，保护样本不改。",
 4325:"非洲军完整名与司令部极简识别码各有字段。",
 4327:"顿河地名、司令部名称和极简码 DON 分开。",
 4409:"OKH 是极简识别码，正文使用德国陆军总司令部。",
 4449:"已有国别上下文的紧凑名称与独立详情名称不同，确认样本不扩写。",
 4529:"同一部队的‘英军’和‘英国’作定语。后者与同场第13军的白字用法成对，不只改一边。",
 4900:"中东司令部的极简码 MEC 与命令中的名称分用，名册并不证明该极简键已用于当前关卡。",
 4983:"浮字描述受事遭突破，预览栏标注突破结果。",
 5001:"已定位的行动、战斗修正和浮字为坚守阵地。两条裸键未找到实际出口，保留未证状态。",
 5192:"低值档位与大写军名缩写 LOW 无关，忽略大小写会误并。",
 5658:"第六个独立教程的通用目标名称与击杀模型一致，计分前缀另记。",
 5880:"卡塞林隘口地理目标和战役关名有不同后缀。",
 6116:"卡西诺山地点与关名分开。",
 6293:"战俘、目标计数与俘获失散官兵所得分值按具体栏位区分。",
 6412:"目标标题为行动名，里程碑提示另有胜利及目标条件。",
 8051:"坚守阵地的行动与未定位的裸键不可直接等同。",
 8077:"战斗动作和预览均为攻击，编辑器的命令是进攻并夺回目标。",
 8080:"装甲修正与装甲装备类型分开。"
}

DISTINCT={
 "阿瓦士":"伊朗 Ahvaz 与东非 Awash 分属不同地区。东非同格三键单独处理。",
 "贝雅":"北非 Bédja 和葡萄牙 Beja 分属不同地图。",
 "卢加":"苏联 Luga 与马耳他 Luqa 各用所属地图和目标引用。",
 "佩奇":"匈牙利 Pécs 与巴尔干地区 Peć 是不同实体。",
 "萨尔堡":"阿登的 Saarburg 与法国 Sarrebourg 有不同图元。",
 "维滕贝格":"Wittenberg 与 Wittenberge 分处不同格。保留 #2691 的独立疑问。",
 "赫尔":"英格兰地名 Hull 与将领姓氏 Hell 各有来源。",
 "勃兰登堡":"地理名称与包含专名的军队、编组分开。",
 "西线":"战线方位、战区与含方位的部队名各有入口。",
 "东线":"战线方位、战区与含方位的部队名各有入口。",
 "第4军":"德军与芬军有相同军级番号。按国家、战役和兵种栏区分。",
 "第15旅":"跨国部队仅有番号相同，保留各自国别与兵种显示。",
 "低":"档位文字与部队缩写不互换。",
 "第101空降师":"卡牌与部队的字面名称一致，部队入口仍待证。",
 "沙隆":"按地图坐标核对目标，#1144 索恩河畔沙隆另用限定名。",
 "消灭单位":"目标、编辑器模型及说明中的同一动作，保留三条独立键。",
 "远程沙漠大队":"同一组织的不同拼法。卡牌、分队和部队保留各自入口。"
}


def norm(t):
    return " ".join(t.casefold().split())


def group(c,left,right,scope):
    bucket=defaultdict(list)
    for n in c.eng:
        bucket[norm(left[n])].append(n)
    return {k:sorted(v) for k,v in bucket.items() if k and len({norm(right[n]) for n in v})>1
            and (not scope or len({c.meta[n]["module"] for n in v})>1)}


def display(v):
    return " ".join(v.split())


def inspect(c,after):
    out=[]
    flags={}
    for direction in ("同英异中","同中异英"):
        key,values=(c.eng,c.draft) if direction=="同英异中" else (c.draft,c.eng)
        final_key,final_values=(c.eng,after) if direction=="同英异中" else (after,c.eng)
        start=group(c,key,values,True)
        end=group(c,final_key,final_values,True)
        flags[direction]=dict(start=len(start),after=len(end),cleared=len(set(start)-end.keys()),
            new=len(set(end)-start.keys()),changed_members=sum(start[k]!=end[k] for k in start.keys() & end.keys()))
        for name in sorted(set(start)|set(end)):
            ids=sorted(set(start.get(name,[]))|set(end.get(name,[])))
            modules=sorted({c.meta[n]["module"] for n in ids})
            status="已对齐" if name not in end else "新增同译" if name not in start else (
                   "成员变化" if start[name]!=end[name] else "分用或沿用")
            if direction=="同英异中":
                why=NOTES[ids[0]]
            elif name in DISTINCT:
                why=DISTINCT[name]
            elif all(c.meta[n]["group"]=="T3" for n in ids):
                why="地图、目标或关名同译。原拼写各自保留。位置关系见 T3 坐标表，不以同译认定同一地点。"
            elif any(c.meta[n]["module"] in ("units","hqs") for n in ids):
                why="逐项保留军队、机关或目标对部队的引用。通过 D1 的同场异键对照另查实际重名。"
            elif any(c.meta[n]["group"]=="T1" for n in ids):
                why="标签、说明或不同词形使用同一中文字面值。各用自己的参数、入口及操作对象。"
            else:
                why="同译未引入新的操作含义，保留原键和原调用位置。"
            out.append(dict(direction=direction,match=name,before_ids=" ".join(map(str,start.get(name,[]))),
               after_ids=" ".join(map(str,end.get(name,[]))),status=status,modules=" ".join(modules),
               en=" / ".join(f"{n} {display(c.eng[n])}" for n in ids),
               before=" / ".join(f"{n} {display(c.draft[n])}" for n in ids),
               after=" / ".join(f"{n} {display(after[n])}" for n in ids),reason=why))
    # Long identical orders are easy to merge accidentally even within one module.
    long=[v for name,v in group(c,c.eng,c.draft,False).items() if len(name)>44]
    require(sorted(long)==[[201,7530],[8800,8814]],"同文长段有变化")
    require(norm(after[201])==norm(after[7530]) and after[201].endswith("\n") and
            not after[7530].endswith("\n"),"教程战役开场")
    require("虚弱" not in after[8800] and "虚弱" in after[8814],"后卫与坚守提前取消条件不能合并")
    require(after[819]=="阿瓦士" and {after[n] for n in (903,5445,5446)}=={"阿瓦什"},"东非三键")
    require({(int(r["objective"]),r["scenes"]) for r in table(D.parent/"t3/map-objectives.csv")
             if r["city"]=="903"}=={(5445,"emergenza_a"),(5446,"ethiopian_blitz")},"同格目标")
    flags["same_english_long_texts"]=[dict(ids=g,same_after=len({norm(after[n]) for n in g})==1) for g in sorted(long)]
    return {"collisions.csv":sheet(out),"collisions.json":js(flags)}


def build():
    c=Corpus()
    return inspect(c,c.stage5()[0])


if __name__=="__main__":
    run(build)
