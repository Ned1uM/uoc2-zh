# Sol 接手指南

> 本工作树维护统一的简体中文界面增强包，保留 v1.5.1 复现基线。先按两级 AGENTS.md 核对分支与授权。基础汉化改译、集中合并及发版使用 [main 的交接流程](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/SOL_HANDOFF.md)。

[仓库约定](../AGENTS.md)规定授权分支、对应工作树、远端与权限。在仓库根目录运行：

```powershell
Set-Location -LiteralPath '.\UoC2-ZH'
python -B -X utf8 tools/project_status.py
```

[状态文件](../PROJECT_STATUS.json)的稳定版、候选和实测标记对应 v1.5.1 冻结基线，下一步字段记录现行计划。基础包实时状态查[主线状态](https://github.com/Ned1uM/uoc2-zh/blob/main/PROJECT_STATUS.json)。复现报告和旧标签按需查阅。

**交付终点为指定 GitHub 仓库。** 词条完成后给出提交链接，版本完成后给出对应包与验收记录链接。核实远端即停，不额外复制、解压到游戏目录、安装或启动游戏。无实测证据时标明未测，不据此转为稳定版。

状态文件中的词典版本指向复现基线。主线已将 v1.5.2-rc.1 原样晋升 [v1.5.2 正式版](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/reports/v1.5.2-stable-acceptance.md)，保留 22 条暂译。

研究分支 `D1/enhanced-dynamic-font` 先读 [Alpha 6 离线验收](reports/dynamic-font-feasibility/stage2/d1-a6-report.md)和[实机初验与复测](reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)。用户联装测试反馈正常，D1 保留 Alpha 6。各 Alpha 互斥，仅限简中。配套复核稿 `40ec303` 与 v1.5.2 正式词典一致。基础译文再变时须重核[整名配对](reports/dynamic-font-feasibility/stage2/d1-a6-report.md#两代复核稿的配套检查)。

**排版与复测**　按[统一基准](../ROADMAP.md#界面适配与实测)开启“忽略系统 UI 缩放”。UI 150% 用于设计和常规实机，其他比例离线防裁切，增援按最终图像和点击区独立验收。获准开发后先用最终 v1.5.3-rc.1 词典重算 D1 Alpha 7 的整名及兵种。旧稿试排范围见[待验清单](reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-7-待验范围)。

方案 B 分工见[研究路线](../ROADMAP.md#方案-b-与推进顺序)。D1、D2、D3 逐项纳入同一增强包。首版 D1 完整验收并取得独立发布授权后即可转正，后续专项及 [R1](../ROADMAP.md#r1-深层汉化可行性研究)分别按规划推进。全项目阶段以[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)为准，调用证据和复查工具在主线[本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)维护。

## 技能调用

复核入口为 [`$uoc2-zh-review`](../.agents/skills/uoc2-zh-review/SKILL.md)。若会话没有列出该技能，直接读取链接文件，沿用已完成的检查。可直接使用以下提示：

- `$uoc2-zh-review 只查当前进度和距下一节点的条数。`
- `$uoc2-zh-review 只读核对 UI-05 的 32 个部队名称，排除数值负号。`

Superpowers 按任务选用，普通复核无需整套加载。

| 场景 | 技能 |
|---|---|
| 加载异常、工具报错或复现显示问题 | `superpowers:systematic-debugging` |
| 新增或修复工具逻辑 | `superpowers:test-driven-development` |
| 工具交付、集中合并或版本验收前 | `superpowers:verification-before-completion` |

沿用本轮有效验证结果。插件不可用时遵循仓库检查清单。临时代理按仓库协作约定调度，不自动安装插件或扩大发布范围。

## 执行与验收

按[协作方式](../AGENTS.md#协作方式)选择执行人。先确认用户授权和暂停项，接手或恢复会话本身不触发派工。

1. 主窗口明确每项任务的输入、允许写入的文件和验收条件。并行任务分开写入，需要整合时指定一人负责。
2. 执行代理交回变更、复现步骤、证据和未决问题。更换常驻实例时，另附授权范围、分支与工作树、已有未提交修改、已完成的检查和下一步。
3. 主窗口亲自核对差异与原始证据，按风险复算或复测关键结论，区分离线结果与实机验证。通过验收后仅同步获准内容，核实 GitHub 远端提交。

## 按请求选择流程

- **研究与复现。** 按[研究索引](reports/dynamic-font-feasibility/stage2/README.md)选用检查。保留历史选档和测量值，默认只核验已有证据。未经授权不记录新制品、不改活动词典、不启动游戏。
- **显示反馈。** 用[反馈台账](../FEEDBACK.md)定位版本、画面与文字。按[实机清单](reports/dynamic-font-feasibility/stage2/TESTS.md#实机复测清单)区分单装、联装和撤回。仅提交脱敏摘要，保留必要的复现线索。不上传私人日志、游戏素材或存档。
- **交付。** 依[研究分支验收清单](../RELEASE_CHECKLIST.md)核对差异。仅同步获准的研究成果至 `D1/enhanced-dynamic-font`。文档维护不改变项目阶段、合并进度、发布包或标签。

## 日常收尾与合并

文档改动检查链接、编码和授权范围。当前基础词典的审校与合并在 [main 工作树](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/SOL_HANDOFF.md#日常收尾与合并)执行。本分支的词典合并和构建工具保留作历史复现。原操作步骤可查[旧版交接记录](https://github.com/Ned1uM/uoc2-zh/blob/5a6694178f09c8bde4a1e46b8b70709c0faa995b/UoC2-ZH/SOL_HANDOFF.md#日常收尾与合并)。
