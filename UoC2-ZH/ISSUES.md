# 复核与验收清单

1. [存疑项](reports/questions.csv) 按序号定位。部队缩写优先查同关卡长短名和真实阵营。unit_refs.json 的类型数组也可能含配属分队，不能单凭第一项判断编制。关注 Metaxas、特殊单位代号、异拼地名、AI 编辑器字段 Move Empty 和 Beam。
2. [风险线索](reports/screening.csv) 按原文和译稿数字串、拉丁字母、与官方中文相比的最长行宽筛选。中文数词、罗马数字、日期次序、快捷键和专名均可能触发。逐项判读后再改稿。当前已核查部分经验值、补给、移动和教程提示。
3. [格式差异](reports/format.csv) 仅对已定义的字段、控制符、换行数及末尾换行负责。软换行的语义位置、界面字宽、图片内文字、未进入本地化表的硬编码仍需另验。
4. 复核完成后再构建独立包和 ZIP，解压复查。候选目标为 %LOCALAPPDATA%\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml。安装前重新盘点同名包、创意工坊及其他 chi 覆盖，列明写入路径和备份方案，取得第二次确认。当前未安装，未启动游戏，未实测加载、显示及卸载。

## 专名核查入口

- [卢森堡旅游局的 Our 河资料](https://www.visitluxembourg.com/place/the-our) 用于区分河名与英语代词。
- [意大利国防部海军档案](https://www.difesa.it/assets/allegati/43025/archivio_della_marina.pdf#page=87) 用于 Supermarina 的机构语境。
- [瑞典广播电台对 Hakkaa päälle 的说明](https://www.sverigesradio.se/artikel/hakkaa-paalle-ar-ett-gammalt-finskt-krigsrop-fran-1600-talet) 用于芬兰语呼号。
