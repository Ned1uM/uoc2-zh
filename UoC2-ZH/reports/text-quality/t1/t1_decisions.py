"""Main-window decisions for T1. This module cannot apply edits to the working translation."""
NO_RETREAT = {
    5001:"地图防御浮字。无退路时还要区分 4994 的受困结果，不能把浮字理解为禁止位移。",
    8051:"下令入口。与 8762 的降低撤退概率、可能增加损失一致。",
    8093:"下达命令后的部队状态。与 8337 和 8340 的偏移说明配套。",
    8234:"司令部升级中的同一行动名，与 8233、8235–8249 一致，使用“专精”加行动名。",
    8334:"战斗计算中的偏移原因，只忽略本回合此前受到的损失。保留范围，统一动作名。",
    10048:"作战页的修正原因，名称应能与单位状态和行动关联。",
    10087:"选择合格单位时的横幅。这里指命令名称，不能读作部队不可能后撤。",
}
# This maps proposed wording only. It does not alter input, assignment, evidence or user decisions.
REWRITE = {
    528:("舰炮轰击","卡牌副题与 8071 支援提示、8710 次数提示和 10094 行动横幅对应同一战区支援。","t1/events.json · naval_bombardment_allies / naval_bombardment_axis"),
    529:("海上登陆","卡牌、5127 提醒开关、6826 提醒标题、8714 说明与 10102 行动横幅使用同一名称。","t1/events.json · tactical_naval_assault_uk / tactical_naval_assault_us"),
    8379:("装甲偏移显示为 0。双方装甲相抵或差距很小时都可能如此。\n河流、峭壁、山脊、城市、废墟、山地、森林、沙丘、泥沼、\n未冰冻的沼泽和完好的固定工事也可能限制装甲优势。\n","原生预览按显示值选用提示。平地差值 0.4 仍计入胜算，取整后显示 0。小河上可战的两栖装甲配属仍能贡献偏移。","t1/armor/README.md"),
    8361:("无行动点。回合开始按经验压制部分兵力点（含配属）。\n","压制数目按经验而定，配属也可能受压制。缩短首稿，避免句号独占一行。","t1/tooltips/supply-evidence.json"),
    8633:("• 第 2 回合：无行动点，按经验压制 1 至 3 个兵力点（含配属，限可战兵力）","合计数量有经验档位上限，不可对普通和配属各扣一份。","t1/tooltips/supply-evidence.json"),
    8806:("通常无法跨河佯攻，但有两栖特种部队时可跨小河佯攻。\n","和 8557 的小河例外保持一致。","lib/uoc2/state/game/combat.pyc:975–999"),
    8814:("命令有效至敌方下一回合结束。\n若单位撤退或变为虚弱，命令会提前失效。\n","令下仍可触发后撤。原生受损及压制试验还观察到普通可战兵力降至 2 后，即使没有后撤也会清除命令。","t1/hold/README.md"),
    8902:("赢得第4次卡西诺战役。\n","罗马是主要目标之一，单取罗马未获胜不能解锁。保留完整关名并消除首稿孤立句号。","t1/milestones/evidence.json#contrasts/8902"),
    9374:("熟悉操作后，按“下一步”继续。","沿用按钮名，避免“这些控制”的直译和首稿的孤立句号。","t1/lessons.json"),
    9584:("美军第6步兵师配有一支强大的炮兵分队，装备105毫米M2A1榴弹炮。","与 3633、3634 型号对应。明确火炮类别，检查标点断行。","t1/lessons.json"),
    9702:("司令部分支升级和支援卡牌只能在战役会议购买。","与 8682 同步。局内经验达标还可提升指挥点或进行专精，不笼统限制所有升级。","t1/cross/README.md"),
}
REWRITE[8682]=(REWRITE[9702][0]+"\n确认一切准备就绪后，\n点击此处开始关卡。\n",REWRITE[9702][1],REWRITE[9702][2])
# Preserve explicit line breaks and indent. These variants are only used for reading and measuring drafts.
POLISH={
    8234:"专精坚守阵地",
    8366:"从连续缺乏补给的第 4 回合起，每回合开始最多损失 3 个兵力点，配属也计算在内。损失的普通兵力点转为失散官兵，本格容纳不下的则阵亡。\n",
    8397:"抵御海上登陆时，海滩格提供 -4 防御偏移。\n若攻击方有工兵或两栖特种部队，则为 -2。\n",
    8551:"小河无可通行的桥时，单位须在回合开始时紧邻河岸才能渡河。\n渡河时，若行动点仍满，就会锁定并显示为灰色。\n",
    8554:"• 工兵或两栖特种部队可抵消河流偏移",
    8684:"胜利！这条战役路线已完成。\n如果不想重玩最后一关，\n点此查看通关后的战役地图。\n",
    8744:"已连续 3 回合缺乏补给，所有指挥点受压制。\n预备兵力池清空，能安置的兵力转为失散官兵。\n若下回合仍缺乏补给，司令部将被摧毁。\n",
    8810:"攻击方消耗行动点，保留堑壕等级。另有 1 个兵力点受到压制，也可能是配属兵力点。\n",
    8803:" • 步兵单位须有可战炮兵配属分队。所属司令部允许时，可用可战工兵配属分队代替。",
    8816:" • 非新兵，且须有行动点",
    8833:" • 单位须保有全部移动力",
    8914:"赢得“市场花园行动”关卡，但未达成“阿纳姆”目标。\n",
    9010:"赢得“冬季风暴行动”关卡，但未达成“会合”目标\n",
    9156:"赢得“堡垒行动南线”关卡，但未按时占领普罗霍罗夫卡\n",
    9209:" • 减轻堑壕偏移（+1）",
    9210:" • 减轻河流／海滩偏移（+2）",
    9454:"连续缺乏补给时，从第 4 回合起每回合最多损失 3 个兵力点，配属也计算在内，直至全军覆没。损失的普通兵力点转为失散官兵，本格容纳不下的则阵亡。",
    9545:"虚弱单位没有控制区，图标上带有减号。本回合撤退过，或可战的普通兵力点不足 3 个，单位就会变为虚弱。配属分队不计入这 3 点。",
    9586:"南面的另一支敌军已在城中掘壕。这次进攻无法获得火炮偏移。",
    9596:"牵引式火炮分队随所属单位移动时会受压制。若补给正常，敌方回合开始时便会解除这次移动造成的压制，分队可参与防御。",
    9630:"为何不让美军第33步兵师先攻？因为该师进攻时一旦遭受损失，就会先损失这支宝贵的工兵分队。",
    9645:"请在补给视图中查看新枢纽附近的图标。没有红色部分，表示该格的基础受阻率为零。",
}
for target,source in ((8563,8554),(9224,9209),(9221,9210),(9225,9210)):
    POLISH[target]=POLISH[source]
P1 = {
    18,5001,8051,8093,8334,8344,8345,8366,8370,8389,8397,8550,8554,8557,8563,
    8589,8608,8625,8628,8629,8630,8635,8644,8682,8723,8788,8789,8806,8814,8856,
    8863,8868,8876,8956,9010,9036,9082,9088,9350,9453,9454,9542,9545,9596,9630,9633,
    9702,9835,9837,9927,9928,10048,10087,
}
P1.update({8379,8611,8615,15,16,17,19,20,8067,8277,8349,8352,8355,8440,8451,8463,8479,8518,8542,
           8633,8655,8664,8744,8803,8816,8818,8833,8869,8902,8914,8968,8974,9012,9156,
           9190,9191,9192,9210,9221,9225,9338,9481,9530,9632,9645,9657})
P3 = {5280,9374,9510,9562,9573,9584,9651,9691,9697}
# No independent release decision: keep all 50 confirmation records and their existing strings frozen.
PROTECTED_CONFLICT = {
    8368: "与防守方 8370 同文。程序计算失散的对象是普通兵力点，不能让攻守双方说明相互矛盾。范围内只标记证据，8370 连带暂不交付。",
    8641: "第三次缺补清空预备兵力池，实际生成失散人员受可用格和容量限制。原确认样本 31，保留原文并单列反例。"
}
GAPS={9789,9790,9916}
SEMANTIC_GAPS={5014,5036,9720,9742,9763,*range(9787,9793),9913,9916,9862,9870,9968,10110,10238,10243,10359}


def adjudicate(r, w):
    n=r["n"]
    x=r.copy()
    x["evidence"]="；".join(x["evidence"]) if isinstance(x["evidence"],list) else x["evidence"]
    x["reason"]=""; x["followup"]=""
    if n in NO_RETREAT:
        x["decision"]="建议修改"
        x["text"]=w["text"].replace("不能撤退","坚守阵地")
        x["reason"]=NO_RETREAT[n]
        x["evidence"]+="；t1/hold/README.md；t1/interface/README.md"
    if n in REWRITE:
        x["decision"]="建议修改"
        x["text"],x["reason"],link=REWRITE[n]
        x["evidence"]+="；"+link
    if n in GAPS:
        x["followup"]="同名入口待核"
        x["reason"]="不直接套用“坚守阵地”。9789、9790 缺已确认的正常调用，9916 仅有配属旗标条件样本。"
        x["evidence"]+="；t1/hold/README.md"
    if n==8589:
        x["text"]="可在尚无桥梁的河流格边架设浮桥。\n浮桥会造成一定程度的补给受阻，\n通行规则与固定桥梁相同。\n"
        x["reason"]="已有浮桥或损毁的固定桥均不适用。两种桥的通行判定一致，摧毁和修复规则有别。"
        x["evidence"]+="；lib/uoc2/state/game/actions/hq_bridge.pyc:14–24,124–128；lib/uoc2/state/gamelike/map_objects.pyc:194–213,327–364；lib/uoc2/state/game/router_supply.pyc:650–652"
    if n in (8608,8644):
        x["text"]=("有补给的铁路格及铁路、港口、卡车补给源所在格可设枢纽，\n也可沿公路或铁路从这些位置延伸最多 5 格设置。\n" if n==8608 else
                   "包括有补给的铁路格及铁路、港口、卡车补给源所在格，\n以及从上述位置沿公路或铁路延伸最多 5 格的可部署格。\n")
        x["reason"]="生效的铁路、港口、卡车源可直接入选。路段按格计数，默认查铁路和公路。占用、山地和控制等限制另查，按实际可部署标记选格。"
        x["evidence"]+="；lib/uoc2/state/game/router_supply.pyc:244–252,378–412；lib/uoc2/state/game/router_traffic.pyc:22–30,52；lib/tools/map/vector_map_base.pyc:781–789；base/config/game.yml:65"
    if n in (8611,8615):
        x["text"]="敌军占领枢纽后，枢纽移除。此后按原属阵营的回合计，\n先行动方在第 4 回合开始时收回卡车，后行动方在第 3 回合开始时收回。\n枢纽周围 1 辆卡车可覆盖范围内的敌军单位获得补给。\n"
    if n in (8173,8288):
        x["followup"]="移动耗费边界待核"
        x["evidence"]+="；t1/interface/extra/README.md"
    if n==8833:
        x["reason"]="普通渡河只检查当前移动力是否仍满。已消耗行动点也可能获准渡河。强渡另查是否有完整行动点。"
        x["evidence"]+="；lib/uoc2/state/entities/unit.pyc:149,888–901；lib/uoc2/state/game/actions/hq_unit.pyc:186–212,276–291"
    if n in {9913,9968,8672,10110,10359}:
        x["evidence"]+="；t1/interface/extra/README.md"
    if n==10359:
        x["decision"]="保留"
        x["reason"]="操作图第二张的文字层使用该键。教程 5 和 6 中滚轮或空格调用的“扩展移动”与此相符。"
    if n==9913:
        x["reason"]="原版 375 个配属定义中未见 aa 旗标，88 毫米高射炮也可能只有牵引和反坦克旗标。待确认实际载体。"
    if n in {9968,8672}:
        x["decision"]="待补证"
        x["followup"]="移动耗费边界待核"
        x["reason"]="入格总耗费在符合条件的路径直接赋为 3。基础 4 也可变成 3。需实际关卡验证高耗费格能否走到该分支，再定“至少 3 点”的适用范围。"
    if n==10110:
        x["reason"]="牌组回收栏按牌值或用过与否结算。这个带固定 20 的键尚未定位，不能据此推断统一弃牌费。"
        x["evidence"]+="；t1/events.json"
    if n==8280:
        x["decision"]="保留"
        x["reason"]="标准行动时连接枢纽延迟 1 回合、失联延迟 2 回合，部署期间走 on_turn=0。核对本轮实词典。"
        x["evidence"]+="；t1/lessons.json#examples.trucks；lib/uoc2/state/game/actions/supply_hubs.pyc:79–89"
    if n in PROTECTED_CONFLICT:
        x["reason"]=PROTECTED_CONFLICT[n]
        x["followup"]="确认样本有反例"
        x["evidence"]+=("；t1/cross/README.md" if n==8641 else "；t1/tooltips/combat-evidence.json#losses_kia_sup_stragglers")
    if n==8370:
        x["followup"]="联动 8368，暂不交付"
    if n==8744:
        x["followup"]="联动 8641，暂不交付"
        x["evidence"]+="；t1/cross/README.md"
    if n in {9862,9869,9870}:
        x["evidence"]+="；t1/reorg/README.md；layout-e1/phase2/arguments.csv:352–354,399"
    if n==9869:
        x["reason"]="中文整数 1 走 9870 的默认分支。只有字符串参数探针命中此 /1，保留其同文形式。"
    if n==9862:
        x["reason"]="保留实际显示缺口。零成本路径被过滤，不能把静态查词分支计作已经触发。"
    if n==9870:
        x["reason"]="中文整数 1、2、3 共用此键，连续第 4 次缺补仍显示 3。统一加“至少”会连带影响前两档。先在 8630、9453 解释上限，保留 /1 及 16827–16829 同文形式。"
    if n==9947:
        x["reason"]="图例成对绘制完好和被毁两种图标。键名的 intact 不足以推翻括号中的被毁标注。"
    if n==10031:
        x["reason"]="两轮改译重叠项只算一次，已对齐不可通行的格边，保持和 10032 的具体格边限制一致。"
    if x["decision"]=="建议修改":
        if n in POLISH:
            x["text"]=POLISH[n]
        if w["text"].startswith(" • ") and x["text"].startswith("• "):
            x["text"]=" "+x["text"]
        x["priority"]="P1" if n in P1 else "P3" if n in P3 else x.get("priority","P2")
    else:
        x["priority"]=""
    if not x["followup"]:
        if x["decision"]=="待补证":
            x["followup"]=("T4 叙事连读" if 8889<=n<=9188 else
                "语义待核" if n in SEMANTIC_GAPS else "位置或触发待核" if n<7956 or n>9341 else "提示依据待核")
        elif x["decision"]=="暂缓":
            x["followup"]="旧入口暂缓" if 7956<=n<=9341 else "编辑器暂缓"
    return x
