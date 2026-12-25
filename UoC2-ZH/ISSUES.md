# 复核与验收清单

1. [待裁决项](reports/questions.csv)按序号定位，已保留的暂译查[版本页](../VERSION.md)的随包清单。部队缩写用 `tools/unit_contexts_152.py --ids <序号>`追查关卡、阵营和主单位类型。unit_refs.json 的类型数组可能含配属分队。
2. [风险线索](reports/screening.csv) 按原文和译稿数字串、拉丁字母、与官方中文相比的最长行宽筛选。中文数词、罗马数字、日期次序、快捷键和专名均可能触发。逐项判读后再改稿。
3. [格式差异](reports/format.csv) 仅对已定义的字段、控制符、换行数及末尾换行负责。软换行的语义位置、界面字宽、图片内文字、未进入本地化表的硬编码仍需另验。
4. 用[调用索引](reports/localization-trace/)检查动态提示、共用键和最终显示路径。计分固定英文、9984 工事参数与缺键分开记录。引用缺失不能作为删词依据。
5. 游戏内问题及暂缓事项见[反馈台账](../FEEDBACK.md)。各版验收范围见[版本页](../VERSION.md)。联装证据按报告所列版本组合和实际观察引用。

## 专名核查入口

- [同类军事专名复核](reports/v1.5.3-military.md)已合入候选。11431、比军斜线编制、MD 与山地模型、KN 和 RV 等疑点保留，22 条旧暂译继续单列。见[新组合复测顺序](reports/v1.5.3-rc.1-acceptance.md#实机复测顺序)。
- [卢森堡旅游局的 Our 河资料](https://www.visitluxembourg.com/place/the-our) 用于区分河名与英语代词。
- [意大利国防部海军档案](https://www.difesa.it/assets/allegati/43025/archivio_della_marina.pdf#page=87) 用于 Supermarina 的机构语境。
- [瑞典广播电台对 Hakkaa päälle 的说明](https://www.sverigesradio.se/artikel/hakkaa-paalle-ar-ett-gammalt-finskt-krigsrop-fran-1600-talet) 用于芬兰语呼号。
