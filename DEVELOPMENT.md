# 界面增强开发规范

2026-12-27 更新。适用于 Windows Steam Build 25892462 简体中文。开发按专项管理，交付时每个增强版本只有一个 `UoC2-ZH-Enhanced` 目录。当前词典为[精校 v1.5.3](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/release/v1.5.3/manifest.json)。

## 当前分工

**D1、D2 转入维护与回归。[D3 Alpha 3](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md)试装包已通过离线验收。** 当前正式增强包只含 D1、D2。试装包尚未安装和实机验证。

| 专项 | 已有成果 | 后续处理 |
|---|---|---|
| D1 部队标题 | [增强 v1.0.0 正式版](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)已完成单装、联装和撤回对照。v1.1.0 沿用完整部队名称、统一单行高度和长称号分行 | 保持字体与单位面板补丁。部队名、兵种或配对关系变化时重算配对，复核模型、徽章和副标题 |
| D2 目标与计分 | [Alpha 4 原型](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/live-test.md)的已验资源与 D1 一同收入[增强 v1.1.0 正式版](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)。已实测完成态和整包撤回 | 修改字体时复查长名、页眉、计分与图例。交付前再核对两类增援和整体撤回 |
| D3 司令部 | 从增强 v1.1.0 的额外目标粗体派生，[35 种超宽标题](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/all-titles.png)三档均入栏，正常名保留原字模 | 等待安装确认。按 [UI 150% 清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md)实机对照。增强 v1.2.0 仍在规划 |

[双包兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)面向玩家。[项目状态](PROJECT_STATUS.json)分别保留正式版、候选版和研究阶段。[发布清单](RELEASE_CHECKLIST.md)按实际交付范围验收。

## 从真实场景验证改进

1. **先看收益。** 先查能影响判断的机制用语和反复可见的英文、遮挡。复用主线本地化追踪与 E1，写明关卡、阵营、开关、状态和最终绘制串。区分资源中存在、能够送到绘制函数、实际可见三种情况。没有入口证据时，列为待查。
2. **先交小样。** 在精校与增强正式配套上离线复现，以 UI 150% 并列展示原样、改后及不应改变的例子。先判断动作、名称、数字、可读性和安装代价。无明显收益就停止扩展，记录局限。涉及机制时回到判定条件核实，不能靠译名推断玩法。
3. **按影响面复验。** 单条正文查共用位置、实参、格式和断行。改部队名复验 D1。改共享字体先追踪全部使用者，再跑下方对应的完整矩阵及撤回。无关检查可注明输入指纹和沿用依据。版本交付仍按[发布清单](RELEASE_CHECKLIST.md)独立验收，原型结果不得直接继承为试装或发行结论。

### 固定英文的资源适配

[UI-09 原型](UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)以计分面板为主，另查库尔兰两处同名。只在实际使用的字体上处理单次排字中的完整字形序列。禁止全局替换单词、子串或单字符。共用短名、番号、条件和原始输入保持原样。带动作的标题不叠加动词，缺动作的标题按模型补齐。检查前后缀、大小写、补空格、左右邻文、同名跨控件和未命中时的原版效果。无上下文可分且语义相冲时放弃该规则。

每次游戏、词典、排版引擎或共享字库升级，先重建入口表，核对整串及新旧字库指纹。按实际字号验普通、完成和失败、同排期限与分值、页眉、未改名称和两种撤回。官方新增可译模板时优先迁回词典。此项不改程序字符串，也不授权运行时开发、试装或发布。

## 字体与控件

五份字体来自 Noto Serif CJK SC，使用各自的 OpenType 整名规则。每份保留 43,029 个直接映射码位。文件名中的数字标记来源实验版本，发行版本看清单。

| 当前文件 | 使用位置 | 修改时联查 |
|---|---|---|
| `UoC2D1Serif7-Bold.ttf` | D1 单位面板的 `unit_font` | 单行位置、双行断点、兵种与增援内部画布 |
| `UoC2D2Obj4-Bold.ttf` | D2 主要目标、目标页副标题 | 地名、期限及同名字符串 |
| `UoC2D2Bonus4-Bold.ttf` | D2 额外目标名。D3 指定复用此粗体 | 额外目标正常与划线状态、司令部整名、普通名和占位文本 |
| `UoC2D2Info4-Regular.ttf` | D2 额外目标说明、计分期限 | 动态说明、回合数、邻行间距 |
| `UoC2D2Score4-Bold.ttf` | D2 计分名称、目标页和分数页的战役标题 | 长名称、页眉、分值和完成划线 |

以[增强正式清单](UoC2-ZH/release/enhanced-v1.1.0/manifest.json)中的文件名、来源和 SHA-256 为准。D1 为双行标题扩大了行高，三档各有 13 个司令部名称的墨迹发生变化。D2 三份粗体在相同字号下绘制 288 个原始司令部名称及占位名时，均与游戏原字体逐像素一致。因此 [Alpha 1](UoC2-ZH/reports/dynamic-font-feasibility/d3/README.md)选用额外目标粗体。Alpha 2 保留其 54 个查找表的顺序，只在原有 `calt` 末尾接入 35 个整名的替换规则。全字体增加 171 个不直接映射字符的字形。

## D3 字体复用

1. **从受测资源派生。** 从配套 ZIP 校验 `assets/fonts/UoC2D2Bonus4-Bold.ttf`，在工作副本上追加规则，保留 D2 已有的 OpenType 查找顺序、字重、原行高度量、字符覆盖、版权及 OFL 许可。D1 的字体、位置和分行规则保持独立。沿用同一份粗体，不额外分发第六份完整字体。
2. **限定命中范围。** 在 `config/ui/css/hq_sheet_chi.css` 只给 `#hq_name` 指定共享字体族 `UoC2D2Bonus4`，沿用粗体和设计字号 20。若未来版本更新族名，同步检查内嵌名称、文件名、D2 的 `bonus_name_font` 和 D3 的 `font-family`。普通控件和其他语言沿用原路径。中文专用 CSS 的语言隔离仅对该窗口规则成立，整个增强包仍限定简体中文。
3. **只缩小超宽整名。** 先用名册全名，空时取短名，保留译文和番号。按完整显示字符串匹配，保留正常名称的原字形、基线及字号。共用字体无法区分两个控件传入的完全相同文本。若新规则影响 D2 或普通名，先隔离冲突并记录样本，在解决前保留上一版受测资源。
4. **保持指挥点布局。** 保留 `cp_remaining`、`cp_total` 和 `general_name` 的字号与指挥点命中框。将领只取短名，空值留空。原版使用模板文本先确定布局，更换指挥点数值不会重新分配名称宽度。名称、将领、分隔线和指挥点要在同一画面复核。
5. **区分独立入口。** 选择器读极简名，增援列表读短名，增援悬停标题只读全名。分别记录测量与实际可见性。调整详情样式不会同时修复选择器或增援。将领人选、H1 史实补全和 R1 程序拼接均不属于这次排版工作。

[Alpha 1 的 14 px CSS](UoC2-ZH/reports/dynamic-font-feasibility/d3/hq_sheet_chi.css)会缩小 253 个正常标题，仍有一条超宽。[Alpha 2 样式](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/hq_sheet_chi.css)只声明字体族。标题下外边距 −3 个设计像素的对照会把 150% 将领行上移 4 像素，分隔线不再盖住笔画，但标题与将领的标签框交叠 1 行。按 UI-07 保留原间距。

## 回归与验收

常规设计和实机采用 UI 150%，开启“忽略系统 UI 缩放”。100% 和 200% 做离线防裁切检查。下面的数字来自当前 Build 和版本。游戏或词典更新时须从新输入重新统计，保留范围差异。

| 检查 | 当前基准和判据 |
|---|---|
| D3 全量标题 | 303 个基础场景和 108 个变体，2,028 条出场记录。288 种不同标题中 35 种超宽、253 种正常。复查 35 种长名的实际字面和裁切，普通名做逐像素对照。加入 `VII US` 占位、负左边距补空格、前后缀、短名与长名来回切换 |
| 两个极端样本 | UI 150% 栏宽 228 px。[波罗的海沿岸第2方面军、南斯拉夫人民解放军第1集团军](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/proportions.png)原宽 317、407 px，现宽 225、226 px。墨迹高度由 Alpha 1 的 20、16 px 提至 26、22 px。对照字距、字面比例、番号与位置 |
| 将领与指挥点 | 270 个将领短名及无将领样本。单列宽 238 像素的“康斯坦丁内斯库·克拉普斯”。核对 3/3、9/9、0/-、压制提示、选中部队与选中司令部。几何交叠和实际遮挡分开记录 |
| D2 共享粗体 | 按[原始与副本对照](UoC2-ZH/reports/dynamic-font-feasibility/d3/d3_carriers.py)比较 855 个额外目标名的普通和划线状态，三档共 5,130 组，另查每档 16 个补空格状态。任何整名规则增删都要重跑，检查同名、近似名和同一字符串在不同窗口的变化 |
| D2 面板 | 复查页眉、主要与额外目标、说明、期限、分值、完成划线及图例高亮。用[原型证据](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/README.md)、[候选离线证据](UoC2-ZH/reports/dynamic-font-feasibility/rc11/acceptance.json)和[正式验收](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)区分覆盖范围 |
| D1 维护 | 核对原字体与单位补丁指纹。按新组合回放 5,412 个部队标题和 10,631 组标题与兵种配对，另查增援窗最终显示、边缘裁切与点击区域 |
| 跨窗口 | 选择器复查 NW，增援列表与提示复查德国非洲军、空全名和 10 MP 的右括号独占一行。UI-04、UI-07 暂缓，UI-09 仅有离线原型 |

**当前证据的边界。** [Alpha 2](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/a2.json)实测 35 条规则使共享字体增加 44,712 字节，DEFLATE 9 压缩后增加 34,892 字节。Alpha 3 沿用其字体与样式，另更新试装说明。[实际 ZIP](UoC2-ZH/release/d3-alpha3/manifest.json)比增强 v1.1.0 增加 35,206 字节。[六态回放](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/cold-load.json)按整目录换包复验两种撤回。[渲染结果](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/render.json)与 Alpha 2 一致。屏幕效果、真实鼠标操作及游戏内撤回均待实测。

## 撤回与交付

- **开发时单独撤回 D3**　移出 D3 专属 CSS，恢复所用基线的原始 D2 粗体和相关引用，按清单核对全部成员，复验 D1、D2。只移出 CSS 会留下共享字体中的规则，删除共享字体会破坏 D2。
- **玩家退回上一版**　退出游戏，将整个增强目录移到加载目录外，再解压已验旧版。只保留汉化时，移出整个增强目录即可。按[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)选用配套词典。
- **新版本验收**　从实际 ZIP 核验基础单装、联装和整体撤回。记录共享字体的来源与新指纹、选择器、许可、成员增量和成包体积。实机另行授权。已发 ZIP、清单、研究快照和标签均原样保存。本规范不触发构建、安装或版本晋升。

## 复现入口

| 需要核对的内容 | 入口 |
|---|---|
| 旧版 D1 单项增强 | [v1.0.0 复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md#复现) |
| D1、D2 正式组合 | [v1.1.0 复验](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#复现) · [来源候选离线复现](UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md#复现) |
| D3 两条整名规则与各窗口测量 | [Alpha 1 复现](UoC2-ZH/reports/dynamic-font-feasibility/d3/README.md#复现) · [逐名测量](UoC2-ZH/reports/dynamic-font-feasibility/d3/d3-widths.csv) · [离线对照](UoC2-ZH/reports/dynamic-font-feasibility/d3/d3-comparison.png) |
| D3 全量离线原型 | [Alpha 2 复现](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md#复现) · [逐名三档数据](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/titles.csv) · [详情对照](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/comparison.png) · [两种撤回](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/regression.json) |
| D3 试装包 | [Alpha 3 实际 ZIP 验收](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md#复现) · [UI 150% 测试清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md) · [入口与阵营](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/routes.json) |
