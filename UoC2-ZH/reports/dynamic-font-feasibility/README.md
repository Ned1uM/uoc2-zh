# D1 · 部队名称显示

**[Alpha 1](stage2/d1-alpha-report.md) 仅限简中试装。Alpha 2 处于规划阶段。** 研究分支 `D1/enhanced-dynamic-font`，基线为 Windows Steam Build 25892462 和[简中精校 v1.5.1](../../../VERSION.md)。增强包可单独移出，基础包不依赖它。

[实机记录与验收](stage2/TESTS.md) · [研究依据与复现](stage2/README.md) · [反馈台账](../../../FEEDBACK.md) · [安装与撤回](../../release/d1-alpha1/README.txt)

## Alpha 2 计划

**优先保留原版宋体的字形比例，只缩小需要调整的名称。** Alpha 1 在《卡塞林》能显示长名，但“斯滕霍夫”和“半人马”压得太窄。允许标题轻微覆盖模型边缘。验收以整行留在信息框内、笔画清楚、番号和兵力状态可辨为准。禁止裁字、挤压副标题或遮掉关键数字。

游戏按 100% 和 150% 缩放分别请求 22 和 33 px。制作字体时按**完整中文标题**预选档位，等比缩小字形轮廓和进宽，由 [OpenType 整串匹配](stage2/d1-exact-report.md)触发。同名跨兵种共用一套规则，需核查每种已知组合。没有找到让普通资源包按当前窗口余量实时设字号的入口。

### 已核实的字体来源

2026-12-22 将本机 `NotoSerifCJKsc-Bold.otf` 与 [Noto 官方归档](https://github.com/notofonts/noto-cjk/releases/tag/v2017-06-01-serif-cjk-1-1)的[同名文件](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/NotoSerifCJKsc-Bold.otf)逐字节比较，完全一致。字体内部版本为 **Noto Serif CJK SC Bold 1.001**，24,683,284 字节。[本机探针](probe-evidence.json)记录的 SHA-256 也相同。

```text
2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b
```

- 5,392 个不同标题共用 662 个字符，原字体全部覆盖。动态警卫队、玩家改名及未来新增标题超出这项统计。
- 原文件是 CFF 格式的 OTF，已有 65,535 个字形，达到 [OpenType 字形计数字段](https://learn.microsoft.com/en-us/typography/opentype/spec/maxp)上限。需先从独立副本中移除无关字形，为缩放档位腾出空间。源文件相同不能保证重建后的像素、字距和整形行为相同。
- 从公开上游取材，派生字体独立命名，保留版权、修改说明和 [OFL 1.1](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/LICENSE)。不替换游戏字体，不改 `strings.yml`。

### 任务顺序与决策条件

| 步骤 | 完成条件 |
|---|---|
| 1. 验证原版外观 | 先做无缩放规则的简中子集对照。保留必要映射、标点、数字、字距和原字体已有规则。独立包能加载，短名与原版逐像素比对，有差异须定位原因。 |
| 2. 验证长短名切换 | 离线重放《卡塞林》五例，验证短名保持原样、长名等比缩小、切回短名恢复。核查原有 `calt` 与新增规则、空格、前后缀及拆段绘制。若未命中或误伤短名，先停在样本阶段。 |
| 3. 逐名选档 | 按原比例从大到小试排，复核[全部已知配对](stage2/d1-roster-report.md)。优先全称，允许少量模型交叠。只有继续缩小会妨碍阅读时，才复核[已有简称](stage2/d1-alpha-names.csv)，保留身份、层级及兵力状态，排查重名。 |
| 4. 独立验收 | 按[检查清单](stage2/TESTS.md)验证缺字、控件影响、语言限制和撤回。保留基础包与增强包分开安装、撤回的能力。实机证据与模拟结果分列。若同源方案无法满足要求，保留得意黑 Alpha 1 作为对照和备用。 |

本次只登记路线。制作、试装、启动游戏和正式发布按用户后续授权分别执行。目标栏与司令部见[路线图](../../../ROADMAP.md)，不随 D1 改动。
