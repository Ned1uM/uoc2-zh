# 《统一指挥 II》简体中文精校

适用于 Windows Steam Build 25892462 的简体中文（`chi`）。**只需汉化就下载基础包。需要改善部队长名称显示，可加装界面增强正式版。希望同时改善目标和分数页，可选增强候选版。**

| 最新配套下载 | 内容 | 验收记录 |
|---|---|---|
| [简体中文精校 v1.5.3 · 正式版 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) | 修订 297 条译文，补齐 10 个缺键 | [清单](UoC2-ZH/release/v1.5.3/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.3-stable-acceptance.md) |
| [简体中文界面增强 v1.1.0-rc.1 · 候选版 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.1.0-rc.1/UoC2-ZH/release/enhanced-v1.1.0-rc.1/UoC2-ZH-Enhanced-v1.1.0-rc.1.zip) | 整合 D1 部队标题和 D2 目标、时限与计分排版 | [清单](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0-rc.1/UoC2-ZH/release/enhanced-v1.1.0-rc.1/manifest.json) · [离线验收，待实机对照](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0-rc.1/UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md) |
| [简体中文界面增强 v1.0.0 · 正式版 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.0.0/UoC2-ZH/release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) | D1 部队标题自动缩放和分行，不含词典 | [清单](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/release/enhanced-v1.0.0/manifest.json) · [正式版验收](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md) |

**两种增强包只选一个。** 试用 v1.1.0-rc.1 时，保留精校 v1.5.3，先移出整个旧增强目录再解压。继续使用正式组合时，已装精校 v1.5.3-rc.1 和增强 v1.0.0-rc.1 的玩家无需重装。增强正式版 ZIP 内的 `README.txt` 仍标注 v1.0.0-rc.1。使用 D1 Alpha 7 的玩家请先退出游戏，将 `UoC2-ZH-D1-Alpha7` 整个移出加载目录，再安装正式增强包。

## 版本兼容表

| 基础包 | 界面增强 | 使用范围 |
|---|---|---|
| v1.5.3 | 不安装 | 可单独使用。原版字体下部分长名称仍可能越框 |
| v1.5.3 | **v1.1.0-rc.1（D1、D2）** | **候选配套**。[实际 ZIP](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0-rc.1/UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md) 已离线验证单装、联装和整包撤回。原型有实机记录，候选包待实测。只需 D1 时选增强正式版 |
| v1.5.3 | **v1.0.0（D1）** | **当前正式配套**。[《北风行动》实测](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)完成单装、联装和独立撤回。离线核对 5,412 个标题、10,631 组标题与兵种配对 |
| v1.5.3 | v1.0.0-rc.1（D1） | [来源候选](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0-rc.1/UoC2-ZH/release/enhanced-v1.0.0-rc.1/manifest.json)与正式增强包的 ZIP 指纹相同 |
| v1.5.3-rc.1 | D1 Alpha 7 | [原组合实机记录](UoC2-ZH/reports/v1.5.3-game-test.md)覆盖代表标题、两类增援的边缘点击与部署、卡牌结算 |
| v1.5.3 或其来源候选 | D1 Alpha 6 及更早 | 未适配 163 个新标题，请勿混装 |
| v1.5.2 | D1 Alpha 6 | [历史组合](UoC2-ZH/reports/v1.5.2-stable-acceptance.md)仅有联装初验，旧版下载见[版本记录](VERSION.md) |

两包[独立编号、配套发布](VERSION.md#版本规则)，可单独安装与撤回。核对[完整指纹](VERSION.md#当前配套)时，请同时看游戏 Build 和基础词典版本。开启“忽略系统 UI 缩放”时，常规实测采用 UI 150%。[标题对照图](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png)和[增援内部画布](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-reinforcement.png)均为离线绘制。

## 安装与卸载

1. 完全退出游戏，检查创意工坊和本地已有的中文包及单位、目标、计分面板补丁。把要替换的旧目录移至 `%LOCALAPPDATA%\.uoc2\_packages` **之外**。只在原处改名仍可能被加载。
2. 从上表下载安装包，分别解压到 `%LOCALAPPDATA%\.uoc2\_packages`。请勿下载仓库源码包。两个目录应当并列，解压后核对以下相对路径。
   - 基础词典 `UoC2_ZH_Proofread\localization\chi\strings.yml`
   - 增强面板 `UoC2-ZH-Enhanced\config\ui\sheets\unit.patch.yml`
   - 增强字体 `UoC2-ZH-Enhanced\assets\fonts\UoC2D1Serif7-Bold.ttf`
   - 增强 v1.1.0-rc.1 还应在同一 `sheets` 目录中看到 `objective.patch.yml` 和 `score.patch.yml`，`fonts` 目录中共五份字体。
3. 从 Steam 启动简体中文，核对菜单和单位面板。使用候选版时再检查目标和分数页。异常见[维护流程](MAINTENANCE.md)。
4. 退出游戏后只移出 `UoC2-ZH-Enhanced` 即可保留汉化并撤回排版。移出两包可恢复官方中文。切换游戏语言、更新游戏或启用其他同类面板补丁前，请先撤回增强包。

## 发展方向

D1 部队标题和 D2 目标与计分已完成基本开发目标。D1 已正式发布，D2 随增强候选版提供，候选包的实机对照暂缓。D3 司令部仅完成[离线研究](https://github.com/Ned1uM/uoc2-zh/blob/2d379b1bc35caa0ba8040c2a19775502c3ac8867/UoC2-ZH/reports/dynamic-font-feasibility/d3/README.md)，已确定[复用 D2 字体](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/DEVELOPMENT.md#d3-字体复用)，当前下载包均不含 D3。

现有 16,805 个英文对应分支已完成首轮复核，另有 36 个中文独有形式。[22 条暂译](UoC2-ZH/release/v1.5.3/后续版本待校对.csv)保留待考。先按[译名规则](UoC2-ZH/REVIEW_PLAN.md#部队名称与兵种)核实文本，再单独检查控件能否完整显示。反馈见[问题台账](FEEDBACK.md)，后续计划见[路线图](ROADMAP.md)。

本轮已将[发布后初稿](UoC2-ZH/reports/recheck-152/README.md)与[同类军事专名专项](UoC2-ZH/reports/v1.5.3-military.md)合入 v1.5.3。例子包括皇家东肯特团（Buffs）第4营和第22“阿尔卑斯猎兵”步兵师。五个编辑器目标全称改用中英双名，游戏短名保持原样。详见[全部改译](UoC2-ZH/release/v1.5.3/相比稳定版的改动.csv)和[独立补缺](UoC2-ZH/reports/recheck-152/supplements.csv)。

## 查询词条

[下载离线词条索引](https://github.com/Ned1uM/uoc2-zh/raw/refs/heads/main/UoC2-ZH/reports/localization-trace/汉化词条索引.html) 后用浏览器打开，输入序号、名称或关卡即可查来源和共用位置。索引保留 v1.5.2 预览，另列 v1.5.3-rc.1 的改译、补缺和候选行号。该候选词典与 v1.5.3 完全一致，使用时无需安装 Mod。详见[使用说明和离线证据](UoC2-ZH/reports/localization-trace/)。

## 项目导航

[项目状态与下一步](PROJECT_STATUS.json) · [复核及额度控制](UoC2-ZH/REVIEW_PLAN.md)

- [技术维护](MAINTENANCE.md) · [发布验收](RELEASE_CHECKLIST.md)
- [Sol 接手指南](UoC2-ZH/SOL_HANDOFF.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
