# T2 实体、装备与类别复核

范围为 `entities` #2760–#4157，共 1,398 条。基线为 Build 25892462、精校 v1.5.3 正式 ZIP 和 [3aaed7a](https://github.com/Ned1uM/uoc2-zh/commit/3aaed7a4ff7a713725b010119a7f6c635f4c6669) 工作稿。工作稿与正式 ZIP 有 60 条词条值不同。64 条 T0 焦点均独立检查，59 条保留、1 条建议修改、4 条待补证。

| 判断 | 条数 | 证据层级 |
| --- | ---: | --- |
| 保留 | 153 | 126 条逐条复核，27 条为同类战线指挥栏规则复核 |
| 沿用 | 1,186 | 逐键回查既有审稿的含义与来源，并核对当前词条与资源 |
| 建议修改 | 12 | 均有逐条复核，11 条 P2、1 条 P3 |
| 待补证 | 42 | 有暂定处理及具体缺口 |
| 保护样本 | 5 | T0 已保护的 #3830–#3834 |

[逐条判断](findings.jsonl)按原序号排列。试审、配属主题和语境判断分别见 [trial.jsonl](trial.jsonl)、[reviewed-specialists.jsonl](reviewed-specialists.jsonl) 和 [reviewed-context.jsonl](reviewed-context.jsonl)。沿用项要求旧审能核到相同英中值，挂接项的字段用途、类别特征和关联模型也要相符。将领还对照原审上下文中保存的各配置。少数没有配置定义的共用短文以 E1 已确认控件和同一旧审文本作依据。

## 可以定稿的候选

| 序号 | 本次判断 |
| --- | --- |
| #2771 | `Jagdpanzer 38` 的短名补回 `38型`。同一配属装备全名 #2772 已有型号，保持其分词方式。 |
| #2925–#2926 | 两个名称统一为“克虏伯D-30 150毫米牵引式火炮”。史料能对上品牌、口径及 D-30 标识，具体年代和底盘仍由游戏原名与可得资料界定。 |
| #3121 | 将“执事”车载反坦克炮括注的 `Porteé` 改为 `Portée`。法国词典给出正确词形，炮术文献中的英语 `portee` 可作对应。 |
| #3308–#3309、#3386–#3387、#3936–#3937 | A-19 在原版全名中被写成 `howitzer`。馆藏与官方资料均认定 M1931/37 为122毫米军属加农炮，三个模型的长短名一并修正炮种。 |
| #3412–#3413 | 罗马尼亚两阵营共用的施耐德1936年式105毫米炮为长身管加农炮。紧邻的 #3416–#3417 斯柯达1934年式150毫米炮确为榴弹炮。 |

史料原文可从[保加利亚军事大学炮兵合刊](https://aadcf.nvu.bg/ap_magazine_issues/AP_1303.pdf#page=20)、[法兰西学术院词形](https://www.dictionnaire-academie.fr/conjuguer/A9P3531)、[美国野战炮兵学校档案](https://cgsc.contentdm.oclc.org/digital/api/collection/p15766coll6/id/178/download#page=8)、[A-19 馆藏](https://ar.culture.ru/en/subject/122-mm-korpusnaya-pushka-obr-1931-37-gg-a-19)及[罗马尼亚国家军事博物馆](https://www.muzeulmilitar.ro/portal-mmn/uploads/2020/09/TRADITIE-ISTORIE-ARMATA.pdf#page=130)核对。

## 待补证

- 6 条需要确认史料与游戏对象的对应。#2911–#2912 的同名 Moti 跨多个山地师使用；#2927–#2928 的斯柯达 37 在游戏是牵引反坦克配属，捷克史料对应的 8 cm 型号为防空炮；#4065–#4066 的瑞士装备 Mod 36 与馆藏 1935 年式的关系仍缺证据。
- #3122、#3168 是两位将领的短名重合。《沙漠之狐》第一次阿拉曼的第30军用 Ramsden，直取苏伊士的第10军用 Lumsden。编辑器将领选择取各自短名，名册和全名能区别。译名定下后应联查 #3123、#3169 和战史 #103。
- 34 条需要补实际界面或配置入口，包括 8 条阵营词、14 条战线极简名、4 条卡牌文本和 8 条零散类型或装备名。已查战线侧栏取全名及指挥机关，战线极简名暂只有词典。查得的阵营回合文字用 `id_faction_turn_` 这条不同的命名路径。

## 复算

在仓库根目录，以 Python 3.14 和项目现有的 PyYAML 运行。

```powershell
python -B -X utf8 UoC2-ZH/reports/text-quality/t2/entities/review.py
python -B -X utf8 UoC2-ZH/reports/text-quality/t2/entities/review.py --findings
python -B -X utf8 UoC2-ZH/reports/text-quality/t2/entities/native_routes.py
```

第一条复算[词条证据索引](evidence.jsonl)，第二条复算逐条判断并比对已有记录。输入指纹包括工作词典 `226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696` 与状态快照 `220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b`。可用 `--ids 3122 3168` 查看个案，`--focus` 输出 64 条，`--remaining` 输出尚无判断的序号，`--game <游戏目录>` 指定另一处同 Build 游戏。显式指定 `--record` 才更新索引或判断文件。

索引中有 1,276 条词条定位到配置定义，1,182 条定位到关卡资源引用，1,154 条具有 E1 确认记录，三组可重叠。引用是配置中的模型标识或文本键，配属可购性、关卡中的启用顺序和实际显示取决于当时条件。部队卡白字取 `unit.name_brief`，蓝字取 `unit.type_brief`。配属首项读 `name_brief`，司令部菜单配属悬停读 `name_full`。第三条命令检查原生字节码中的字段和两处关卡名册，实机显示未验证。
