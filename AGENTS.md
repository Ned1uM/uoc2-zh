# 《统一指挥 II》简中精校 · 仓库约定

本 Git 仓库是唯一维护位置。当前本机工作树为 `C:\Users\NediuM\Desktop\新建文件夹 (2)\uoc2-zh-repo`，远端为私人仓库 `https://github.com/Ned1uM/uoc2-zh.git`，默认分支 `main`。仓库内 `UoC2-ZH/` 和 `UoC2-phase1/` 保持同级；上一级原有同名目录为归档，只读回查，禁止在其中继续编辑、构建或反向覆盖本仓库。

接手时先确认 `git rev-parse --show-toplevel`、`git remote get-url origin` 和 `git status --short --branch`。联网维护时获取远端状态；如果工作树干净且仅落后于 `origin/main`，可快进同步。若有本地未提交改动或分支分歧，先分析并保留所有已有工作，禁止直接覆盖或强制推送。完成明确授权的项目维护后，将通过验证的相关变更提交并同步到同一私人仓库，确认远端提交。查询状态或讨论不触发修改、提交或推送。

新对话涉及此汉化项目时，先读 `UoC2-ZH/AGENTS.md`、`UoC2-ZH/SOL_HANDOFF.md`、`UoC2-ZH/REVIEW_PLAN.md` 和 `UoC2-ZH/PROGRESS.md` 开头汇总。安装状态以实际日志验收报告为准。用户已选定按任务分配不同子代理、同一时间最多一名子代理的节省额度方案，现阶段暂停旧四批派工。

当前稳定版为 [v1.0.0](VERSION.md)，沿用已实测首版；v1.1.0 已获授权启动，独立候选 v1.1.0-rc.1 已完成离线验收。先读 [路线图](ROADMAP.md) 和 [候选验收报告](UoC2-ZH/reports/v1.1.0-rc.1-acceptance.md)，下一步等待授权实机测试。不要重复审校该冻结范围或重制候选；有新反馈按反馈流程处理。安装、启动游戏、对外公开发布以及向其他仓库或平台上传仍需用户明确授权。
