# 《统一指挥 II》简中精校 · 仓库约定

本 Git 仓库是唯一维护位置。当前本机工作树为 `C:\Users\NediuM\Desktop\新建文件夹 (2)\uoc2-zh-repo`，远端为用户指定的 GitHub 仓库 `https://github.com/Ned1uM/uoc2-zh.git`，默认分支 `main`，用户已将仓库公开。仓库内 `UoC2-ZH/` 和 `UoC2-phase1/` 保持同级；上一级 `UoC2-历史归档.zip` 仅供回查，禁止用旧资料覆盖本仓库。

接手时先确认 `git rev-parse --show-toplevel`、`git remote get-url origin` 和 `git status --short --branch`。联网维护时获取远端状态；如果工作树干净且仅落后于 `origin/main`，可快进同步。若有本地未提交改动或分支分歧，先分析并保留所有已有工作，禁止直接覆盖或强制推送。完成明确授权的项目维护后，将通过验证的相关变更提交并同步到同一指定仓库，确认远端提交。查询状态或讨论不触发修改、提交或推送。

接手时读 [项目规则](UoC2-ZH/AGENTS.md)、[Sol 指南](UoC2-ZH/SOL_HANDOFF.md)、[复核规则](UoC2-ZH/REVIEW_PLAN.md) 和[进度](UoC2-ZH/PROGRESS.md)开头。以[项目状态](PROJECT_STATUS.json)和本次用户指令确定工作边界，历史计划不触发执行。

查询复核进度、核查译文或继续审校时使用 `$uoc2-zh-review`。从父工作区启动或技能列表未显示时，直接读取[仓库技能](.agents/skills/uoc2-zh-review/SKILL.md)。按需调用的 Superpowers 技能见 [Sol 指南](UoC2-ZH/SOL_HANDOFF.md#技能调用)。

## 后续维护的主要目标

收到继续维护请求时，先处理确认的问题，再按风险和语境选未审词条。复用已有工具与证据，最多一名子代理。日常只存验收分片，每新增 20 个百分点按复核规则集中合并到工作稿，有实际译文变化且需要交付时才构建。公开发布和其他外部上传须另获明确授权。

**交付仅到指定 GitHub 仓库。** 新词条验收后同步分片和证据，新版本完成后同步仓库内制品、清单及对应标签。核对远端后提供链接即结束。本地工作树仅用于必要的编辑、构建、验证和 Git 同步，不另存交付副本，不更新本机已装 Mod，不改游戏目录或启动游戏。仅在用户另行明确要求本机操作时执行对应步骤。

此前采用 [Gemini 复核交接流程](UoC2-ZH/GEMINI_HANDOFF.md)。Gemini 网页版承担子代理审校，Codex 负责派工、接收回稿、验收、集中合并和获准的 GitHub 同步。最终常规复核按用户明确指示由 Codex 直审完成，少量存疑按用户同意保留暂定。后续先看项目状态和实际反馈，不自动重新派工。
