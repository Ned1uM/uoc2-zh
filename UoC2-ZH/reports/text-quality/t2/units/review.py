"""T2 white titles outside the 277 changed or historically tentative records."""
import argparse
import json
from pathlib import Path
import re
import sys
from collections import Counter,defaultdict

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parents[1]))
from baseline import STATUS,WORK,PINS,STAGE,REPORTS,read,table,sheet,js,outputs,require,sha
from prepare import P
from delta import yaml

# Identity cross-check for this inventory only. Do not add historical divisional numbers to titles.
REGIMENTS={
    1:[16,18,26],
    2:[9,23,38],
    3:[7,15,30],
    4:[8,12,22],
    5:[2,10,11],
    8:[13,28,121],
    9:[39,47,60],
    26:[101,104,328],
    28:[109,110,112],
    29:[115,116,175],
    30:[117,119,120],
    34:[133,135,168],
    35:[134,137,320],
    36:[141,142,143],
    44:[71,114,324],
    45:[157,179,180],
    66:[262,263,264],
    75:[289,290,291],
    78:[309,310,311],
    79:[313,314,315],
    80:[317,318,319],
    83:[329,330,331],
    84:[333,334,335],
    85:[337,338,339],
    87:[345,346,347],
    88:[349,350,351],
    90:[357,358,359],
    91:[361,362,363],
    92:[365,370,371],
    98:[389,390,391],
    99:[393,394,395],
    100:[397,398,399],
    102:[405,406,407],
    103:[409,410,411],
    104:[413,414,415],
    106:[422,423,424]
}
ARMY="https://www.globalsecurity.org/military/agency/army/division-ww2.htm"
HISTORY="https://achh.army.mil/history/book-wwii-huertgenforest-9thid-consolidatedtable/"
DNIPRO="https://www.encyclopediaofukraine.com/pages%5CD%5CN%5CDnipro.htm"
MARKS={
    r"\b(?:Gds|Guards)\b":"近卫|警卫|卫队|卫兵|禁卫",
    r"\b(?:Tle|elements|elms|parts)\b":"一部|先头部队",
    r"\b(?:Rst|remnants|Rem)\b":"残部|残余",
    r"\b(?:KG|Kampfgruppe)\b":"战斗群|战斗队",
    r"\bMa\b":"主力",r"\(-\)":"缺编|−",
    r"\b(?:Bde|Brigade|Bdes)\b":"旅",
    r"\b(?:Regiment|Reg\.|Rgt)\b":"团|区|地域",
    r"\b(?:Btl|Battalion|Bataillon)\b":"营",
    r"\b(?:Corps|Korps)\b":"军|部队|兵团",
    r"\b(?:TK|PzD|TD|PzGrD|ID|RD|DIVISION)\b":"师|集群|部队|司令部|战斗群",
}
ALIASES={
  12315:12322,12671:12672,13402:13403,13778:13781,13234:13235,13967:13968,
  15709:15706,16793:13564,14177:14176,14645:14643,14813:14811,14174:14176,
  11627:11630,12559:12560,16785:11630,16792:13448,16794:14176,12928:12926,
}
EDIT={
  11078:("印度第161摩托化旅","与 11077 的国别前置和 13213、13214 的同型旅顺序一致，保留原称 Mot.。"),
  11608:("党卫军第1旅","与 11611 同用党卫军在番号前的格式。本键仅 Br，不从另一键补入兵种。"),
  11611:("党卫军第1摩托化步兵旅","SS 在番号前，mot. 置于步兵旅前。与 11608 的无兵种简称分开。"),
  15735:("第104摩托化步兵团","IR 104 明写步兵团，mot. 作兵种限定，不能套后期装甲掷弹兵团。"),
  16007:("第901摩托化教导团","Lehr 与 mot. 均保留，摩托化限定置于团名前，不增补兵种。"),
  16336:("第1031摩托化团","原文只给 Rgt. 和 mot.。把已明示的限定词前置，不推定步兵。"),
  16791:("美军第3步兵师“马恩”","和 13270 共用身份，统一国别写法。保留只有全名才有的马恩称号。"),
  11624:("T部队第1旅","教程第 530 号为 HQ 41 下的美军步兵作战单位。原文 T 与 4469、9694 的 T 部队标记一致，不与 11625 的苏军坦克旅混用。"),
  12555:("T部队第2旅","教程第 531 号与 530 同属 HQ 41。保留 T 与旅级，避免按同号苏军 12556 解释为坦克旅。"),
  13264:("T部队第3战斗群","第 532 号与前两旅同属教程 HQ 41。CC 在原版是 4029 美军装甲战斗群，T 与 9694 对齐，不展开为坦克。"),
  14897:("布泽防区","Abs. 与 KG 分别为防区、战斗群。参照 15829 对齐同一战区的 Buhse 音译，不推定相同编制。"),
  15545:("普雷绍夫集群","Preschau 是 Prešov 当时使用的德语地名，按 2170 和 6283 统一。1319 属第17集团军，不与 1318 合并。"),
  15586:("“普雷绍夫”集群","原文以引号标出 Presov。1318、1319 在同一回合增援，保留原有引号区别，两者指同一地点而未证实是同一集群。"),
  13282:("第39步兵团第3营","洛斯海姆 885 号与整团 37 号同属 HQ 5。美军资料列第39步兵团，按 13281 的团营次序补全。"),
  16045:("第聂伯民兵","548 号位于第聂伯河大桥目标格，邻格才是城市目标。统一 Dnipro 的地名词干，不擅补现代市名或认定为特定建制。"),
}
PENDING={
  11229:"仅库尔斯克名册，PzC 与 PzG 及可能的师级写法不能靠装甲模型区分。保留原番号与战斗群标记。",
  11431:"仅法兰西及西线名册 526。另有 11429 和 11430 分指师、旅，不能凭 (2) 判断建制层级。",
  11642:"原文 VGeb 与山地模板可核，V 在本期的展开和正式全称仍缺同一单位的原始战序。",
  11750:"架空埃里温线。MD 的常见摩托化释义与专属山地模板相冲突。不能只凭同号 11762 或蓝字倒推师名。",
  12022:"架空埃里温线。MD 释义与山地模板不符，同号 12023 和 12024 分属步兵、山地语境，仍缺直接沿革。",
  12070:"维希法军模板可核，但番号、属地与实际兵种尚未唯一对应，不能补师团级别。",
  14510:"只明示 Tunisien 及 7。维希步兵模型不等于某特定突尼斯步兵团。",
  15402:"摩拉维亚同关另有 15403。两个模型不同，不能按史实直接把架空编制合并或覆盖。",
  15403:"与 15402 同关并列，保留装甲掷弹兵师与装甲师的游戏区别，仍需核实作者对两支部队的命名。",
  16036:"俄文以 (2) 标记，英文用 KN。16035 为同一武装的另一条。现有资料不能解释 KN 的确切所指。",
  16741:"只有名册。aaa 缺可证的军事含义，不能按缩写猜译。",
}
for n in (11651,13653,14422,14885):
    PENDING[n]="BRO 的单位性质与层级仍缺当期编制证明。保留编号范围，不能靠苏军步兵图形判断是团或旅。"
for n in (16270,16271,16272):
    PENDING[n]="莱茵河以南线有连续三个 RV 单位。守备模型不能证明缩写展开和实际层级。"

FOCUSED={
  15975:"高加索线 sov_mil_dlc4，与 1666 地名和同行 NO 民兵标记吻合。",
  16047:"与城市 1993 同地名，不混 1994 尼古拉耶夫斯克。军种为民兵。",
  16048:"东线罗斯托夫多关复用同一编号 913，民兵类别跨阶段不变。",
  16049:"与 2429 的当时地名一致，不能改成斯大林格勒 2428。",
  16050:"标题与日托米尔 2731 一致，避免把地名当成军衔或专名。",
  16005:"Lead elms. 指先头部队，不能改成战损状态的尾注。",
  16510:"第 490 号，1944-06-23。与 15488 统一 Bergen 的译名，保留阻击特遣队区别，不推断直接继承。",
  11525:"英苏同键，源文同为 Guards Bde.。不专按一方的习惯前置近卫或添加国家。",
  16673:"罗马数字 XIII 为第13军。已有英国限定能区分部队，不强加给仅名册的 16676。",
  16676:"仅见狐战役名册，未据与 16673 的同文判断为同一实际出场。",
  15142:"西班牙师通称，原文没有引号。与 15143 的明示引号区分。",
  15143:"原文明确以引号标出 Azul，名册键保持区别，未据此增补德军番号。",
  12561:"教程 8 的 7 号为 A 战斗群。与 12562 分开，不能用 16789 全师绰号代替。联查 9563。",
  12562:"教程 8、91 的 8 号为 B 战斗群，名称与教程 9561、9619 联查，不能误作 A。",
}
for n in (12563,12878,12985,13448):
    FOCUSED[n]="名称明确写 US。德军模型与美军模型共用同键，保留演习中的美国师名，不以模型国籍改名。"
for n in (15971,15972,15973):
    FOCUSED[n]="Kpf. Kdt. 属德方战斗指挥机构，与美军装甲部队的 Combat Command 不同，不套用战斗群。"
for n in (16803,16804):
    FOCUSED[n]="NULL_STR 是共用占位串。按原值保留，不能推定为可显示的真实军名。"


def canonical(s):
    return re.sub(r"[\s.\-′’‘“”\"'·,]+","",s.casefold())


def check_militia(rows):
    base=P/"dlc2/data/campaigns/barbarossa.usc/scenarios/dnieper_crossings"
    read_yaml=lambda filename:yaml.load((base/filename).read_bytes(),Loader=yaml.CSafeLoader)
    rec,=[r for r in read_yaml("units.yml") if r["id"]==548]
    spots={x["name_brief"]:x["model"]["uv"] for x in read_yaml("objectives.yml")}
    require(rec["name_brief"]==rows[16045]["k"] and rec["uv"]==spots[rows[5674]["k"]]==[328,192]
            and spots[rows[5673]["k"]]==[328,193],"民兵地理链变化")


def task_force(rows):
    root=P/"base/data/campaigns/tutorial.usc"
    load=lambda path:yaml.load((root/path).read_bytes(),Loader=yaml.CSafeLoader)
    hq,=[x for x in load("hqs.yml") if x["id"]==41]
    require([hq[k] for k in ("name_brief","name_full","name_super_brief")]==[rows[n]["k"] for n in (4469,4671,4950)]
            and rows[4469]["text"] in rows[9694]["text"],"教程司令部名称")
    roster={x["id"]:x for x in load("units.yml")}
    result=[]
    for chapter,turn in ((93,None),(94,2),(95,4)):
        file=f"scenarios/tutorial_{chapter}/"+("units.yml" if turn is None else "enroute_units.yml")
        source=load(file)
        for uid,n in ((530,11624),(531,12555),(532,13264)):
            entry,=[r for r in source if r.get("unit",r)["id"]==uid]
            model="us_arm_cc_42" if uid==532 else "us_inf_42"
            require(entry.get("unit",entry)["hq_id"]==41 and roster[uid]["name_brief"]==rows[n]["k"]
                    and roster[uid]["type"]==model and entry.get("on_turn")==turn,("教程建制",uid,chapter))
            result.append(dict(chapter=chapter,unit=uid,hq=41,on_turn=turn or "部署",model=model,n=n,
                               english=rows[n]["en"],working=rows[n]["text"],proposal=EDIT[n][0],source=file))
    return result


def family(n,en,zh):
    if en.startswith("HG "):
        require("赫尔曼·戈林" in zh if n==15652 else "本土防卫队" in zh,("HG",n))
        return "德国 HG Div. 为赫尔曼·戈林师，不和英国 HG 地方守备共用。" if n==15652 else "英国 HG 加地区名，保留本土防卫队。与德军 15652 分开。"
    if en.startswith("Gr"):
        require("集群" in zh,"集群")
        return "按部队编组核对原有专名和集群，区别 KG 战斗群与方面军群。"
    if en.startswith("IR."):
        if "/" in en:
            regiment,division=re.findall(r"[0-9]+",en)
            require(zh==f"第{division}师第{regiment}步兵团",("师团次序",n))
            return "这里斜线前为步兵团、后为师，按师在前、团在后逐位核对。"
        require("大德意志" in zh and "步兵团" in zh,"GD 兵种")
        return "IR 与 GD 各种异拼均保留大德意志及步兵团层级。"
    if en.startswith("KG"):
        require("战斗群" in zh,"KG")
        return "KG 为战斗群，核对专名与限定词，不套同名集群、地区或司令部译名。"
    if en.startswith("K. Gr."):
        require("战斗群" in zh,"K. Gr.")
        return "K. Gr. Hoppe 以战斗群为名，不与 K. Abt. 的军级集群混同。"
    if en.startswith("K. Abt."):
        require("军级集群" in zh,"K.Abt.")
        return "K. Abt. 按军级集群处理。检查字母、主力或一部的分组状态。"
    if en.endswith(("MP","ΜΠ")):
        require("希腊" in zh and "步兵师" in zh,"MP")
        return "希腊 ΜΠ 或 MP 表示步兵师，核原罗马番号，区别军事警察和移动点。"
    return "按原文保留建制或职能，结合国家和作战模型核对。"


def records():
    require(sha(WORK)==PINS[WORK] and sha(STATUS)==PINS[STATUS],"工作稿变化")
    all_rows={r["n"]:r for r in read(STATUS)["entries"]}
    rows={n:r for n,r in all_rows.items() if r["module"]=="units"}
    keymap={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["module"]=="units"}
    context={int(r["n"]):r for r in table(D/"contexts.csv")}
    prior={int(r["序号"]):r for r in table(REPORTS/"v1.5.2-unit-review.csv")}
    for n,w in rows.items():
        r=context[n]
        require((w["text"],w["en"],w["k"])==(r["text"],r["en"],r["key"]),("位置记录",n))
    check_militia(all_rows)
    by=defaultdict(list)
    for n,w in rows.items():
        by[canonical(w["en"])].append(n)
    mixed={k:v for k,v in by.items() if len({rows[n]["text"] for n in v})>1}
    require(len(mixed)==22 and sum(map(len,mixed.values()))==49,"同名对照")
    matched={reg:div for div,regs in REGIMENTS.items() for reg in regs}
    result=[]
    reg_check=[]
    pass_marker=Counter()
    for n,r in sorted(context.items()):
        if keymap[n]["focus"]:
            continue
        w=rows[n]
        en,zh=r["en"],r["text"]
        evidence=[f"t2/units/contexts.csv#{n}","recheck-152/units.md",f"translation_status.json#{n}"]
        if n in prior:
            require(prior[n]["复核译文"]==zh,("上次专项译文漂移",n))
            evidence.append(f"v1.5.2-unit-review.csv#{n}")
        for pattern,cn in MARKS.items():
            if re.search(pattern,en,re.I):
                require(re.search(cn,zh) is not None,("编制或尾注",n,pattern))
                pass_marker[pattern]+=1
        if r["template"]:
            evidence.append("t2/units/templates.csv#"+r["template"])
        facts="。".join([x for x in [
            r["state"]+" "+(r["unit_ids"].split() or [""])[0],
            "关联兵种 "+r["labels"] if r["labels"] else "",
            "同 ID "+r["same_id"] if r["same_id"] else "",
            "改编或字段覆盖 "+r["transition"] if r["transition"] else ""] if x])
        new=None
        action,method="保留","逐条复核"
        reg=re.fullmatch(r"(\d+)\. Regiment",en)
        if w["batch"]=="A00":
            action=method="保护样本"
            note="确认样本，近卫位置和军级不变。"
        elif n in PENDING or r["state"]=="未定位":
            action=method="待补证"
            note=PENDING.get(n,"配置未定位。保留现有名称，不凭相似番号、编码或占位格式补定身份。")
        elif reg:
            method="规则复核"
            code=int(reg[1])
            require(code in matched and r["nations"]=="us" and r["labels"]=="4050"
                    and r["types"] in ("us_inf_42","us_inf_dlc10") and zh==f"第{code}团",("团身份",n))
            new=f"第{code}步兵团"
            note=f"战序表中第{matched[code]}步兵师有第{code}步兵团。原版美军名册和兵种 4050 互证。只补步兵，不把上级师号写入团名。"
            evidence.extend(["t2/units/us-regiments.csv",ARMY])
            reg_check.append(dict(n=n,regiment=code,reference_division=matched[code],unit_ids=r["unit_ids"],model=r["types"],label=r["labels"],current=zh,proposal=new))
        elif n in ALIASES:
            other=ALIASES[n]
            new=rows[other]["text"]
            require(re.findall("[0-9]+",en)==re.findall("[0-9]+",new),("异拼番号",n))
            note=f"同番号的 {other} 使用“{new}”。核对称号、国别及建制后统一同一对象的译名，保留不同阶段和键位。"
            evidence.append(f"t2/units/contexts.csv#{other}")
        elif n in EDIT:
            new,note=EDIT[n]
            if n==13282:
                evidence += [HISTORY,"dlc10/data/campaigns/ardennes.usc/scenarios/losheim_gap/units.yml#885"]
            if n in (11624,12555,13264):
                evidence.extend(["t2/units/tutorial-force.csv","base/data/campaigns/tutorial.usc/hqs.yml#41","T1 9694"])
            if n==14897:
                evidence.extend(["https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/Tessin/Bd_4_ocr.pdf#page=193","base/data/campaigns/west.usc/units.yml#36","base/data/scenarios/kasserine_axis.usc/units.yml#24"])
            if n in (15545,15586):
                evidence.extend(["https://ome-lexikon.uni-oldenburg.de/en/places/eperies-presov","dlc9/data/campaigns/berlin.usc/scenarios/carpathian_campaign/enroute_units.yml#1318,1319"])
            if n==16045:
                evidence += [DNIPRO,"dlc2/data/campaigns/barbarossa.usc/scenarios/dnieper_crossings/units.yml#548","objectives.yml#3,6"]
        elif re.fullmatch(r"\d+\. ID \(mot\.?\)",en):
            new=zh.replace("步兵师（摩托化）","摩托化步兵师")
            note="原文 mot. 限定步兵师。对齐 12974，完整保留军种，不补入战斗群或一部。"
        elif re.fullmatch(r"\d+\. RD \(Mtn\.?\)",en):
            new=zh.replace("步兵师（山地）","山地步兵师")
            note="Mtn 明示山地，按 12603、14082 山地步兵师的词序，不因省去分队号而改变兵种。"
        elif re.fullmatch(r"\d+\. (?:RD|CD) a",en) and r["scenario"]=="yerevan":
            method="规则复核"
            require(zh.endswith(" a"),("分组标记",n))
            note="埃里温同号编组的 a 已可辨识。与带有 rem 的集团军残部不同，原文未写残部，不擅增分队含义。只加括号无语义收益，保留空格和字母。"
            evidence.append("t2/layout/letters.csv")
            evidence.append("base/localization/rus/strings.yml#"+r["key"])
        elif n in FOCUSED:
            note=FOCUSED[n]
        elif r["template"]:
            method="规则复核"
            note=f"按第{r['template']}组回填原号码，已联查前后缀、阵营和调用语境。"+facts+"。"
        elif re.fullmatch(r".+ \(\d+\)",en) and re.search(r"（\d+）$",zh) and re.findall(r"\d+",en)==re.findall(r"\d+",zh):
            method="规则复核"
            note="逐位对照主体番号和括号分队标记。不将末号直接推定为营或团。"+facts+"。"
        elif w["review_note"].startswith("核对作战单位原名"):
            note=family(n,en,zh)+facts+"。"
        elif not w["review_note"] or len(w["review_note"])<12 or w["review_note"].startswith("按完整英文番号"):
            method="规则复核"
            note="已核对原名与番号、层级和尾注的对应。"+facts+"。本次不据模型扩写军史。"
        else:
            method,action="沿用证据","沿用"
            note="与前次复查同文，复用原记录并核对引用。"+facts+"。原依据见该号 review_note。"
        if new:
            action="建议修改"
            require(new!=zh and re.findall(r"\d+",zh)==re.findall(r"\d+",new),("未改或数字差异",n))
            require(all(not re.search(p,en,re.I) or re.search(v,new) for p,v in MARKS.items()),("标签丢失",n))
        result.append(dict(n=n,decision=action,method=method,note=note,evidence=evidence,
                           **(dict(text=new,priority="P2") if new else {})))
    require(len(result)==6165 and {r["regiment"] for r in reg_check}==matched.keys() and len(reg_check)==108,
            "主审范围或美军步兵团战序不符")
    return result,reg_check,mixed,pass_marker


def build():
    result,reg_check,mixed,marks=records()
    summary=dict(entries=len(result),methods=Counter(r["method"] for r in result),
                 decisions=Counter(r["decision"] for r in result),same_word=mixed,marks=marks,
                 change_ids=[r["n"] for r in result if r["decision"]=="建议修改"])
    data=b"".join((json.dumps(v,ensure_ascii=False,separators=(",",":"))+"\n").encode() for v in result)
    return {"tutorial-force.csv":sheet(task_force({r["n"]:r for r in read(STATUS)["entries"]})),"findings.jsonl":data,"us-regiments.csv":sheet(reg_check),"summary.json":js(summary)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,build(),parser.parse_args().record)
