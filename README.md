# 统一指挥 II · 简体中文精校

**稳定版 [v1.5.1](VERSION.md)** 适配 Windows Steam Build 25892462，可独立安装和卸载。已完成 16,805 条英文对应文本复核，另有 36 条中文独有形式。[22 条暂译](UoC2-ZH/release/v1.5.1/后续版本待校对.csv)待补证。

[下载基础汉化 ZIP](UoC2-ZH/release/v1.5.1/UoC2_ZH_Proofread-v1.5.1.zip) · [清单](UoC2-ZH/release/v1.5.1/manifest.json) · [验收](UoC2-ZH/reports/v1.5.1-stable-acceptance.md) · [修改记录](UoC2-ZH/CHANGELOG.md)

## 可选的部队标题增强

[下载 D1 Alpha 5 试装包](UoC2-ZH/release/d1-alpha5/UoC2-ZH-D1-Alpha5.zip) · [安装与撤回](UoC2-ZH/release/d1-alpha5/README.txt) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a5-report.md) · [100% 对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a5-100.png) · [150% 对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a5-150.png) · [增援窗内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a5-200.png)

Alpha 5 沿用原版同源宋体，按整名调整字号、位置和断行。稳定版及 v1.5.2 部队名称复核稿合计 5,642 个不同标题，其中 170 个分两行。**增强包不含译文，搭配 v1.5.1 仍显示原有名称和兵种。** 面板和增援悬停窗已通过离线检查，实机待测。参见[各版对照](UoC2-ZH/reports/dynamic-font-feasibility/README.md#进度与后续)。

[下载 Alpha 1 ZIP](UoC2-ZH/release/d1-alpha1/UoC2-ZH-D1-Alpha1.zip) · [安装与撤回](UoC2-ZH/release/d1-alpha1/README.txt) · [实机记录](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-alpha-report.md)

Alpha 1 使用得意黑。《卡塞林》150% 缩放初验中五个名称均完整，两个长名偏瘦。**同一时间只启用一个增强包。仅限简中，切换语言前请完全退出游戏并移出增强包。**

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。试装增强包前完全退出游戏，将增强目录与基础包平级放置。
3. 退出游戏，将要卸载的目录移出 `_packages`。只撤回 D1 时保留 `UoC2_ZH_Proofread`。异常见[维护流程](MAINTENANCE.md)。

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
