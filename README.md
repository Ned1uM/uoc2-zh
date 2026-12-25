# 《统一指挥 II》简体中文界面增强

**D1 Alpha 7 试装包与基础候选 v1.5.3-rc.1 配套。** 适用于 Windows Steam Build 25892462 的简体中文。基础包提供词典，增强包调整部队标题的字体和位置。两包均已离线验收，部分部队标题已通过[联装初验](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-7-联装初验)。

| 版本 | 下载与验证 |
|---|---|
| 界面增强 D1 Alpha 7 | [试装 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-d1-alpha7/UoC2-ZH/release/d1-alpha7/UoC2-ZH-D1-Alpha7.zip) · [清单](UoC2-ZH/release/d1-alpha7/manifest.json) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md) |
| 简体中文精校 v1.5.3-rc.1 | [候选 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3-rc.1/UoC2-ZH/release/v1.5.3-rc.1/UoC2_ZH_Proofread-v1.5.3-rc.1.zip) · [验收与改译](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3-rc.1/UoC2-ZH/reports/v1.5.3-rc.1-acceptance.md) |
| 上一组合 | [稳定基础包 v1.5.2](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/VERSION.md)配 [D1 Alpha 6](UoC2-ZH/release/d1-alpha6/UoC2-ZH-D1-Alpha6.zip)，保留该组合的联装初验记录 |

## 当前部队标题试装包

[UI 150% 原尺寸对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png) · [增援内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-reinforcement.png) · [实机清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md) · [安装与撤回](#基础汉化包的安装与卸载)

候选的 6,399 个有来源的短名键对应 5,412 个标题和 10,631 个已知标题与兵种配对。相对 v1.5.2 新出现 163 个标题。整名匹配保留 Buffs 和完整人名，单行沿用统一高度，极长称号按语义分成两行。图中以模型轮廓和徽章范围显示遮挡，实机可辨性另验。

**开启“忽略系统 UI 缩放”，常规实机验收只用 [UI 150%](ROADMAP.md#界面适配与实测)。** 其他比例沿用相同排版并检查裁切。增援悬停窗口还需单独确认最终画面与点击区。

同一时间只启用一个增强包或一份 D1 历史试装包。配套版本与词典指纹见[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)，旧版用于[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)。增强包仅限简中，切换语言、升级游戏或使用其他单位面板补丁前，完全退出游戏并把增强目录移出 `_packages`。

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。将要替换的旧包备份到加载目录外。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。
3. 卸载基础包时完全退出游戏，将其目录移出 `_packages`。如果同时使用增强包，请依兼容表处理配套。

### 增强包独立试装与卸载

试装 Alpha 7 时完全退出游戏，将 ZIP 内的 `UoC2-ZH-D1-Alpha7` 与 `UoC2_ZH_Proofread` 并列放进 `_packages`。只撤回增强包时，退出后将整个增强目录移出加载目录并保留基础包。在加载目录内改名仍可能被扫描。异常见[维护流程](MAINTENANCE.md)。

## 研究计划

后续《统一指挥 II》简体中文界面增强作为一个配套包独立发版。首个统一候选须在本次试装的实测反馈后另行立项。增强包以 D1 起步，D2、D3 及正文排版配套按版本纳入。[阶段与交付条件](ROADMAP.md#阶段与交付条件) · [主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则) · [本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
