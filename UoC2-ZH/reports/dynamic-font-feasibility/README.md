# 界面增强研究

[开发规范](../../../DEVELOPMENT.md) · [字体分工](../../../DEVELOPMENT.md#字体与控件) · [回归与验收](../../../DEVELOPMENT.md#回归与验收)

D1、D2 已完成基本开发目标。两项均已随增强 v1.1.0 正式发布。下列试验按当时的输入和证据保存。

**[UI-09 · 固定英文资源原型](fixed-english/README.md)** 24 种计分整句和库尔兰两处目标显示。仅有离线证据，未打包、未实机。[原尺寸对照](fixed-english/comparison.png) · [入口](fixed-english/routes.csv) · [共享回归](fixed-english/shared.json) · [隔离撤回](fixed-english/mount.json)

**[D3 Alpha 3 · 司令部试装包](d3/a3/README.md)** 实际 ZIP 通过六态整目录切换、两轮 D1/D2 回归和三档渲染复核。未安装，待 [UI 150% 实机验收](d3/a3/TESTS.md)。[清单](../../release/d3-alpha3/manifest.json) · [实际回放](d3/a3/cold-load.json) · [字模复验](d3/a3/render.json)

**[D3 Alpha 2 · 司令部详情离线原型](d3/a2/README.md)** 从增强 v1.1.0 的额外目标粗体派生。35 种超宽标题全部入栏，253 种正常标题逐像素不变。完成共享字体、D1、D2 与撤回回归，未实机、未打包。[详情对照](d3/a2/comparison.png) · [35 种标题](d3/a2/all-titles.png) · [字距试验](d3/a2/proportions.png) · [逐名测量](d3/a2/titles.csv) · [六态回放](d3/a2/regression.json)

**[D3 Alpha 1 · 司令部离线研究](d3/README.md)** 查明指挥点和名称在同一行分配宽度，比较统一改字号和两条整名匹配。已确定复用 D2 额外目标粗体，当时的两条规则仅在内存中验证，未出试装包。[原尺寸对照](d3/d3-comparison.png) · [逐项测量](d3/d3-widths.csv) · [数据](d3/d3.json)

**[界面增强 v1.1.0 正式版](v110/README.md)** 配套精校 v1.5.3，已完成六关实测、三关整包撤回抽查和塔林完成态复核。[来源候选](rc11/README.md)与正式 ZIP 逐字节相同。[离线记录](rc11/acceptance.json) · [正式清单](../../release/enhanced-v1.1.0/manifest.json)

**[D2 Alpha 4 · 战役页眉与计分长名称](d2/a4/README.md)** 保留四份字体，修正普罗斯库罗夫页眉的越框，扩大塔林“北欧”师计分行的汉字字面。已离线验证完成划线、图例与独立撤回。见[原尺寸对照](d2/a4/a4-comparison.png)、[三档测宽](d2/a4/a4-widths.csv)和[完整记录](d2/a4/a4.json)。原型已通过 [UI 150% 实机复核](d2/a4/live-test.md)，原型资源收入增强 v1.1.0。

[Alpha 1](d2/README.md) 记录目标与计分分栏，[Alpha 2](d2/a2/README.md) 记录期限留白，[Alpha 3](d2/a3/README.md) 记录字体减重和十项极长名称。各版的离线证据保留原样。

## D1 · 部队名称显示

**[旧版增强 v1.0.0](stage2/enhanced-v1.0.0.md) 与精校 v1.5.3 配套。** Windows Steam Build 25892462，简体中文。按两份实际 ZIP 查词，5,412 个标题和 10,631 个配对完成离线验收，新目录的三项实机对照均通过。[v1.0.0 ZIP](../../release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) · [面板对照](stage2/d1-a7-150.png) · [增援对照](stage2/d1-a7-reinforcement.png)

增强 v1.0.0 沿用 Alpha 7 的字体、补丁和许可。源组合的实机范围保留在[主线实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)，Alpha 6 初验另行归档。各版增强包互斥。D3 尚未进入发行包。主线[兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)维护现行配套。

## 现行排版基准

开启“忽略系统 UI 缩放”，只用 [UI 150%](../../../ROADMAP.md#界面适配与实测) 确定字号、位置、分行和模型遮挡。100% 等其他比例沿用相同排版，保留自动防裁切检查。轻微取整差异不单独阻止交付。增援窗按[现行实机记录](v110/README.md#联装实测)独立验收。

## Alpha 6 单行高度与译名规则

收录的单行标题以“近卫第73步兵师”为参照，共用纵向位移 `YPlacement = -319`。可见上下边界随字号、字形和取整变化。选档先试原字号，必要时收紧标点或等比缩小。“帝国”和“骷髅”全称使用 17/22 档并略收字距。双行单独定位，优先上长下短并保持人名完整。

Alpha 6 归档脚本离线按正文与模型各自 alpha ≥ 128 的像素计算交叠。单行同时限模型面积 4% 和正文面积 25%，双行沿用正文面积 12%。100%、150% 与增援内部画布的框边、徽章和兵种净距下限分别为 2、3、4 px。模型面部、武器和关键数字是否清楚，仍按实机画面判断。

复核译名保留师番号和称号，不另补原文未写的国别序号。原文明示的“加利西亚第1”写入称号。表示部分兵力的部队尾注统一用“（一部）”，与主力、残部、缺编分开。保留战斗群，避免连续括号。译名由基础包提供，增强包只负责显示。

## 同源宋体

**优先保留原版宋体的字形比例，只缩小需要调整的名称。** Alpha 1 在独立剧本《卡塞林》能显示长名，但“斯滕霍夫”和“半人马”压得太窄。验收以整个标题留在信息框内、笔画清楚、番号和兵力状态可辨为准。

部队面板在 150% 请求 33 px，100% 请求 22 px。增援悬停窗在受测两档均以 44 px 绘制标题，再将内部画布缩放到屏幕。制作阶段按[完整标题预选排版](stage2/d1-a7-report.md#选档与原尺寸对照)。OpenType 根据单次整形的完整字形序列触发，含已登记的前导空格别名。同名跨兵种共用规则，选档核查所有已知组合。改译或新增标题须重查命中与宽度。Alpha 7 以最终 v1.5.3-rc.1 词典重新计算范围，[旧稿试排](stage2/TESTS.md#alpha-7-待验范围)仅供比较。部队全名 16800 按实际控件另验。普通资源包无法通过这些规则读取当前窗口余量。

### 已核实的字体来源

2026-12-22 将本机 `NotoSerifCJKsc-Bold.otf` 与 [Noto 官方归档](https://github.com/notofonts/noto-cjk/releases/tag/v2017-06-01-serif-cjk-1-1)的[同名文件](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/NotoSerifCJKsc-Bold.otf)逐字节比较，完全一致。字体内部版本为 **Noto Serif CJK SC Bold 1.001**，24,683,284 字节。[本机探针](probe-evidence.json)记录的 SHA-256 也相同。

```text
2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b
```

- v1.5.1 的 5,392 个不同标题共用 662 个字符，原字体全部覆盖。动态警卫队、玩家改名及未来新增标题超出这项统计。
- 原文件是 CFF 格式的 OTF，已有 65,535 个字形，达到 [OpenType 字形计数字段](https://learn.microsoft.com/en-us/typography/opentype/spec/maxp)上限。Alpha 3 保留完整字符映射，移除 887 个日、韩区域专用的未编码备用字形后共有 2,500 个可用位置。Alpha 3 成品剩余 631 个，Alpha 6 成品剩余 618 个。
- 从公开上游取材，派生字体独立命名，保留版权、修改说明和 [OFL 1.1](https://github.com/notofonts/noto-cjk/blob/32a5844539f2e348ed36b44e990f9b06d7fb89fe/LICENSE)。不替换游戏字体，不改 `strings.yml`。

### 历版记录

- **A/B 已完成。** 无新增替换的子集保留全部 43,029 个直接映射码位。5,392 个标题在两档缩放下与原版逐像素一致。《卡塞林》五例保留全称，其中三例等比缩小并收紧标点。见[离线验收](stage2/d1-serif-report.md)、[100% 原图](stage2/d1-serif-100.png)和 [150% 原图](stage2/d1-serif-150.png)。
- **Alpha 2 单行版。** 5,271 个标题保留原文，另有 [121 个显示调整](stage2/d1-serif-names.csv)。同一标题按所有已知兵种选择共同档位。见[结果、例外及复现](stage2/d1-serif-alpha-report.md)、[100% 原图](stage2/d1-serif-alpha-100.png)和 [150% 原图](stage2/d1-serif-alpha-150.png)。
- **Alpha 3 全称版。** 5,278 个单行，114 个[双行](stage2/d1-a3-lines.csv)。[验收与复现](stage2/d1-a3-report.md)后试装。第 17 师人名跨行、第 559 师单行偏高，见[两例反馈](stage2/TESTS.md#alpha-3-试装反馈)。
- **Alpha 4 逐名定位。** 保持 Alpha 3 的字号和全称，按完整标题分别选择高度，改动 [24 个断点](stage2/d1-a4-lines.csv)。三种画布各验 10,542 个已知配对。第 17 师的徽章适用范围和模型相交数据见[验收与复现](stage2/d1-a4-report.md)。
- **Alpha 5 配旧复核稿 `888df9d`。** 在 v1.5.1 之外增加 250 个不同标题。合计 5,472 个单行、170 个双行，三种画布各验 10,932 个配对。第 17 师仍在右引号后分行，从 14 档调到 12 档以避开战役徽章。见[验收与复现](stage2/d1-a5-report.md)。增强包不含词典，译文取决于基础包。
- **Alpha 6 统一单行高度。** 以 Alpha 5 的实机反馈为依据，5,657 个单行共用同一纵向位移，158 个双行单独定位。三种画布各验 11,196 个配对。见[结果及复现](stage2/d1-a6-report.md)。
- **Alpha 6 联装实机初验。** [复测清单](stage2/TESTS.md)列出日志、截图和实机待验项目。目标栏与司令部见[研究路线](../../../ROADMAP.md)。
