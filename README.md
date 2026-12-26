# 《统一指挥 II》简体中文界面增强

**界面增强 v1.0.0 与简体中文精校 v1.5.3 均为正式版。** 适用于 Windows Steam Build 25892462 的简体中文。增强包收录 D1 部队标题排版，已通过[离线复验与《北风行动》实机对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)。两包可分别安装和撤回。

| 版本 | 下载与验证 |
|---|---|
| 界面增强 v1.0.0 · 正式 | [下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.0.0/UoC2-ZH/release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) · [enhanced-v1.0.0 标签](https://github.com/Ned1uM/uoc2-zh/tree/enhanced-v1.0.0) · [清单](UoC2-ZH/release/enhanced-v1.0.0/manifest.json) |
| 简体中文精校 v1.5.3 · 正式 | [下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) · [v1.5.3 标签](https://github.com/Ned1uM/uoc2-zh/tree/v1.5.3) · [精校主页与兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md) |

**已装 v1.0.0-rc.1 无需重装。** 正式版沿用完整的受测 ZIP，包内 `README.txt` 保留候选版标识。使用 D1 Alpha 7 的玩家请先移出原试装目录，再安装正式版。

## 部队标题

[UI 150% 原尺寸对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png) · [增援内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-reinforcement.png) · [实机清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收) · [安装与撤回](#基础汉化包的安装与卸载)

配套词典的 6,399 个有来源的短名键对应 5,412 个标题和 10,631 个已知标题与兵种配对。整名匹配保留 Buffs 和完整人名，单行沿用统一高度，极长称号按语义分成两行。两张图沿用 Alpha 7 的原尺寸离线栅格。受测旧组合的画面及增援点击见[主线实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)。

**开启“忽略系统 UI 缩放”，常规实机验收只用 [UI 150%](ROADMAP.md#界面适配与实测)。** 其他比例沿用相同排版并检查裁切。增援窗口的实测范围见上方实机记录。

同一时间只启用一个增强包或一份 D1 历史试装包。配套版本与词典指纹见[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)，旧版用于[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)。增强包仅限简中，切换语言、升级游戏或使用其他单位面板补丁前，完全退出游戏并把增强目录移出 `_packages`。

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。将要替换的旧包备份到加载目录外。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。
3. 卸载基础包时完全退出游戏，将其目录移出 `_packages`。如果同时使用增强包，请依兼容表处理配套。

### 增强包安装与撤回

完全退出游戏，将旧增强包目录完整移出 `_packages`，再把新 ZIP 中的 `UoC2-ZH-Enhanced` 与 `UoC2_ZH_Proofread` 并列放进 `_packages`。只撤回增强时，退出后移出整个 `UoC2-ZH-Enhanced`，保留基础包。在加载目录内改名仍可能被扫描。异常见[维护流程](MAINTENANCE.md)。

## 研究计划

增强包以 D1 起步，D2、D3 及正文排版配套按版本纳入。[阶段与交付条件](ROADMAP.md#阶段与交付条件) · [主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则) · [本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
