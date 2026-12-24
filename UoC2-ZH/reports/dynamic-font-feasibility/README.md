# D1 · 部队名称显示

**[Alpha 6 独立试装包](../../release/d1-alpha6/README.txt)已完成[离线验收](stage2/d1-a6-report.md)和[联装实机初验](stage2/TESTS.md#alpha-6-离线验收与复测)。** Windows Steam Build 25892462。基础汉化 [v1.5.2](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/VERSION.md) 已转正，D1 保留 Alpha 6。本分支保留 v1.5.1 实验基线。

[实机记录与验收](stage2/TESTS.md) · [研究依据与复现](stage2/README.md) · [反馈台账](../../../FEEDBACK.md) · [Alpha 1 备用](stage2/d1-alpha-report.md)

## Alpha 6 单行高度与译名规则

单行按同一视觉中心排版，以“近卫第73步兵师”为参照。固定高度后先试原字号，必要时收紧标点、等比缩小。“帝国”和“骷髅”全称共用 17/22 档，略收字距。允许文字覆盖车辆、炮管等边缘。离线筛选时，单行正文与模型的实心交叠不超过模型面积的 4% 和正文面积的 25%。框边、徽章、兵种净距仍须满足 2／3／4 px。双行单独定位，优先上长下短并保持人名完整。

复核译名保留师番号和称号，不另补原文未写的国别序号。原文明示的“加利西亚第1”写入称号。表示部分兵力的部队尾注统一用“（一部）”，与主力、残部、缺编分开。保留战斗群，避免连续括号。译名由基础包提供，增强包只负责显示。

## 同源宋体

**优先保留原版宋体的字形比例，只缩小需要调整的名称。** Alpha 1 在《卡塞林》能显示长名，但“斯滕霍夫”和“半人马”压得太窄。允许标题轻微覆盖模型边缘。验收以整个标题留在信息框内、笔画清楚、番号和兵力状态可辨为准。禁止裁字、挤压副标题或遮掉关键数字。

面板按 100% 和 150% 缩放分别请求 22 和 33 px，增援悬停窗内部均请求 44 px。制作字体时按**完整中文标题**预选档位，等比缩小字形轮廓和进宽，由 [OpenType 整串匹配](stage2/d1-exact-report.md)触发。同名跨兵种共用一套规则，需核查每种已知组合。没有找到让普通资源包按当前窗口余量实时设字号的入口。

### 已核实的字体来源

2026-12-22 将本机 `NotoSerifCJKsc-Bold.otf` 与 [Noto 官方归档](https://github.com/notofonts/noto-cjk/releases/tag/v2017-06-01-serif-cjk-1-1)的[同名文件](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/NotoSerifCJKsc-Bold.otf)逐字节比较，完全一致。字体内部版本为 **Noto Serif CJK SC Bold 1.001**，24,683,284 字节。[本机探针](probe-evidence.json)记录的 SHA-256 也相同。

```text
2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b
```

- v1.5.1 的 5,392 个不同标题共用 662 个字符，原字体全部覆盖。动态警卫队、玩家改名及未来新增标题超出这项统计。
- 原文件是 CFF 格式的 OTF，已有 65,535 个字形，达到 [OpenType 字形计数字段](https://learn.microsoft.com/en-us/typography/opentype/spec/maxp)上限。Alpha 3 保留完整字符映射，移除 887 个日、韩区域专用的未编码备用字形后共有 2,500 个可用位置。成品剩余 631 个。
- 从公开上游取材，派生字体独立命名，保留版权、修改说明和 [OFL 1.1](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/LICENSE)。不替换游戏字体，不改 `strings.yml`。

### 进度与后续

- **A/B 已完成。** 无新增替换的子集保留全部 43,029 个直接映射码位。5,392 个标题在两档缩放下与原版逐像素一致。《卡塞林》五例保留全称，其中三例等比缩小并收紧标点。见[离线验收](stage2/d1-serif-report.md)、[100% 原图](stage2/d1-serif-100.png)和 [150% 原图](stage2/d1-serif-150.png)。
- **Alpha 2 单行版。** 5,271 个标题保留原文，另有 [121 个显示调整](stage2/d1-serif-names.csv)。同一标题按所有已知兵种选择共同档位。见[结果、例外及复现](stage2/d1-serif-alpha-report.md)、[100% 原图](stage2/d1-serif-alpha-100.png)和 [150% 原图](stage2/d1-serif-alpha-150.png)。
- **Alpha 3 全称版。** 5,278 个单行，114 个[双行](stage2/d1-a3-lines.csv)。[验收与复现](stage2/d1-a3-report.md)后试装。第 17 师人名跨行、第 559 师单行偏高，见[两例反馈](stage2/TESTS.md#alpha-3-试装反馈)。
- **Alpha 4 逐名定位。** 保持 Alpha 3 的字号和全称，按完整标题分别选择高度，改动 [24 个断点](stage2/d1-a4-lines.csv)。三种画布各验 10,542 个已知配对。第 17 师的徽章适用范围和模型相交数据见[验收与复现](stage2/d1-a4-report.md)。
- **Alpha 5 兼容部队名称复核稿。** 在 v1.5.1 之外增加 250 个不同标题。合计 5,472 个单行、170 个双行，三种画布各验 10,932 个配对。第 17 师仍在右引号后分行，从 14 档调到 12 档以避开战役徽章。见[验收与复现](stage2/d1-a5-report.md)。增强包不含词典，译文取决于基础包。
- **Alpha 6 统一单行高度。** 以 Alpha 5 的实机反馈为依据，5,657 个单行共用同一纵向位移，158 个双行单独定位。三种画布各验 11,196 个配对。见[结果及复现](stage2/d1-a6-report.md)。
- **实机初验完成。** [复测清单](stage2/TESTS.md)区分联装反馈和待验项目。各试装包互斥，切换语言前撤回。目标栏与司令部见[路线图](../../../ROADMAP.md)。
