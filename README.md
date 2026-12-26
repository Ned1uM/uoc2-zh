# 《统一指挥 II》简体中文界面增强

**精校 v1.5.3 可配两种增强版本，任选一个。** 正式版 v1.0.0 优化部队标题。候选版 v1.1.0-rc.1 在同一目录加入任务目标、时限和计分排版。适用于 Windows Steam Build 25892462，简体中文。

| 版本 | 下载与验证 |
|---|---|
| 界面增强 v1.1.0-rc.1 · 候选 | [下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.1.0-rc.1/UoC2-ZH/release/enhanced-v1.1.0-rc.1/UoC2-ZH-Enhanced-v1.1.0-rc.1.zip) · [候选标签](https://github.com/Ned1uM/uoc2-zh/tree/enhanced-v1.1.0-rc.1) · [清单](UoC2-ZH/release/enhanced-v1.1.0-rc.1/manifest.json) · [离线验收与待测项](UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md) |
| 界面增强 v1.0.0 · 正式 | [下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.0.0/UoC2-ZH/release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) · [enhanced-v1.0.0 标签](https://github.com/Ned1uM/uoc2-zh/tree/enhanced-v1.0.0) · [清单](UoC2-ZH/release/enhanced-v1.0.0/manifest.json) |
| 简体中文精校 v1.5.3 · 正式 | [下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) · [v1.5.3 标签](https://github.com/Ned1uM/uoc2-zh/tree/v1.5.3) · [精校主页与兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md) |

**升级时先移出整个旧增强目录，再解压新包。** 两个版本都使用 `UoC2-ZH-Enhanced`。已装精校 v1.5.3 的玩家可保留基础包。继续用正式版的玩家，已装 v1.0.0-rc.1 无需重装，二者 [ZIP 相同](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)。

## 目标与分数

候选版保留长地名和部队全称，调整页眉、额外目标说明和分值留白。地图图例的边距和高亮区随计分页调整。任务规则、分值和译文不变。游戏拼接的 `Destroy` 与 `Keep … Alive` 仍会出现。

[原型实测](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/live-test.md)已验证塔林“北欧”师满分时的划线和普罗斯库罗夫页眉。[候选包离线验收](UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md)使用两份实际 ZIP，已验证单装、联装和整包撤回，尚待实机对照。[UI 150% 离线对照](UoC2-ZH/reports/dynamic-font-feasibility/d2/a4/a4-comparison.png)

## 部队标题

[UI 150% 原尺寸对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png) · [增援内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-reinforcement.png) · [D1 正式版实机记录](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收) · [安装与撤回](#基础汉化包的安装与卸载)

配套词典的 6,399 个有来源的短名键对应 5,412 个标题和 10,631 个已知标题与兵种配对。整名匹配保留 Buffs 和完整人名，单行沿用统一高度，极长称号按语义分成两行。两张图沿用 Alpha 7 的原尺寸离线栅格。受测旧组合的画面及增援点击见[主线实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)。

**开启“忽略系统 UI 缩放”，常规实机验收只用 [UI 150%](ROADMAP.md#界面适配与实测)。** 其他比例沿用相同排版并检查裁切。增援窗口的实测范围见上方实机记录。

同一时间只启用一个增强包或一份 D1 历史试装包。配套版本与词典指纹见[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)，旧版用于[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)。增强包仅限简中，切换语言、升级游戏或使用其他单位、目标或计分面板补丁前，完全退出游戏并把增强目录移出 `_packages`。

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。将要替换的旧包备份到加载目录外。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。
3. 卸载基础包时完全退出游戏，将其目录移出 `_packages`。如果同时使用增强包，请依兼容表处理配套。

### 增强包安装与撤回

完全退出游戏，将旧增强包目录完整移出 `_packages`，再把新 ZIP 中的 `UoC2-ZH-Enhanced` 与 `UoC2_ZH_Proofread` 并列放进 `_packages`。只撤回增强时，退出后移出整个 `UoC2-ZH-Enhanced`，保留基础包。候选版的 D1 和 D2 一起撤回。如要恢复 D1，移出新版后再安装 v1.0.0。在加载目录内改名仍可能被扫描。异常见[维护流程](MAINTENANCE.md)。

## 研究计划

D1、D2 已完成基本开发目标，后续以维护和回归为主。增强 v1.1.0-rc.1 的实机验收暂缓。[D3 司令部研究](UoC2-ZH/reports/dynamic-font-feasibility/d3/README.md)已验证两个长名样本，确定复用 D2 额外目标粗体。现有安装包不含 D3。

[开发规范](DEVELOPMENT.md) · [原尺寸离线对照](UoC2-ZH/reports/dynamic-font-feasibility/d3/d3-comparison.png) · [阶段与交付条件](ROADMAP.md#阶段与交付条件) · [主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则) · [本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
