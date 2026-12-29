# T2 部队身份重点复核

复核版本为 main 3aaed7a 的简中工作词典及原版 Build 25892462。只审 [T0 清册](../../t0/inventory.csv) 中 10364–16805 的 units 重点项。其余键只作关联证据。没有改动工作词典、队列或字体，也没有实机验证。

|来源|保留|沿用|建议修改|待补证|合计|
|---|---:|---:|---:|---:|---:|
|变更|215|41|3|1|260|
|原暂译|0|0|1|16|17|
|合计|215|41|4|17|277|

[试审 28 条](pilot.tsv)经主审核对后扩批。手工复核 157 条，规则复核 62 条，沿用既有身份考证 41 条，待补证 17 条。既有改译只用于找出目标和比对变化。每项重新核对英文、译名、主单位、关卡日期与名册记录。沿用项引用原考证，未逐一重查其引文原书。规则组逐号检查了 26 个波兰 DP、6 个法国 DIC、6 个苏军残部、12 个德国空降猎兵团与 12 个水星行动营号。专名、时期或多语有冲突的个案单列。

## 四项 P2 建议

- **#15805　“勃兰登堡”海岸猎兵营第1连**。上一轮保留（I），原因是营以下层级未清。原版 `dlc8/data/campaigns/zitadelle.usc/units.yml` 2025–2028 行单位 511 在 `scenarios/unternehmen_taifun/prepositioned_assets.yml` 34–48 行以登陆艇预置。1943 年 11 月 12 日开局，预置记录的 `turn` 为 1。战史明确写到勃兰登堡海岸猎兵营第1连及同年 11 月参与勒罗斯行动，这为 I/ 的层级提供直接依据，不追加一同行动的空降部队。[美国海军陆战队大学出版社《On Contested Shores》印刷第209页，注78–83](https://www.usmcu.edu/Portals/218/OnContestedShores_web.pdf#page=231)
- **#12482　第2空降猎兵战斗群**。1944 年 7 月 10 日维尔纽斯增援单位 605，见 `dlc9/data/campaigns/berlin.usc/scenarios/vilnius/enroute_units.yml` 第 90 行。原名 2. Fjg (KG) 没有明确写师级。同期第2空降猎兵师在法国布列塔尼，维尔纽斯另见第16空降猎兵团在席尔默战斗群作战。译名保留 2、空降猎兵和战斗群。没有查到游戏把 2 指向特定营或团的直接证据，不能自行把番号改成 16。[泰辛《德军部队与编制》第2卷，第134–135页](https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/Tessin/Bd_2_ocr.pdf#page=148) [第4卷，第16空降猎兵团](https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/Tessin/Bd_4_ocr.pdf#page=56)
- **#15488　贝尔根集群**。同一柏林战役先在 1944 年 6 月 23 日 `bagration/units.yml` 第 1610 行以 #16510 指单位 490，7 月 5 日 `vilnius/units.yml` 第 596 行以 #15488 指单位 600。两者专名均为 Bergen，主类型均为 ger_inf2_dlc9。档案索引另列东线中段的 Sperrverband Bergen 和同名沿岸司令。仅统一专名，保留集群与阻击特遣队的差异，不推断两个 ID 之间存在改编链。[泰辛第17卷，Bergen 索引](https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/Tessin/Bd_17_ocr.pdf#page=33)
- **#16789　美军第2装甲师“地狱之轮”**。同一单位记录的短名 #12561 为美军第2装甲师A战斗群。参照全名 #16796 的国别用字，只将美国统一为美军。保留整师绰号，不把 A 战斗群引入全名。E1 仅找到引用，尚未确认实际显示位置。

## 身份边界与反例

- **#11482、#12478**。1945 年 1 月 13 日柯尼斯堡及其变体分别部署 767、108，原版只有 1. FJg、2. FJg。史料把第1师列在意大利伊莫拉，第2师列在阿纳姆。#11482 没有其他战场可交叉验证师级，新增待补证。#12478 的同一单位 108 还用于 1944 年 2 月科尔孙和 3 月乌曼，时间与第2师在东线相合。保留后者通称，记录剧本与史实差异，不把东普鲁士两条自行改成戈林装甲部队。[泰辛第2卷，第1师及第2师隶属表，第63–64、134–135页](https://www.bundesarchiv.de/assets/bundesarchiv/de/Downloads/Tessin/Bd_2_ocr.pdf#page=77)
- **#12576、#12577**。原版 `desert/canvas` 单位 54、279 分别标示第25东非旅的 2/3、2/4 营。战序中能见到两个独立的斜线营号。该材料止于 1940 年，1941 年关卡所列隶属仍据原文，不从史料补写团称号。[东非盟军战序研究第一部分，25th (East Africa) Infantry Brigade](https://www.academia.edu/49944954/ALLIED_GROUND_FORCES_IN_EAST_AFRICA_1940_41_Orders_of_battle_and_strenghts_Part_I_1939_1940)
- **#14101、#14115**。两条德俄文指向 Valtellina，英文均写 Trieste。第66团沿革明确 1939 年更名，早于本组关卡。第65团保留英文和 #16261 的同名证据，没有按第66团的日期为其断代。[第65团沿革](https://www.regioesercito.it/pages/rgt65.html) [第66团沿革](https://www.regioesercito.it/pages/rgt66.html)
- **#14647、#14648**。赫拉克勒斯行动同一司令部 12 下有第8营的两条不同记录，136 位于 [41,32]，131 位于 [52,49]。团名异缩写、营号相同。保留同译，不据坐标增加一部、分队号或另一个营号。
- **#14931**。勒罗斯 529 与 525 是两条单位记录，当地炮位资料只能证明地理背景。尚无证据将 BA 唯一还原为某座炮台或炮兵建制，保持暂译。[勒罗斯历史线路第9部分，帕赛尼地区防御](https://www.aial.gr/itinerari-storici-9d/)
- **#15791**。水星行动单位 729 为预置空运资产 9。英德原文写 IV，俄文写 II，单位 730 另由资产 7 承载且确实为 II。保留机降突击团第4营。
- **#16547**。1940 年 5 月 10 日低地国家关卡荷军 431 的 TBO 与荷文 T.B.O. 及其在上艾瑟尔的地域指挥相合，保留防区部队措辞。[荷军缩写表](https://www.militairespectator.nl/sites/default/files/bestanden/uitgaven/1940_meidagen/1941-0262-01-0034.PDF#page=1) [阿珀尔多伦市规划附件第13页](https://digitaleplannen.apeldoorn.nl/NL.IMRO.0200.tam0016-ont1/b_NL.IMRO.0200.tam0016-ont1_tb15.pdf#page=13)
- 其余暂译仍缺少足以判定简称、层级或身份的证据。#13809 的 bad 在多语版本仍照录，不能判为战力不足。#15037 与 #16545 只见名册，不能依据主模型倒推装备名或专名。#15446、#15447 的边防用途有模型支持，具体层级尚未解决。逐条记录见 [findings.jsonl](findings.jsonl)。

## 复算

从主树 `UoC2-ZH` 目录运行。默认只读，锁定输入指纹和安装版 Build，校验两个 JSONL 的完整字节。仅显式追加 `--record` 时在本目录重建这两个文件。

```powershell
python -B -X utf8 reports/text-quality/t2/units_focus/review.py
```

[review.py](review.py) 复用 [unit_contexts_152.py](../../../../tools/unit_contexts_152.py)，输入来自 E1、T0 和工作词典，不使用试译附件。名册、关卡覆盖、变体、增援、预置、军种、蓝字及条件转移分开记录。预置单位以外层资产的 `unit.id` 对接名册，保留外层 `turn` 和关卡开始日，未填写实际抵达日。239 条可定位至具体关卡，38 条只有名册。与 E1 的 237 个已定位、38 个候选和 2 个仅引用是不同口径。

[contexts.jsonl](contexts.jsonl) 按 n 收录原版路径及关键字段。`other_keys` 是选择的相邻键首尾样例，`same_zh` 只提示同译，`related_by_owner_id` 只表示同一战役单位号的关联。军制旧据见 [军事专名](../../../v1.5.3-military.md)、[复查记录](../../../recheck-152/units.md)及 [合并范围](../../../director-integration/approved.csv)。[人工逐项裁定](review.tsv)和试审表保存判断，脚本不能代替对战史或译法本身的复核。
