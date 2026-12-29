# 简中 Mod 使用反馈

当前组合为基础精校 [v1.5.3](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-stable-acceptance.md)与界面增强正式版 [v1.1.0](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)，Steam Build 25892462。研究归档保留 v1.5.1 复现基线。处理顺序见[研究路线](ROADMAP.md)，调用与复查依据见主线[本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)。截图未确认的安装指纹、缩放或具体词条不作实测结论。

D1、D2 已随 [v1.1.0](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)正式发布，转入维护和回归。D3 已完成 [Alpha 3 试装包离线验收](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md)，实机尚未开始。

## 界面与排版

| 编号 | 首次反馈版本 | 现象与证据 | 处理状态 |
|---|---|---|---|
| UI-06 · 部队长名 | v1.5.0-rc.2 | 原版已会越界。瓦迪阿卡利特的 10379、10848 应与其他场景的 10375、10845 联查，10379 不得与 10386 混淆。另见[缺编长名](#rc2-部队长名称补充反馈) | P2 · 增强正式版沿用 Alpha 7 的字体和补丁，新组合的 10,631 组配对在三种画布上均通过离线回归。旧组合已实测部队标题、增援与卡牌。新目录加载和《北风行动》的三项对照均[实测通过](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收)。详见[配套反馈](#现行配套反馈) |
| UI-01 · 目标与时限 | 基础精校 v1.1.0-rc.1 | 列宁格勒-诺夫哥罗德战役第二个主目标（ID 1、50 声望）。5947 `id_objective_name_brief_Krasnogvardeysk` 与回合期限重叠。150% 下官方“克拉斯诺伐迪斯克”也重叠，精校“克拉斯诺格瓦尔杰伊斯克”加重 | P2 · [原版对照](UoC2-ZH/reports/v1.5.1-game-test.md)已复现。[D2 Alpha 3](UoC2-ZH/reports/dynamic-font-feasibility/d2/a3/README.md)保留全称，150% 离线名称由 Alpha 2 的 166 增至 180 px，连期限共占 263 / 267 px。Alpha 3 实机开局已确认该目标与期限能分开显示，点击可定位。[Alpha 4](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/README.md)保留其字模，新增页眉及完成划线检查。计分长名与图例高亮已通过[原型实测](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/live-test.md)，[v1.1.0 正式验收](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)已复核柳班长名、期限与分值，转入回归。柳班额外目标、追踪分数及难度期限见[离线参考](ROADMAP.md#d2-离线参考) |
| UI-03 · 方面军 | 基础精校 v1.1.0-rc.1 | 波波夫 3/3，“波罗的海沿岸第2方面军”左侧截断。柏林战役的 4197 与反馈吻合，4190 同译，仅见于堡垒行动名册 | P2 · [D3 Alpha 2](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md)离线将 317 px 收至 225 px，栏宽 228 px。保留全称与 3/3。[Alpha 3 实机清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md)待执行，正式包仍有原问题 |
| UI-09 · 计分固定英文 | v1.5.2 | 追踪分数时，26 条目标在中文短名前后拼出 `Destroy` 或 `Keep … Alive` | P2 · [离线重放](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/localization-trace/计分面板英文拼接.csv)记录同类调用。原组合在塔曼实机确认 `Destroy` 与“消灭”并列。[资源原型](UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)覆盖 24 种计分整串，另验库尔兰原文。尚未实机，正式版未修复 |
| UI-08 · 简报换行 | v1.5.1-rc.2 | 冬季风暴行动形势 7895 在“不太可能实现”后出现大段留白，电报 7894 自动折行拆开“斯大林格勒”。两条均沿用英文 6 个换行（含末尾），官方中文为连续正文。`briefing.yml` 使用 `multiline`，正文字号 14、宽 444 | P2 · 已确认，纳入[长篇正文专项](ROADMAP.md#长篇文本换行与排版优化)。按空白分词复验战役电报、选关侧栏与可进入的独立剧本弹窗 |

### D2 目标与计分复测

- Alpha 3 在 UI 150% 下实测 9 个关卡、10 项重点长名称的开局显示。塔林“北欧”师的计分行字小偏密。普罗斯库罗夫页眉末字越框，撤回 D2 后同一开局仍能复现。
- [Alpha 4 离线对照](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/a4-comparison.png)保留完整标题。塔林计分名称拓宽 11 像素，普罗斯库罗夫页眉距右内框剩 13 像素。这些数值来自离线测量。
- [Alpha 4 实机复测](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/live-test.md)确认两页页眉入框。塔林独立副本在游戏中完成歼灭后，长名称仍偏紧凑，划线与 20/20 分开。柳班定位、地形与移动图例边缘命中正常。只撤回 D2 后原有越框和重叠复现，D1 部队卡不变。
- 塔林完成态仍有 `Destroy`。撤回增强后退出确认标题仍为 `CONFIRMATION`，原版 `config/ui/yml/save_changes.yml` 使用固定英文。前者在独立副本验证显示，后者单独归 R1。编辑器和任务判定继续延期。

### D3 司令部离线观察

- 复用 `UoC2D2Bonus4` 副本，35 种超宽标题均入栏，253 种正常名与原字模相同。D2 的 5,130 组普通与划线对照、另 48 组补空格对照一致。
- UI 150% 下，康斯坦丁内斯库·克拉普斯仍宽 238 px，左裁 10 px。按原生图层顺序离线合成，波波夫等将领姓名下沿有笔画被分隔线覆盖。间距试验会改变标签命中，未采用。UI-07 继续暂缓。
- 三辆卡车的指挥范围提示在原版多行控件中把右括号单独排到下一行。选择器 NW 存在边缘风险，尚未实机确认。见[关联窗口](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md#独立入口)。

## 已处理与暂缓

| 编号 | 版本与场景 | 核查结果及决定 |
|---|---|---|
| UI-05 · 缺编 | v1.5.0-rc.2，部队短名 | v1.5.1 已将 32 个独立减号标记统一为“（缺编）”，保留其他括号与数值负号 9258。[编制依据](https://rdl.train.army.mil/catalog-ws/view/100.ATSC/CD4DFE54-1C0B-43D9-B8BA-B869F10E6561-1739243205786/FM1_02x2.pdf#page=31) · [瓦迪阿卡利特 14796 实测通过](UoC2-ZH/reports/v1.5.1-game-test.md)。长名另归 UI-06 |
| UI-04 · 工事参数 | v1.5.0-rc.2，防御方装甲加成 | 截图显示 `entr`。战斗与登陆逻辑直接传 `entr` 或 `fort` 给 9984，跳过 10051／10052。`fort` 未实测。暂缓，保留两个动态参数。静态证据归入 [R1](ROADMAP.md#r1-深层汉化可行性研究) |
| UI-07 · 将领姓名 | v1.5.0，英军第1集团军，3977，关联 4302／4596 | “安德森”下沿贴分隔线，用户确认原版也截断。暂缓，保留姓名及布局 |

## rc.2 部队长名称补充反馈

v1.5.1-rc.2 截图中“步兵师（摩托化）（缺编）”左端番号被裁掉，未显示关卡和完整番号。可能对应 13211、12409、14018，三条均在斯大林格勒战役的冬季风暴行动出现。先查第6集团军（被围）及古姆拉克、会合目标附近。旧版宽度估算不作为实机判据。

## 现行配套反馈

原组合实机测试使用 v1.5.3-rc.1 与 Alpha 7。部队和司令部增援实测均可从列表左右边缘点击进入部署。卡牌翻面、已用卡回收及未用卡声望结算已按实机记录核对。增强 v1.0.0 已通过离线加载及隔离撤回。《北风行动》新目录的单装、联装和独立撤回实测通过。[原组合实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md) · [v1.0.0 验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)

[增强 v1.1.0](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)已实测两类增援的浮窗、点击与部署。仅装基础包或只用增强 v1.0.0 时，目标与时限仍可能重叠。两版增强的司令部详情均沿用原排版。任务目标判定和编辑器布局延期。

## 如何记录

合并同版本、场景和键的重复反馈。按[150% 基准](ROADMAP.md#界面适配与实测)复测，记录 Build、基础包与增强包版本、实际窗口、UI 缩放、忽略系统缩放开关、复现步骤和画面差异。增援窗单列实际显示及点击范围。来自其他配置的反馈保留原设置，无需切档补图。关联来源、状态、修复提交和原场景复测结果。仅保留脱敏证据。登记不授权开发或安装。

P0 为崩溃、无法加载或大面积缺文。P1 为影响决策的条件、数值、否定或严重遮挡。P2 为术语与排版，P3 为历史考证与文风。区分待复现、已确认、已修复待验证、已验证和暂缓，暂缓或关闭不计作修复。
