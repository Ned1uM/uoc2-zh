# 统一指挥 II · 简体中文精校

**当前稳定版 [v1.0.0](VERSION.md)** 适用于 Steam Build 25892462。用户已实机试用，加载日志和文件指纹验收通过。仅在本私人仓库分发。

[下载稳定版 ZIP](UoC2-ZH/release/v1.0.0/UoC2_ZH_Proofread-v1.0.0.zip) · [构建清单](UoC2-ZH/release/v1.0.0/manifest.json) · [实机记录](UoC2-ZH/reports/v1-rc-game-test.md) · [修改记录](UoC2-ZH/CHANGELOG.md)

**下一版候选 [v1.1.0-rc.1](UoC2-ZH/release/v1.1.0-rc.1/UoC2_ZH_Proofread-v1.1.0-rc.1.zip)** 已完成机制与界面离线验收，实际变更 73 条。见 [候选验收报告](UoC2-ZH/reports/v1.1.0-rc.1-acceptance.md)，尚未安装测试。

## 安装与卸载

1. 退出游戏，确认版本相符。已安装同一候选且语言文件指纹与清单一致的用户无需重装。先排查工坊及本地的其他中文包，避免覆盖已有目录。
2. 下载上方 Mod ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。确认该目录下直接是 `UoC2_ZH_Proofread\localization\chi\strings.yml`。GitHub 自动生成的源码包包含整个项目，不用于安装。
3. 从 Steam 启动，使用简体中文，检查“剧本编辑器”“独立剧本”等菜单。异常时参阅[维护流程](MAINTENANCE.md)。
4. 卸载时退出游戏，只将本包目录移出 `_packages`，保留其他用户剧本及工坊内容。重启检查中文恢复。

## 项目导航

[项目状态与下一步](PROJECT_STATUS.json) · [复核及额度控制](UoC2-ZH/REVIEW_PLAN.md)

- [路线图](ROADMAP.md) · [反馈台账](FEEDBACK.md) · [发布验收](RELEASE_CHECKLIST.md)
- [Sol 接手指南](UoC2-ZH/SOL_HANDOFF.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
