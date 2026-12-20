# Sol 接手指南

> 接手 Ned1uM/uoc2-zh。按两级 AGENTS.md 核对工作树，读本指南、REVIEW_PLAN.md 和 PROGRESS.md 开头。先看项目状态，只做用户本次要求的事。日常只存分片，每新增 20 个百分点才集中合并，不自动发版、安装或启动游戏。

[仓库约定](../AGENTS.md)规定唯一目录、远端与权限。在仓库根目录运行：

```powershell
Set-Location -LiteralPath '.\UoC2-ZH'
python -B -X utf8 tools/project_status.py
```

[状态文件](../PROJECT_STATUS.json)给出稳定版、候选、阶段、暂停项、证据与下一步。只问状态时到此为止。候选累计范围不等于本轮新增复核数。历史报告与旧标签只按需查阅，不能触发任务。

**交付终点为指定 GitHub 仓库。** 词条完成后给出提交链接，版本完成后给出对应包与验收记录链接。核实远端即停，不额外复制、解压到游戏目录、安装或启动游戏。无实测证据时标明未测，不据此转为稳定版。

当前常规复核收尾已完成。用户实机测试及日志审核通过，v1.5.0-rc.2 原样转为 [v1.5.0 正式版](reports/v1.5.0-stable-acceptance.md)。已选定[精品汉化路线](../ROADMAP.md)，v1.5.1-rc.1 已完成[离线验收](reports/v1.5.1-acceptance.md)。32 条缺编名称与朱可夫全名已修订，UI-01 已确认原版也有遮挡，历史短名待验证。候选其余长名仍待实测，反馈见[反馈台账](../FEEDBACK.md)。UI-03、UI-06 仅保留为后续适配研究。UI-02 沿用原版并关闭，UI-04、UI-07 暂缓。[专名复核](reports/GEMINI-HISTORY-60/)已合并，16,805 条均有复核记录。v1.5.1-rc.2 已完成[离线验收](reports/v1.5.1-rc.2-acceptance.md)，相对 v1.5.0 累计81条改译，较 rc.1 新增48条，等待实机测试。22 条暂译已收入随包待校对清单，筛选兼顾旧存疑状态及“暂译，待考。”复核标记。

**排版工作范围**　v1.5.1-rc.2 等待实机测试。近期获准改译时只对改动词条及相关显示位置做[长度检查](../MAINTENANCE.md#改译时的长度检查)。[全量文本长度排查](../ROADMAP.md#全量文本长度排查计划)列入 v1.6.0，尚未启动。未获开发授权前不开展全量扫描或新增检测工具。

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

沿用本轮有效验证结果。插件不可用时遵循仓库检查清单，不自动安装、并行派工或扩大发布范围。

## 按请求选择一条流程

**日常复核**　优先看已确认反馈。只有获准且存在新待审项或新的裁决证据时，才运行 `python -B -X utf8 tools/review_risk.py --remaining`。按实时分布选一个有价值的同类组，工具已叠加待合并分片并从待审数排除已派项。用 `python -B -X utf8 tools/review_risk.py --lookup 关键词` 查最新译文与依据，选项前再按 n 查队列。只读取必要上下文，按[审校与抽检规则](REVIEW_PLAN.md)执行。无需凑批次。仅验收后的分片计入进度。

**实际问题**　登记[反馈](../FEEDBACK.md)，用 `python -B -X utf8 tools/review_risk.py --ids 5609 9906` 查询实际序号（替换示例）。对照原版、已安装版本和工作稿。只修确认的问题与必要联动。按[排版约定](../ROADMAP.md)暂缓原版遗留、图标重叠等事项。没有需要修改的内容就结束。

**版本交付**　只有存在实际译文差异并需要测试或交付时，按[维护流程](../MAINTENANCE.md)冻结范围并执行[发布检查](../RELEASE_CHECKLIST.md)。旧包用对应标签复验，不用新工作稿重制。实机和发布遵守用户授权。

## 日常收尾与合并

以下命令在 UoC2-ZH 下用 `python -B -X utf8` 运行。

1. **每批**　只写本批分片、队列和必要证据。运行 `tools/check_queue.py --summary` 和 `tools/project_status.py`，核对分片差异、未完成项、实际改译和存疑。未达[节点](REVIEW_PLAN.md)即停，不动阶段、主文件、报表、离线页、包或标签。
2. **达标**　获准推进时停止派工，先查 `tools/check_queue.py --complete --summary`，核对基线、分片与联动范围。保留最近候选、完成组、范围与证据，仅将 PROJECT_STATUS.json 的 stage 设为 planning 并更新下一步。运行 `tools/merge.py --apply` 一次。裸跑只显示进度。异常即停，不运行 prepare.py，不手改派生表。
3. **合并后**　复查 `tools/project_status.py`，确认新增归零、累计不变。查差异和 reports/format.csv，运行[对应检查](README.md)及 preflight，按需用 `tools/report.py` 刷新离线页。合并不触发发版。
4. **两种收尾都要做**　验证后仅同步本次相关文件到指定仓库 main，核对远端提交。简报本批必查、抽检、实际改译、未决、已合并数、新增验收数和距节点条数。仅维护工具与文档时不推进进度或阶段。
