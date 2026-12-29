# T2 司令部名称复核

覆盖 #4158–4981 共 824 条。以 `3aaed7a` 工作词典为准，SHA-256 为 `226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696`。复核结论在 [findings.jsonl](findings.jsonl)。四个保护样本保留原值。本轮只留独立建议，未改词典、复核队列、游戏或字体。

| 字段 | 合计 | 保留 | 沿用 | 建议修改 | 待补证 | 保护样本 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 常规短名 `name_brief` | 384 | 376 | 0 | 2 | 4 | 2 |
| 完整名 `name_full` | 167 | 160 | 0 | 2 | 3 | 2 |
| 极短码 `name_super_brief` | 273 | 17 | 231 | 1 | 24 | 0 |
| 合计 | 824 | 553 | 231 | 5 | 31 | 4 |

按方法计，逐条复核 220，规则复核 338，沿用证据 231，待补证 31，保护样本 4。规则复核逐号对读番号、层级、兵种、所属阵营和实际配置，再按相同模板记录。沿用项逐项比对[上轮极短标识证据](../../../hq-super-brief-01-context.jsonl)、当前原值、相同名册配对和当前部署。先交主窗口核过试审 30 项再扩大，编号保存在 `context.py` 的 `TRIAL`。优先表六项为 #4326、#4456、#4468、#4539、#4663、#4691。其中国别或身份可确认的范围单独记录。[T0 优先表](../../t0/priority.csv)

## 核对依据

- 先查游戏文档名册，再按同一编号联到各场景及变体的部署文件。原版 `HQState` 从文档名册继承名称，详情取完整名，缺完整名时读常规名。同一部署文件可能另存一个简写旧词条，保留在查询输出的 `raw_brief`。离线对比使用 [E1 绑定](../../../layout-e1/bindings.csv) 及既有 D3 的司令部组合、在途和选择器证据。D3 证据的实机状态以其原报告为准。
- 名册的叉数、模板和国旗有助于认出同一对象。巴拉顿替代战役的乌克兰第2方面军是四叉且使用苏军坦克 HQ 模板，仍配马利诺夫斯基和源名 `2. Ukrainian`。法国、德国、苏联多国集团军和军共享纯数字极短码，白俄罗斯第1方面军和波罗的海沿岸第1方面军也会在不同关卡用 `1B`。改全称需要自身证据，不能按极短码或叉数统一扩写。
- 继续保留三类边界。#4326 的芬军 `DFSH`、`SV` 未取得正式扩写。#4539 的 `ΤΣΑΜ` 历史上指东马其顿，原版短键配西部 `WM`、`ΤΣΗ` 和 `T`，维持共享短名的地域宽度。#4691 在原版仅关联西马其顿全称和 `WM`；希腊陆军资料确认其统辖两个军，“Army Section”的中文建制口径仍待议。[希腊陆军东、西马其顿编组说明](https://stelexi.army.gr/istoriko-gegonos/i-machi-ton-ochyron-06-09-apriliou-1941-2/) · [西马其顿编制](https://stelexi.army.gr/istoriko-gegonos/machi-pindou-elaias-kalama-28-oktovriou-13-noemvriou-1940/)
- 两处源标识异常分别登记。#4190 的第2方面军只见库尔斯克南翼名册配 `1BF`，尚无该组合的部署样本。#4772 的 `3GT` 实际随近卫第5坦克集团军 #4234 出现在米舒林角苏军 #39，指挥官罗特米斯特罗夫。保留源代码及常规名，在最终决策里单独处理。#4846、#4952、#4971 继续缺少真实展示入口。

## 五条建议的实际组合

下表列出工作译文到建议值，保留名册中与这五条同一身份的其它字段。`--combos` 可复算常规、详情、地图、升级和选择器字符串。地图实际取常规名最多 15 字，选择器小字分支取最多 3 字。这里只按原生字符串路径试算，字面宽度由主窗口独立核对。

| 资源与编组 | 词条 | 常规短名与地图显示 | 详情全称 | 选择器与升级 |
| --- | --- | --- | --- | --- |
| `dlc10/data/campaigns/ardennes.usc/scenarios/massifcentral/hqs.yml#18`，瑞士 Borel 在途 | #4333、#4614 | 第1野战军 → 瑞士第1军 | 第1野战军 → 瑞士第1野战军 | `I`；升级瑞士第1军 |
| `base/data/campaigns/west.usc/scenarios/po_valley/hqs.yml#42`，自由法国多延 | #4541、#4708 | 阿尔卑斯集团军 → 阿尔卑斯特遣军 | 阿尔卑斯集团军 → 阿尔卑斯特遣军 | `DAA`；升级阿尔卑斯特遣军 |
| `dlc10/data/campaigns/ardennes.usc/scenarios/pariscannes/hqs.yml#29`，英军邓普西 | #4762 | 第2集团军（#4452） | 第2集团军（完整字段空，回退常规名） | 第2集 → 英第2；升级第2集团军 |

- **瑞士第1军、瑞士第1野战军。** 瑞士官方法文对 `Feldarmeekorps 1` 的机构对应为 `Corps d’armée de campagne 1`，这里的军对应 `Armeekorps`。阿登名册是三叉，中央高原在途配置自身写 `1. Armeekorps`。官方晚期资料用于核建制词义，游戏部署用于核本作身份和显示；历史编制改组的适用年代不由游戏替代线路证明。[瑞士联邦档案](https://www.bar.admin.ch/de/informationen-und-daten-ueber-armeeangehoerige) · [瑞士联邦国防资料，第 207 页](https://www.vbs.admin.ch/dam/de/sd-web/BJuIGAcllnoa/Sachplan-Militaer-2001-Anhaenge-I-V-de.pdf#page=207)
- **阿尔卑斯特遣军。** 原法军档案记录 1945 年 3 月 1 日采用 `Détachement d’armée des Alpes`。波河谷在 1945 年 4 月 12 日开局，游戏西线名册给出指挥官多延及 `DAA`，两条省写英文共同指该正式名称。另一个 #4280 `Armée des Alpes` 在阿登的马赛、波尔多替代路线仍用 `AdA`，保留“阿尔卑斯集团军”。两组的区分依靠源编制称号和名册，日期不能单独决定路线上出现的称呼。[法国国防部档案条目](https://www.servicehistorique.sga.defense.gouv.fr/ark/1468842) · [国防档案名录 PDF，第 104 页](https://www.servicehistorique.sga.defense.gouv.fr/sites/default/files/2019-12/SHDGR_INV_10P_11P.pdf#page=104)
- **英第2。** 该极短键只在阿登名册及巴黎-戛纳实际英军第2集团军部署中出现，E1 确认它供 `selector:hq#small_font` 和剧本编辑器极简名字段使用。旧“第2集团军”在选择器被截成“第2集”。新值以三字保留国别和番号，形态与当前“法第1”“美第9”等短名一致。相关常规名称由 #4452 保留。证据为 `lib/uoc2/game_world/ctrl.pyc:3650–3666`、`lib/engine/ui/custom/hq_selector.pyc:115–128` 和 `lib/uoc2/scenario_editor/edit_ctrl.pyc:1974`。

## 复跑

在仓库根目录执行。`--complete` 核对冻结词典、全组范围、判断字段与保护样本。加 `--game` 时也核对安装版英文和名册，复验沿用证据关联。`--trial --full --limit 2` 可查看首批编号、相应原词、原版实配和 E1 确认控件。

```powershell
python -B -X utf8 ./UoC2-ZH/reports/text-quality/t2/hqs/context.py --complete --game '游戏根目录'
python -B -X utf8 ./UoC2-ZH/reports/text-quality/t2/hqs/context.py --combos --game '游戏根目录'
```
