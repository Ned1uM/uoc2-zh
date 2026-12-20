# HISTORY-A 史料复核与裁决

[任务原文](https://github.com/Ned1uM/uoc2-zh/blob/ad17295/UoC2-ZH/reports/GEMINI-HISTORY-60/HISTORY-A.txt) · [Gemini 原始回稿](HISTORY-A.raw.jsonl) · [最终合并与待考清单](README.md)

Build 25892462，工作稿基线 ff1fb73，候选 v1.5.1-rc.1。回稿 SHA-256 `e27a925f00275ca731c2d6531cfcc3329ec8209c3647dc7b38c0aac88eb72b10`。

> 本页记录 A 批初次裁决。以下待证项已在最终合并时确定暂译。

## 本批结论

30 个序号全部逐项核对，顺序和输入一致。原稿自报确认 21 条、存疑 9 条。复核后 8 条按原建议验收，10 条调整译法或保留现译后验收，3 条退回待证（10378、4539、4691），另 9 条继续存疑。验收的 18 条中 14 条改动文字，4 条保留原文案。回稿中的“已确认”不直接作为仓库状态。

本批只合入生效分片。原候选和已合并快照不变。A 批仍待证 12 条，加上尚未裁决的 B 批 30 条，合计 42 条暂定。历史 13261、13809 已计入基数，验收数还差 40。B 批完成后按[复核规则](../../REVIEW_PLAN.md)核对最终合并条件。

## 验证

- 全量队列检查通过，未完成派工 0。原始答卷逐字节保留，2830 依原任务归入 R_ENT_MISC01 并撤下对应待决行，其余 17 条归入 R_HISTORY_A。
- 用 review_cycle.snapshot 叠加分片，在内存中将该视图交给 preflight.render，16,841 个分支的 YAML 生成与回读通过。与原稿逐键比较，仅 14 个文本值改变，待决序号集合等于原 60 条减去本批 18 条。
- 行宽增长提示涉及 11469、11509、11562、13221、13587、13614、14892。这是相对官方中文的宽度提示，未实测遮挡。16685 的数字提示来自罗马数字 XIX 转为 19，编号一致。无新安装包。

## 证据使用与显示风险

- 逐条比对游戏数据及原始答卷。下表列支持判断的资料或仍缺的证据。部分回稿链接未能访问，部分只查到检索摘录。表中采用可核对的相关段落，未逐句认可原稿中的人数、日期、沿革等附带陈述。原稿网址仅供追溯。
- 克罗地亚组共同参照[国民自卫军编制](https://www.vojska.net/eng/world-war-2/independent-state-of-croatia/organization/1944/)和[旅级分类](https://www.vojska.net/eng/world-war-2/independent-state-of-croatia/brigade/)。判定限于游戏采用的缩写与建制，不据此认定架空场景中的实际参战史。10847 另核[西西里海防序列](https://isspe.it/wp-content/uploads/2024/11/rassegna-siciliana-n45.pdf#page=22)。
- 宽度列按半角 1、宽字符 2 粗估现译到裁决文本的变化，仅作提示，不是像素或实机结果。后续留意 4334 的司令部标题、14892 的部队标题、克罗地亚系列新增国别。不在本批扩大排版或打包范围。

| 序号 | 原文 | 现译 | 回稿建议 | 裁决 | 宽度 | 依据与限制 |
|---:|---|---|---|---|---|---|
| 2830 | UNE | 西班牙民族联盟 | 西班牙民族联盟 | 保留 | 14 → 14 | 波尔多 879、880 的配属键为 ff_spec_dlc10。文献明确 UNE 为 Unión Nacional Española，保留组织名，不替换成武装分支 AGE。 [西班牙语论文第123页](https://dialnet.unirioja.es/descarga/articulo/3673698.pdf) |
| 10378 | 101. DIT | 101. DIT | 第101要塞步兵师 | 待证 | — | 1940 年确有 101e DIF，但 blitzkrieg 单位 403 已独用 10377（DIF），342 另用 DIT。缺少两个 ID 指同一部队的证据，拒绝按笔误合并。 [美国陆军馆藏法军要塞编制表](https://cgsc.contentdm.oclc.org/digital/api/collection/p15040coll6/id/4992/download#page=2) |
| 11469 | 1. DLINA | 1. DLINA | 第1北非轻步兵师 | 改为第1北非轻步兵师 | 8 → 15 | blitzkrieg 单位 717。1940 年 6 月战史直接对应 1re DLINA，区别于 11466 的 DINA，保留“轻”。 [25e RTA 战史第8页](https://www.les-tirailleurs.fr/documents/9e226131-3014-4d2d-8f79-815223f111e0/afficher#page=8) |
| 12468 | 2. DSP (pol) | 2. DSP (pol) | 波兰第2步枪师 | 改为波兰第2步枪师 | 12 → 13 | 法军编制下的单位 322，波兰档案将 2 DSP 与在法国组建的 2 Dywizja Strzelców Pieszych 对应。保留波兰标识并区别 12424、12475 的普通步兵师。 [波兰 IPN 档案 15035](https://inwentarz.ipn.gov.pl/en/node/2544360) |
| 13251 | 3. RdM | RdM第3军 | 存疑 | 待证 | — | 已补查 po_valley 单位 592，坐标 [163,224]，隶属 42 号多延阿尔卑斯指挥部。山地模型不能证明 RdM 的展开或军级，现译“军”仍有疑点。 待查多延部队的原始编制表 |
| 15039 | CFA | 海角野战炮兵 | 非洲自由军团 | 改为非洲自由军团 | 12 → 12 | tunis 单位 51 为法方步兵，隶属布拉德利美军第 II 军。比塞大战史明确 CFA 是美军指挥下的 Corps franc d’Afrique，排除同缩写的南非炮兵。 [突尼斯战史第4页](https://www.les-tirailleurs.fr/documents/1afcb18f-cd69-402e-b3b5-e60ce8488a9b/afficher#page=4) |
| 4334 | FFO | FFO | 法国西部武装力量 | 改为法国西部部队 | 3 → 12 | bordeaux 司令部 27 由拉尔米纳指挥。法国国防历史局将 FFO 与该将领及 Forces françaises de l’Ouest 对应。采用简短集体称谓，不强加集团军层级。 [法国国防历史局编目第81页](https://www.servicehistorique.sga.defense.gouv.fr/sites/default/files/2019-12/SHDGR_INV_10P_11P.pdf#page=81) |
| 2911 | Moti | 莫蒂 | 存疑 | 待证 | — | 战时文件出现 Moți 营，但关卡将同一配属键用于第1、第2、第3山地师。不能锁定某个营或确认惯用音译，保留短名。 [Crisia 档案摘录第101件](https://biblioteca-digitala.ro/reviste/Crisia/14-Crisia-Muzeul-Tarii-Crisurilor-XIV-1984_152.pdf#page=68) |
| 2912 | Moti | 莫蒂 | 存疑 | 待证 | — | 与 2911 同为 rom_s_spec_dlc9，完整键仍只写 Moti。torda 与 battle_for_hungary 的配属不足以补出“阿夫拉姆·扬库营”。 参见 2911，尚缺该键与具体营的直接关联 |
| 15210 | Divizia 35 (R) | 罗马尼亚第35师（步枪） | 第35预备步兵师 | 改为罗马尼亚第35预备步兵师 | 22 → 22 | munchen 与 tiraspol 单位 177。罗军文献明确 Divizia 35 Infanterie Rezervă，R 表预备，纠正“步枪”，保留现译国别。 [罗马尼亚军方文献第151页](https://rft.forter.ro/download/file/fid/565#page=151) |
| 4326 | DFSH | DFSH | 存疑 | 待证 | — | barbarossa 与 moscow 的芬兰司令部 12 同用 DFSH 和超短码 SV，未能从这两个代号确定全称，不恢复旧译。 仍缺游戏代号表或明确的上下级记录 |
| 4395 | Maaselän Ryhmä | 马塞尔凯集群 | 马塞尔凯集群 | 保留 | 12 → 12 | belomorsk 司令部 11 的 Laatikainen 与芬兰史料中的 Maaselän Ryhmä 相符。保留项目已有地名音译和集群层级，不主张音译唯一。 [芬兰博物馆战史 1942 年改编](https://www.nautelankoski.net/sota/jatkosota/asemasota/1942_1944/27_2_-11_3_1942.html) |
| 14892 | AHSP | AHSP | 奥努斯亲族战士营 | 改为奥洛涅茨同族战士营 | 4 → 18 | belomorsk 芬军单位 169。芬兰军史资料明列 Aunuksen Heimosoturipataljoona（AHSP）。Aunus 沿用地图 2037 和集群 4291 的奥洛涅茨，保留营级。 [芬兰军史学会 Saarenpää 条](https://www.sotahistoriallisetkohteet.fi/app/sights/view/-/id/1558) |
| 16345 | Rv.Pr. | Rv.Pr. | 骑兵旅 | 改为芬兰骑兵旅 | 6 → 10 | 芬兰缩写表中 Rv.Pr. 对应 ratsuväkiprikaati。三关的芬军骑兵单位 179 与此相符，沿用 16758 现有译名。 [芬兰军事缩写表 Rv.Pr.](https://jyrkinen.fi/historia/sotilaslyhenteet.html) |
| 4539 | ΤΣΑΜ | ΤΣΑΜ | 东马其顿集团军分部 | 待证 | — | ΤΣΑΜ 通常指东马其顿，但短键在 desert 和 compass 的 3、13 号司令部共用，3 号全名明确写西。拒绝全局展开为东。 [希腊语人物资料，仅作方位旁证](https://el.wikipedia.org/wiki/Κωνσταντίνος_Θ._Μπακόπουλος) |
| 4691 | Western Macedonia Army Section | 西马其顿野战集团军 | 西马其顿集团军分部 | 待证 | — | 西部对应 ΤΣΔΜ。游戏 3 号的全名与超短码 WM 指西，短名却指东。暂不将回稿的“集团军分部”作为确定层级，待核对同类 Army Section 与实机调用。 [西马其顿编制概述，仅作旁证](https://en.wikipedia.org/wiki/Western_Macedonia_Army_Section) |
| 16016 | MI | 希腊骑兵师 | 希腊骑兵师 | 保留 | 10 → 10 | desert 与 compass 单位 170 的 MI 及希腊骑兵模型，对应 Μεραρχία Ιππικού。希腊军史明确区分骑兵师和骑兵旅。 [希腊骑兵战史](https://saith.gr/%CE%B7-%CE%B4%CF%81%CE%AC%CF%83%CE%B7-%CF%84%CE%BF%CF%85-%CE%B5%CE%BB%CE%BB%CE%B7%CE%BD%CE%B9%CE%BA%CE%BF%CF%8D-%CE%B9%CF%80%CF%80%CE%B9%CE%BA%CE%BF%CF%8D-%CF%83%CF%84%CE%B7%CE%BD-%CE%B5%CF%80%CE%BF/) |
| 16578 | TM | TM | 存疑 | 待证 | — | marita 单位 537，坐标 [242,258]，隶属 32 号司令部。骑兵模型不足以将 TM 解作骑兵旅，资料中的旅名也无法直接对应 TM。 参见 16016，待查 TM 原语全称 |
| 16685 | XIX. MM | XIX.MM | 第19机械化师 | 改为第19机械化师 | 6 → 12 | marita 单位 531，desert 与 compass 单位 110。希腊资料明确写 ΧΙΧ Μηχανοκίνητη Μεραρχία。按部队称号译，模型 mot 仅反映游戏机动类别。 [希腊骑兵战史](https://saith.gr/%CE%B7-%CE%B4%CF%81%CE%AC%CF%83%CE%B7-%CF%84%CE%BF%CF%85-%CE%B5%CE%BB%CE%BB%CE%B7%CE%BD%CE%B9%CE%BA%CE%BF%CF%8D-%CE%B9%CF%80%CF%80%CE%B9%CE%BA%CE%BF%CF%8D-%CF%83%CF%84%CE%B7%CE%BD-%CE%B5%CF%80%CE%BF/) |
| 10847 | 136. CR | 第136骑兵团 | 第136海岸团 | 改为第136海岸团 | 11 → 11 | husky 单位 161 隶属古佐尼第6集团军。西西里部署表列 136° Reggimento Costiero，另见独立海岸团记录，纠正“骑兵团”。 [西西里部署表](https://www.museosicilia1943.it/site/dislocamento-truppe-italiane/) |
| 11402 | 1º DAFM (Rst.) | 意大利第1大西洋海军步兵师（残部） | 第1大西洋海军步兵师（残部） | 保留 | 33 → 33 | bordeaux 单位 536 与 BETASOM 的 Divisione Atlantica Fucilieri di Marina 相符。1º 取游戏番号，Rst. 按同表 117. Jg (Rst) 的残部惯例，保留国别。 [BETASOM 史料第4页](https://pionierieni.it/wp-content/uploads/2014/02/Sommergibili-e-sommergibilisti-nella-base-di-BETASOM.pdf#page=4) |
| 14931 | BA Partheni | 帕赛尼炮兵部队 | 存疑 | 待证 | — | unternehmen_taifun 单位 529 在 [37,31]，隶属 36 号司令部。地名线索无法证明 BA 的展开及炮台身份，暂不改音译或兵种。 待查莱罗斯岛意军炮台名册 |
| 15037 | CAMIIONETA | CAMIIONETA | 存疑 | 待证 | — | ardennes 单位库 799，只有神射手模型。近似词 camionetta 为装备线索，不能据此更正原拼或指定部队。 [仅为书目线索](https://milistoria.it/Apps/WebObjects/Milistoria.woa/wa/XDirectAction/viewProduct?id=218348&lang=ita) |
| 16545 | TANCAZO | TANCAZO | 存疑 | 待证 | — | ardennes 单位库 798 与 799 相邻，装甲模型不足以证明历史专名。回稿所引智利事件与游戏年代和战区不符，排除。 待查设计说明或剧本内出处 |
| 11509 | 1. GZ | 第1守卫军 | 第1山地旅 | 改为克罗地亚第1山地旅 | 9 → 17 | ljubljana_gap 单位 681，司令部 49。1. gorski zdrug 与编制表第1山地旅相符，纠正守卫军。加国别区别 11582。 [Znaci 第1山地旅](https://znaci.org/odrednica.php?slug=1-gorski-zdrug-ndh) |
| 13587 | 4. GZ | 第4守卫军 | 第4山地旅 | 改为克罗地亚第4山地旅 | 9 → 17 | ljubljana_gap 单位 680，与 681 同属 49。4. gorski zdrug 有独立记录，译名按同组山地旅统一。 [Znaci 第4山地旅](https://znaci.org/odrednica.php?slug=4-gorski-zdrug-ndh) |
| 11562 | 1. LZ | 第1空降兵 | 第1猎兵旅 | 改为克罗地亚第1猎兵旅 | 9 → 17 | ljubljana_gap 单位 666。1944 年战报列第1 lovački zdrug，下辖猎兵团。与编制表交叉确认旅级，区别 11649 的芬军同号旅。 [1944 年6月战报第97页](https://www.znaci.org/zb/4_4_26_2.pdf#page=97) |
| 13221 | 3. LZ | 第3空降兵 | 第3猎兵旅 | 改为克罗地亚第3猎兵旅 | 9 → 17 | ljubljana_gap 单位 679。奥西耶克研究列 3. lovački zdrug，温科夫齐记录另称第3猎兵旅，排除空降兵。 [克罗地亚国民自卫军研究第35页](https://repozitorij.ffos.hr/islandora/object/ffos%3A909/datastream/PDF/view#page=35) |
| 13614 | 4. LZ | 第4空降兵 | 第4猎兵旅 | 改为克罗地亚第4猎兵旅 | 9 → 17 | ljubljana_gap 单位 667。1944 年10月第4 lovački zdrug 作战报告可核实编号，兵种与 11562、13221 一致。 [Znaci 文件157](https://znaci.org/zb/4_4_30_2.pdf#page=60) |
| 15999 | L.P. | L.P. | 存疑 | 待证 | — | ljubljana_gap 单位 682，坐标 [218,217]，司令部 49。1944 年战报有带番号的猎兵团缩写 l. p.，但此处无番号且不能排除其他释义，不补“第1”。 参见 11562 所引战报 |
