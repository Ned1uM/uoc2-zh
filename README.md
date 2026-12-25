# 统一指挥 II · 简体中文精校

**[基础汉化 v1.5.2](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/VERSION.md)** 适配 Windows Steam Build 25892462，可独立安装和卸载。已复核 16,805 条英文分支，另有 36 条中文独有形式、22 条暂译待补证。

[下载基础汉化 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.2/UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) · [清单](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/release/v1.5.2/manifest.json) · [验收](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/reports/v1.5.2-stable-acceptance.md) · [修改记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/CHANGELOG.md)

## 可选的部队标题增强

[下载 D1 Alpha 6 试装包](UoC2-ZH/release/d1-alpha6/UoC2-ZH-D1-Alpha6.zip) · [安装与撤回](#基础汉化包的安装与卸载) · [现行兼容说明](UoC2-ZH/reports/dynamic-font-feasibility/README.md) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md) · [150% 设计对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-150.png) · [100% 离线检查](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-100.png) · [增援窗内部画布](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-200.png)

**v1.5.2 可选配 D1 Alpha 6。** 基础包提供译文，D1 只调整排版。Alpha 6 沿用原版同源宋体，5,657 个单行标题统一纵向位移，158 个分为两行。用户联装候选基础包与 Alpha 6 后反馈未发现问题，正式版词典与受测词典逐字节相同。D1 保留 Alpha 6。

**无需切换缩放复测。** 开启“忽略系统 UI 缩放”时，按 [UI 150%](ROADMAP.md#界面适配与实测)设计和验收，增援窗在同一设置下单独检查。随包旧说明中的双档测试要求已取消。参见[实机初验与待测项](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)。

同一时间只启用一个 D1。v1.5.2 请搭配 Alpha 6，旧版用于[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)。增强包仅限简中，切换语言、升级游戏或使用其他单位面板补丁前，完全退出游戏并把增强目录移出 `_packages`。

## 基础汉化包的安装与卸载

1. 完全退出游戏，检查其他本地及工坊中文包。将要替换的旧包备份到加载目录外。下载基础汉化 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认其下直接可见 `UoC2_ZH_Proofread\localization\chi\strings.yml`。
2. 启动游戏，选择简体中文，核对“剧本编辑器”“独立剧本”等菜单。试装增强包前完全退出游戏，将 ZIP 内的 `UoC2-ZH-D1-Alpha6` 与 `UoC2_ZH_Proofread` 并列放置。
3. 退出游戏，将要卸载的目录移出 `_packages`。只撤回 D1 时保留 `UoC2_ZH_Proofread`。在加载目录内改名仍可能被游戏扫描。异常见[维护流程](MAINTENANCE.md)。

## 研究计划

后续采用方案 B。D1 用定制同源字体，D2 分开核查目标与计分面板的 YAML 和字体，D3 普通窗口优先用中文 CSS。Alpha 7 待为主线复查稿的 16 个短名键、15 个不同标题补规则。当前下载仍为 Alpha 6。UI-08 简报按控件另外核查。[研究路线](ROADMAP.md) · [主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md) · [调用与复查工具](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 项目导航

[路线图](ROADMAP.md) · [问题台账](FEEDBACK.md) · [项目状态](PROJECT_STATUS.json) · [发布验收](RELEASE_CHECKLIST.md) · [接手指南](UoC2-ZH/SOL_HANDOFF.md) · [复核规则](UoC2-ZH/REVIEW_PLAN.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
