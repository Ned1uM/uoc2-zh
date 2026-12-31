"""Main review changes to the three initial reports. Preserve the first findings and sample draw."""
from baseline import table,sheet,require

ITEMS={
  1337:("保留","波尔克堡","波尔克营地",
        "路易斯安那地图的三个教程关卡起于 1941 年。美军驻地史称当时为 Camp Polk，1955 年重开时称 Fort Polk。马耳他 #5754 是另一座要塞。",
        "https://home.army.mil/polk/about/history"),
  1728:("保留","勒皮昂韦莱","勒皮",
        "1944 年南法关卡所用地图的编辑器字段。法国统计局记录 1988 年才加 en Velay，战时简称 Le Puy 与游戏英文相符。",
        "https://www.insee.fr/fr/statistiques/8643952?geo=COM-43157"),
  1427:("保留","格里姆比","格里姆斯比",
        "英吉利海峡图、欧洲图及架空《米德兰兹闪电战》的第 792 号部队均指林肯郡 Grimsby。按该镇的通行中译补“斯”，联动 #15655。",
        "https://wqb.hunan.gov.cn/wqb/tslm/hnycfc/201812/t20181225_5247460.html"),
  2318:("沿用","士嘉堡","斯卡伯勒",
        "英吉利海峡图和欧洲图指英格兰北约克郡海滨城镇。按英国当地院校中文地图采用斯卡伯勒。只见编辑器字段。",
        "https://www.coventryuniversity.cn/wp-content/uploads/2020/12/J1754-20_International_Guide_2021-22_V16-NEW-Web_v1.pdf#page=13"),
  2624:("保留","韦利科多林斯凯","格罗斯利本塔尔",
        "敖德萨 1941 年 8 月关卡区域内的聚落。现名始于 1957 年，1945 至 1957 年另有一名。按战时 Gross-Liebental 拟译。",
        "https://esu.com.ua/article-32785 / https://ahistory.info/document/1645"),
  5610:("建议修改","肃清斯海尔德河","打通斯海尔德河",
        "《进军安特卫普》的通航目标。面板沿用关名中的全称斯海尔德河，说明 #8912 具体指出河口。长稿会挤占基础版的回合提示。",
        "layout/alternatives.csv / t1/milestones/triggers.csv#8912"),
}


def decide(d,cases):
    anchors=table(d/"anchors.csv")
    groups={
        "英吉利海峡地图":{int(x["n"]) for x in anchors if x["map"]=="english_channel"},
        "敖德萨关卡":{int(x["n"]) for x in anchors if "barbarossa/odessa" in x["scenes"].split()},
        "城市规则复核":{n for n,w in cases.items() if w["method"]=="规则复核" and w["module"]=="cities"},
    }
    require([len(v) for v in groups.values()]==[107,10,132],"复查样本池")
    out=[]
    for n,(previous,source,text,why,ref) in ITEMS.items():
        x=cases[n]
        require(x["decision"]==previous and source==x["working"] and
                (x["text"]=="打通斯海尔德河口" if n==5610 else not x["text"]),("执行稿变动",n))
        out.append(dict(n=n,english=x["english"],before=source,first=x["text"] or source,final=text,reason=why,evidence=ref))
        x.update(decision="建议修改",priority="P2",text=text,method="逐条复核",
                 reason=why,evidence=ref+" / "+x["module"]+"/findings.jsonl #"+str(n))
    # Match editorial shorthand to the display names used by the corresponding scenario slots.
    titles={"帆布":"帆布行动","出口商":"出口商行动","进口商":"进口商行动","布拉格-摩拉维亚":"摩拉维亚-布拉格战役",
            "刻赤登陆":"刻赤登陆战","顿河灾难":"顿河大劫","柯尼斯堡":"因斯特堡-柯尼斯堡战役",
            "希奥利艾-马多纳":"希奥利艾-马多纳战役","塔林-采西斯":"塔林-采西斯战役"}
    display={x["text"] or x["working"] for x in cases.values() if x["module"]=="scenario_data"}
    require(set(titles.values())<=display,"标题引用")
    for x in cases.values():
        if x["text"]:
            for short,full in titles.items():
                x["reason"]=x["reason"].replace("《"+short+"》","《"+full+"》")
    expanded=[dict(n=n,groups=" / ".join(k for k,v in groups.items() if n in v),english=cases[n]["english"],
                   before=cases[n]["working"],decision=cases[n]["decision"],proposal=cases[n]["text"])
              for n in sorted(set.union(*groups.values()))]
    return {"adjudication.csv":sheet(out),"expanded.csv":sheet(expanded)}
