# 《统一指挥 II》简体中文界面增强

**《统一指挥 II》简体中文精校 [v1.5.2](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/VERSION.md)** 适配 Windows Steam Build 25892462，可独立安装和卸载。已复核 16,805 条英文分支，另有 36 条中文独有形式、22 条暂译待补证。

[下载基础汉化 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.2/UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) · [清单](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/release/v1.5.2/manifest.json) · [验收](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/reports/v1.5.2-stable-acceptance.md) · [修改记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/CHANGELOG.md)

## 当前部队标题试装包

[下载 D1 Alpha 6 试装包](UoC2-ZH/release/d1-alpha6/UoC2-ZH-D1-Alpha6.zip) · [安装与撤回](#基础汉化包的安装与卸载) · [现行兼容说明](UoC2-ZH/reports/dynamic-font-feasibility/README.md) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md) · [150% 设计对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-150.png) · [100% 离线检查](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-100.png) · [增援窗内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-200.png)

**v1.5.2 可选配 D1 Alpha 6。** 基础包提供译文，D1 只调整排版。Alpha 6 沿用原版同源宋体，5,657 个单行标题统一纵向位移，158 个分为两行。用户联装候选基础包与 Alpha 6 后反馈未发现问题，正式版词典与受测词典逐字节相同。D1 保留 Alpha 6。

**无需切换缩放复测。** 开启“忽略系统 UI 缩放”时，按 [UI 150%](ROADMAP.md#界面适配与实测)设计和验收，增援窗在同一设置下单独检查。随包旧说明中的双档测试要求已取消。参见[实机初验与待测项](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)。

同一时间只启用一个增强包或一份 D1 历史试装包。配套版本与词典指纹见[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)，旧版用于[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)。增强包仅限简中，切换语言、升级游戏或使用其他单位面板补丁前，完全退出游戏并把增强目录移出 `_packages`。

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。将要替换的旧包备份到加载目录外。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。
3. 卸载基础包时完全退出游戏，将其目录移出 `_packages`。如果同时使用增强包，请依兼容表处理配套。

### 增强包独立试装与卸载

试装当前 Alpha 6 时完全退出游戏，将 ZIP 内的 `UoC2-ZH-D1-Alpha6` 与 `UoC2_ZH_Proofread` 并列放进 `_packages`。只撤回增强包时，退出后将整个增强目录移出加载目录并保留基础包。在加载目录内改名仍可能被扫描。异常见[维护流程](MAINTENANCE.md)。

## 研究计划

后续《统一指挥 II》简体中文界面增强作为一个配套包独立发版。先验证基础包 v1.5.3-rc.1 与 D1 Alpha 7。增强包以 D1 起步，D2、D3 及正文排版配套按版本纳入。[阶段与交付条件](ROADMAP.md#阶段与交付条件) · [主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则) · [本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
