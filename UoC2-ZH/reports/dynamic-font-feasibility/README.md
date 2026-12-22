# D1 · 部队名称显示

**[Alpha 1](stage2/d1-alpha-report.md) 仅限简中试装。[Alpha 2](stage2/d1-serif-report.md) 已完成 A/B 离线原型，尚无安装包。** 研究分支 `D1/enhanced-dynamic-font`，基线为 Windows Steam Build 25892462 和[简中精校 v1.5.1](../../../VERSION.md)。基础包可独立使用。

[实机记录与验收](stage2/TESTS.md) · [研究依据与复现](stage2/README.md) · [反馈台账](../../../FEEDBACK.md) · [安装与撤回](../../release/d1-alpha1/README.txt)

## Alpha 2 同源宋体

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

### 进度与后续

- **A/B 已完成。** 无新增替换的子集保留全部 43,029 个直接映射码位。5,392 个标题在两档缩放下与原版逐像素一致。《卡塞林》五例保留全称，其中三例等比缩小并收紧标点。见[离线验收](stage2/d1-serif-report.md)、[100% 原图](stage2/d1-serif-100.png)和 [150% 原图](stage2/d1-serif-150.png)。
- **C 待授权。** 先评估 100% 小字号和模型交叠，再按[全部已知配对](stage2/d1-roster-report.md)逐名选档，核算剩余字形位置。只有继续缩小会妨碍阅读时才复核[已有简称](stage2/d1-alpha-names.csv)，保留身份、层级及兵力状态，排查重名。
- **独立包与实机待授权。** 按[检查清单](stage2/TESTS.md)验证缺字、控件影响、语言限制和撤回。保留 Alpha 1 备用。目标栏与司令部见[路线图](../../../ROADMAP.md)，不随 D1 改动。
