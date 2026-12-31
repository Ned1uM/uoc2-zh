"""Offline reading page for the three T4 reports and returned T1 narrative descriptions."""
from collections import defaultdict,Counter
from pathlib import Path
import argparse,json,re,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import require,read,table,outputs


def view():
    page=(D.parent/"t1/review.template.html").read_text(encoding="utf8")
    main=table(D/"decisions.csv")
    desc=table(D/"milestones/decisions.csv")
    info=defaultdict(list)
    holds=defaultdict(list)
    for n,text in {
        117:"战役归属已核实。原文近 90% 的统计范围未核实，不用异期数据替代。详见报告。",
        115:"改用意方同期驻苏人数作为分母。数字口径有变化，采用前须一并审阅依据。",
        626:"程序把英文全文送去查词，离线调用仍得到英文。改动正常词键无法修复这处显示。",
        433:"卡面只取得几何上界，尚无真实文字净宽。",
        7671:"当前两条路线共用本键，韦尔博蒙变体另有无引用的 #7672。",
        7672:"仅见专用文本，现有变体实际引用 #7671，保留冲突。",
        7799:"3 月 6 日可订正。原文 20 辆虎式尚缺同口径证据，省略该数字是待裁定的备选。",
        7917:"两条路线的预置运输机窗口不同，目标截止还受难度影响。详见下方依据。"
    }.items():
        holds[str(n)].append(text)
    for x in table(D/"milestones/pairs.csv"):
        info[x["n"]].append("　".join([x["campaign"]+"/"+x["scenario"],x["scene_title"],
            "#"+x["title_id"]+" "+x["title"],"#"+x["trigger"]+" "+x["condition"]]))
        info[x["title_id"]].append("详情 #"+x["n"]+"　"+x["condition"])
    for x in table(D/"baku.csv"):
        if x["primary"]=="True":
            info["7917"].append(f'{x["variant"]} / {x["level"]}　两项目标时限 {x["deadline"]}　预置运输机可用回合 {x["active_own_phase"]}')
    for x in table(D/"layout/coverage.csv"):
        if x["scale"]=="150" and x["profile"]=="enhanced":
            info[x["n"]].append(f'UI 150%　{x["control"]}　{x["status"]}')
    for x in table(D/"layout/widths.csv"):
        if x["scale"]=="150" and x["profile"]=="enhanced" and int(x["added_lines"] or 0)>0:
            holds[x["n"]].append("UI 150%　"+x["control"]+" 比工作稿多 "+x["added_lines"]+" 行。请留意可见高度。")
    data=[]
    for r in main+desc:
        n=r["n"]
        x={k:r[k] for k in ("n","k","batch","working_line","decision","priority","focus","reason","evidence","text")}
        x.update(module=r["batch"],before=r["working"].replace("␠"," "),en=r["english"].replace("␠"," "),followup=r["method"],
                 layout="\n".join(dict.fromkeys(info[n])),hold="\n".join(dict.fromkeys(holds[n])))
        data.append(x)
    require(len(data)==1381 and len(set(x["n"] for x in data))==len(data),"页面范围")
    groups=[["巴库空降","7916 7917"],["派普与韦尔博蒙","7671 7672 9177"],["小土星和顿河","43 115 116 117 7818 7822 9013"],
            ["罗马入城","370 371 8901 8903"],["同镜头字幕","595 596 607 608 624 626 628"],
            ["卡牌","432 433"],["题名与详情","316 322 334 374 8925 9019 9043 9061"],
            ["需留意统计口径","115 117 7799 9115"],["仅看调整过的数字"," ".join(r["n"] for r in table(D/"numbers.csv"))]]
    page=page.replace("游戏机制与操作","战史、关卡简报与字幕").replace("精校　·　T1","精校　·　T4")
    page=page.replace("证据限于本地资料与离线验证。","共 1,246 条本组记录与 135 条里程碑详情。未实机。")
    page=page.replace("“沿用”指已有依据的短标签。待补证和暂缓不计通过。","“沿用”指在本轮核对过当前词值、关卡及已有语义证据的原判。待补证不计通过。")
    page=page.replace(',"暂缓"','').replace('建议表</a>','本组建议</a>　·　<a href="linked.csv">里程碑建议</a>')
    page=page.replace("P1 影响判断","P1 机制或史实")
    page=re.sub(r"const modules=.*?;",'const modules={army:"部队沿革与将领",dispatch:"关卡形势与命令",story:"战役与字幕",milestones:"里程碑详情"};',page)
    page=page.replace('r.batch==="milestones"?"里程碑":modules[r.module]','modules[r.module]')
    page=re.sub(r"for\(const \[label,q\] of .*?\)\$\(",lambda m:"for(const [label,q] of "+json.dumps(groups,ensure_ascii=False)+")$(",page)
    page=page.replace('r.en,r.reason','r.en,r.layout,r.hold,r.reason')
    data_json=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c")
    require(json.loads(data_json)==data and page.count("__ROWS__")==1,"页面生成")
    return {"review.html":page.replace("__ROWS__",data_json).encode()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    outputs(D,view(),p.parse_args().record)
