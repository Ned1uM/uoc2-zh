# 《统一指挥 II》界面增强研究路线

全项目阶段、版本及优先级以[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)为准。调用链、资源字段、离线证据和复查工具统一维护在主线[本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)。本页记录研究分支的方案及验收边界，具体执行以[项目状态](PROJECT_STATUS.json)及用户授权为准。

## 阶段与交付条件

《统一指挥 II》简体中文精校维护译文。《统一指挥 II》简体中文界面增强维护显示资源。两包独立编号、配套发布，各自安装、撤回和验收。增强包依次纳入 D1、D2、D3。按[主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)维护版本与[兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)。

| 增强版本规划 | 范围与交付条件 |
|---|---|
| v1.0.0 | 仅收录 D1，配套精校 v1.5.3。已通过[离线复验与《北风行动》三项实机对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)，从 v1.0.0-rc.1 原样转正 |
| v1.1.0 | [正式版](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)合并 D1 和 D2。实际 ZIP 通过三档离线验收、UI 150% 六关实测和三关整包撤回抽查，由 v1.1.0-rc.1 原样转正 |
| v1.2.0 | 计划加入 D3。[Alpha 3 试装包](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md)通过三档离线验收。下一步须先获准安装，再按 [UI 150% 清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md)实测并对照撤回。未制作候选版 |
| v1.3.0 | 配合基础包的正文排版，完善所需界面资源 |

[UI-09 固定英文离线原型](UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)在正式 D2 资源的副本上验证，另查库尔兰目标。未指定发行版本，不改变 D3 试装内容或 v1.2.0 计划。下一步先决定是否做独立试装，再谈合入。按[场景验证流程](DEVELOPMENT.md#从真实场景验证改进)安排新实验。

[当前下载与配套](README.md)由两包的版本标签定位。历史 Alpha 标签、制品、清单和测试记录原样归档。正文更新未影响增强项，可复核沿用已发增强版本。改部队名称须重新核验 D1。任务目标判定和编辑器布局延期，见[主线实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)。

## 方案 B 与推进顺序

D1、D2 已转入维护与回归。面板 YAML 为指定字段接入字体，中文专用 CSS 处理普通窗口。D3 的[开发规范](DEVELOPMENT.md#d3-字体复用)规定共享字体的来源、修改范围与撤回方法。

| 专项 | 路径与验收重点 |
|---|---|
| D1 · UI-06 部队名称 | 正式组合已按实际词典回归 10,631 组标题与兵种配对。完整保留 Alpha 7 的字体与面板补丁，已[实测单装、联装及单独撤回](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收) |
| D2 · UI-01 目标与计分 | [Alpha 1](UoC2-ZH/reports/dynamic-font-feasibility/d2/README.md)分开处理四类正文，[Alpha 2](UoC2-ZH/reports/dynamic-font-feasibility/d2/a2/README.md)收紧回合留白，[Alpha 3](UoC2-ZH/reports/dynamic-font-feasibility/d2/a3/README.md)让六项样式共用四份字体，优化十个极窄标题。[Alpha 4](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/README.md)把页眉纳入同一套字体，重点复核塔林“北欧”师、普罗斯库罗夫页眉、完成划线及地图图例。地图有目标时优先读 5947，改 5947 会影响地图，即使保留 1667。5947 现译、城市键 1667 和独立里程碑 8990 均保留 |
| D3 · UI-03 司令部 | [Alpha 1](UoC2-ZH/reports/dynamic-font-feasibility/d3/README.md)定位 35 种超宽标题。[Alpha 2](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md)在 `UoC2D2Bonus4` 副本中整名适配全部 35 种，253 种正常标题保持原样。[Alpha 3](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md)沿用上述受测字模，改用实际试装 ZIP 复验。实机先核对 2B 和 1JA，再查同系列、空姓名、两类增援与撤回。保留将领行布局，选择器和浮窗只作观察 |

### D2 离线参考

对期限为正且未设 `no_length_modification` 的 `take_by_turn`、`take_hold` 目标，`game.yml` 的难度修正为简单 +2、普通 +1，经典和困难均不加。列宁格勒-诺夫哥罗德的主目标 1 因此可显示第 **2、3、4** 回合，柳班进攻战的额外目标 4 为第 **12、13、14** 回合。列宁格勒资源值 2 与早期[实机记录](UoC2-ZH/reports/v1.5.1-game-test.md)所载第 4 回合相容。

下表以同 Build 的 SDL_ttf 在 UI 150% 离线复现，单位为像素。数值包含当前显示的期限及分值栏。两关均保留“克拉斯诺格瓦尔杰伊斯克”全称。Alpha 3 实机开局已覆盖九关十项长名称。Alpha 4 保持这两关的名称与期限字模，另给计分行增加 12 像素空间，已用塔林独立副本实测极长名称的完成态。

| 场景与显示路径 | v1.5.3 配 D1 | Alpha 1 | Alpha 2 | Alpha 3 | Alpha 4 | 可用宽度（Alpha 3 → 4） |
|---|---:|---:|---:|---:|---:|---:|
| 列宁格勒-诺夫哥罗德 · 主要目标与期限 | 378 | 245 | 249 | 263 | 263 | 267 → 267 |
| 柳班进攻战 · 额外目标标题、说明各一行 | 231、232 | 231、232 | 231、232 | 231、232 | 231、232 | 各 267 → 267 |
| 列宁格勒-诺夫哥罗德 · 未完成时追踪分数 | 418 | 311 | 311 | 316 | 316 | 337 → 349 |
| 柳班进攻战 · 未完成时追踪分数 | 430 | 323 | 323 | 328 | 328 | 337 → 349 |

Alpha 2 收紧了期限留白。Alpha 3 沿用这套时限字形，仅将目标面板左右边距各减少 6 像素，计分栏和图例位置不变。上述地名在主要目标中从 166 增至 180 像素，计分中从 173 增至 178 像素。见[十个标题对照](UoC2-ZH/reports/dynamic-font-feasibility/d2/a3/a3-comparison.png)。

Alpha 4 扩大计分页可用宽度。塔林计分行的名称从 271 增至 282 像素，满分 20/20 前余 12 像素。普罗斯库罗夫页眉从超过内框 19 像素变为框内余 13 像素。地图图例也使用计分页的侧边距，已实测地形双栏和移动图例的边缘命中。[实机对照](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/live-test.md) · [原尺寸对照](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/a4-comparison.png) · [离线证据与复测入口](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/README.md)

追踪分数由 `score.yml` 的 `objective_font` 和 `objective_font_turns` 分别控制名称和期限，另查已完成状态及分值。UI-09 的 26 条记录由计分函数拼接 `Destroy` 或 `Keep … Alive`，保留共用短名。显示层原型仅限 24 种计分整串，程序模板仍归 [R1](#r1-深层汉化可行性研究) 规划。[目标、计分与地图调用依据](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 界面适配与实测

沿用[主线标准](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#界面适配与实测)。开启“忽略系统 UI 缩放”（`ui.ignore_system_ui_scaling: true`），**D1、D2、D3 统一以 UI 150%（`ui.scale: 150`）作为唯一设计与常规实机验收基准**。同一控件随界面等比缩放，字号、位置、字距、分行和容许遮挡共用一套规则。

- **面板。** 同一 Build、场景和窗口下观察文字与模型的相对位置。记录实际窗口尺寸与 UI 设置，对照基础包单装、配套联装和实机独立撤回，必要时补官方中文对照。不要求玩家切换缩放或分辨率重复测试。
- **离线。** 保留 100% 等其他比例的自动检查。取整引起的微小间距差异不单独阻止交付。出现实际裁切、缺字或遮挡关键信息时定位原因，有具体反馈再按原配置复现。Alpha 6 归档脚本的多画布检查保留用于复现。
- **增援。** 44 px 为内部绘字字号。仍在 150% 下按已纳入的专项单独核对部队和司令部增援的最终显示、屏幕边缘裁切与点击区。见[两类增援实测](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#联装实测)及[反馈台账](FEEDBACK.md)。

## 全量文本长度排查计划

基础包 v1.5.3-rc.1 从 [118 条修订和 10 条补缺](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/recheck-152/README.md)出发，扩到同类军事专名专项。[旧稿试排](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/recheck-152/fit.md)的 24 个名称键、16 个未命中短名键和 15 个标题是原草稿范围，按冻结的 v1.5.3-rc.1 重算后，实际变更 201 个短名键，新增 163 个完整标题。

基础包 v1.6.0 分为 E1 全量排查、E2 长篇正文、E3 交互界面、E4 字幕与特殊文本。v1.7.0 史实、v1.8.0 机制与文体、v1.9.0 综合验收及 v2.0.0 远期目标由主线维护。[全量排查](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#全量文本长度排查计划) · [阶段与交付条件](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#阶段与交付条件)

## 长篇文本换行与排版优化

UI-08 随主线[长篇文本换行与排版优化](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#长篇文本换行与排版优化)处理。先核对《冬季风暴行动》7894 电报与 7895 形势说明各自的控件和入口。150% 下简报弹窗正文名义宽 666 px，战役选关侧栏正文名义宽 414 px。战役开场弹窗移除形势说明，独立剧本分支保留该区域，实际关卡入口仍需核实。按控件整理普通正文断行，保留语义分段、列表、变量和控制符。换行替换成空格仍保留同样的分词边界，以 SDL_ttf 离线测宽，两个样本连写后在弹窗均由 6 行变 5 行，7895 在侧栏仍为 8 行。[控件与复现资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

UI-04 与 UI-07 保持暂缓。22 条暂译和后续考证按[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)处理。

## R1 深层汉化可行性研究

此项仅列入长期规划，评估普通资源限制、解决途径、跨版本兼容性和维护成本，保留调用依据及未验项。范围包括计分面板英文拼接的 26 条记录、战斗工事 `entr` 和 `fort` 参数、编辑器初始 `Select Nationality` 及后续覆盖、运行时动态字号，以及跨时期复用同键。R1 不开发运行时补丁，也不阻塞基础包和增强包独立验收与发版。[主线 R1](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#r1-深层汉化可行性研究) · [调用证据](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)
