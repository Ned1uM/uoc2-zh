# 统一指挥 II · 简体中文精校

**当前稳定版 [v1.5.2](VERSION.md)** 适用于 Windows Steam Build 25892462。本版修订 500 条部队名称和 12 条兵种类型，已通过离线检查和用户实机测试。

[下载稳定版 ZIP](UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) · [构建清单](UoC2-ZH/release/v1.5.2/manifest.json) · [验收报告](UoC2-ZH/reports/v1.5.2-stable-acceptance.md) · [修改记录](UoC2-ZH/CHANGELOG.md)

基础包仅含简体中文词典，可独立使用。已安装 v1.5.2-rc.1 的玩家无需重装。本次实测搭配可选的 [D1 Alpha 6](https://github.com/Ned1uM/uoc2-zh/tree/d1-alpha6/UoC2-ZH/release/d1-alpha6) 排版增强包。增强包仍在试用，使用 v1.5.2 时请避免混装旧版 D1。

## 安装与卸载

1. 退出游戏，确认版本相符。已安装同一候选且语言文件指纹与清单一致的用户无需重装。先排查工坊及本地的其他中文包，避免覆盖已有目录。
2. 下载上方 Mod ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认该目录下直接是 `UoC2_ZH_Proofread\localization\chi\strings.yml`。GitHub 自动生成的源码包包含整个项目，不用于安装。
3. 从 Steam 启动，使用简体中文，检查“剧本编辑器”“独立剧本”等菜单。异常时参阅[维护流程](MAINTENANCE.md)。
4. 卸载时退出游戏，只将本包目录移出 `_packages`，保留其他用户剧本及工坊内容。重启检查中文恢复。

## 发展方向

项目采用[精品汉化路线](ROADMAP.md)，优先处理实机反馈和界面可读性，随后开展军事专名考证、机制与文体精修，并持续跟进官方更新。工作稿已复核全部 16,805 条英文分支，[60 条历史专名](UoC2-ZH/reports/GEMINI-HISTORY-60/)中有 22 条保留暂译。后续排版问题按 v1.6.0 计划统一排查。反馈与复测进展见[问题台账](FEEDBACK.md)。

## 项目导航

[项目状态与下一步](PROJECT_STATUS.json) · [复核及额度控制](UoC2-ZH/REVIEW_PLAN.md)

- [技术维护](MAINTENANCE.md) · [发布验收](RELEASE_CHECKLIST.md)
- [Sol 接手指南](UoC2-ZH/SOL_HANDOFF.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
