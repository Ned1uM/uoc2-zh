# Sol 接手指南

> 接手 Ned1uM/uoc2-zh。按两级 AGENTS.md 核对工作树，读本指南、REVIEW_PLAN.md 和 PROGRESS.md 开头。先看项目状态，只做用户本次要求的事。日常只存分片。常规复核按累计节点集中合并，全量完成后的授权旧项改译按冻结范围合并。发版、安装及启动游戏分别按用户授权执行。

[仓库约定](../AGENTS.md)规定授权分支、对应工作树、远端与权限。在仓库根目录运行：

```powershell
Set-Location -LiteralPath '.\UoC2-ZH'
python -B -X utf8 tools/project_status.py
```

[状态文件](../PROJECT_STATUS.json)给出稳定版、候选、阶段、暂停项、证据与下一步。只问状态时到此为止。候选累计范围不等于本轮新增复核数。历史报告与旧标签只按需查阅，不能触发任务。

**交付终点为指定 GitHub 仓库。** 词条完成后给出提交链接，版本完成后给出对应包与验收记录链接。核实远端即停，不额外复制、解压到游戏目录、安装或启动游戏。无实测证据时标明未测，不据此转为稳定版。

## 当前工作与下一步

- **已交付**　16,805 个英文对应分支已复核。[基础包 v1.5.2](reports/v1.5.2-stable-acceptance.md)原样沿用受测候选，含 [512 项名称与兵种修订](reports/v1.5.2-unit-review.md)，保留 22 条暂译。增强包 D1 Alpha 6 仅为联装初验。查[当前配套](../README.md#版本兼容表)和[反馈状态](../FEEDBACK.md)。旧工具 `adjudicate.py`、`check_units.py` 会重写历史裁决，不用于再生成现有分片。
- **下一步待授权**　v1.5.3 以 [118 条旧译修订](reports/recheck-152/changes.csv)和 [10 条独立补缺](reports/recheck-152/supplements.csv)为起点，专项核查同类称号、缩写、营团隶属和同部异译。按[已定原则](REVIEW_PLAN.md#部队名称与兵种)和[四例](reports/recheck-152/README.md#v153-专项范围与拟译)执行。规划尚未写入正式译文，不要预填最终改动数。
- **核验复查稿**　`python -B -X utf8 tools/check_revisions_152.py` 校验当前内存稿。附加 `--d1` 路径只检查字体覆盖。旧项和补缺分开验收，现有构建器要求键集一致，须先支持获准的新增清单，再验 9893、9896 等联动断言。正式版继续用 `check_unit_review_152.py` 与 `build_candidate.py --verify` 核验。
- **增强配套**　[初始试排](reports/recheck-152/fit.md)涉及 24 个名称键，16 个短名键对应 15 个未命中标题。按 v1.5.3-rc.1 定稿重算 D1 Alpha 7 的受影响标题和兵种配对。遵循[统一基准](../ROADMAP.md#界面适配与实测)，开启忽略系统 UI 缩放，只用 150% 设计和常规实测，其他比例离线回归，增援窗另验。独立的[研究分支](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/ROADMAP.md)维护一个增强包。
- **后续规划**　D1 完整验收即可按授权独立转正。D2、D3 与 v1.6.0 的 E1–E4 依[路线图](../ROADMAP.md)推进。日常改译只查受影响的[显示位置](../MAINTENANCE.md#改译时的长度检查)。[R1](../ROADMAP.md#r1-深层汉化可行性研究)仅列评估方向，未启动运行时补丁开发。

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

## 按请求选择一条流程

**日常复核**　优先看已确认反馈。只有获准且存在新待审项或新的裁决证据时，才运行 `python -B -X utf8 tools/review_risk.py --remaining`。按实时分布选一个有价值的同类组，工具已叠加待合并分片并从待审数排除已派项。用 `python -B -X utf8 tools/review_risk.py --lookup 关键词` 查最新译文与依据，选项前再按 n 查队列。只读取必要上下文，按[审校与抽检规则](REVIEW_PLAN.md)执行。无需凑批次。仅验收后的分片计入进度。

**实际问题**　登记[反馈](../FEEDBACK.md)，用 `python -B -X utf8 tools/review_risk.py --ids 5609 9906` 查询实际序号（替换示例）。对照原版、已安装版本和工作稿。只修确认的问题与必要联动。按[反馈台账](../FEEDBACK.md)区分已关闭、暂缓和待复测项。原版已有的问题按[纠错与补缺规则](REVIEW_PLAN.md)逐项判断。没有需要修改的内容就结束。

**版本交付**　基础包有实际译文差异并需要测试或交付时，按[维护流程](../MAINTENANCE.md)冻结范围。两包配套测试、独立发版，各自按[发布清单](../RELEASE_CHECKLIST.md)验收。记录受测指纹和未测范围。旧包用对应标签复验，授权转正时沿用通过实测的制品。

## 日常收尾与合并

以下命令在 UoC2-ZH 下用 `python -B -X utf8` 运行。

1. **每批**　只写本批分片、队列和必要证据。运行 `tools/check_queue.py --summary` 和 `tools/project_status.py`，核对分片差异、未完成项、实际改译和存疑。常规复核未达[节点](REVIEW_PLAN.md#集中合并)时，仅维护当批记录。
2. **获准合并**　推进时停止派工，先查 `tools/check_queue.py --complete --summary`，核对基线、分片与联动范围。保留最近候选、完成组、范围与证据，仅将 PROJECT_STATUS.json 的 stage 设为 planning 并更新下一步。常规复核按 20% 累计节点运行 `tools/merge.py --apply` 一次。全量完成后，获准仅改旧项时按[冻结清单](REVIEW_PLAN.md#集中合并)使用 `--corrections`，复核计数不变。裸跑只显示进度。异常即停，不运行 prepare.py，不手改派生表。
3. **合并后**　复查 `tools/project_status.py`，确认新增归零、累计不变。查差异和 reports/format.csv，按[对应检查](README.md#按改动检查)复验，获准更新离线页时用 `tools/report.py` 刷新。合并不触发发版。
4. **两种收尾都要做**　主窗口独立验收后，仅同步本次相关文件到指定仓库的授权分支，核对远端提交。简报本批必查、抽检、实际改译、未决、已合并数、新增验收数和距节点条数。仅维护工具与文档时不推进进度或阶段。
