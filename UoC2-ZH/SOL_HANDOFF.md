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

- **本轮先看[文本复核方案](reports/text-quality/PLAN.md)。** 以 3aaed7a 工作词典为准。T0 已完成去重与归属核查，[T1 逐条判断](reports/text-quality/t1/README.md)已覆盖 2,905 条。先看主窗口结论和联动标记，不能用各组初稿覆盖。[四条订正](reports/text-quality/t1/confirmed.csv)已经核准，另联查三条教程。273 条待补证中有 135 条转 T4 连读，不重复计数。[T2](reports/text-quality/t2/README.md)已有 187 条建议。[T3 地名](reports/text-quality/t3/README.md)按战时名称和实体逐处核对。55 条建议另加[六条联动](reports/text-quality/t3/linked.csv)，回指原 T1、T2 记录，累计 400 条。新增 D1 风险为 #15655。[T4](reports/text-quality/t4/README.md)已核 1,246 条主表和 135 条 T1 详情，增加 170 条建议，累计 570。两张表均以主窗口复裁为准。#117 的战役与战损分开看，#7917 的空降和目标时限见[难度表](reports/text-quality/t4/baku.csv)。
- [T5 跨模块](reports/text-quality/t5/README.md)已检查 16,852 个分支，合并同一问题的重复意见后有 230 条交叉记录。先叠加之前的 570 条，再读 [T5 的 31 条建议](reports/text-quality/t5/proposals.csv)。#7662 续修原提案，净增 30 条。累计 600 条建议、317 条待补证、10 条暂缓。#15983 追加 D1 观察，#5658 与旧固定英文实验不再整串匹配。#117、#7799 的战史数量争议维持原状态。停在 T5，T6 尚未启动。机制争议按具体触发顺序查到回合、阵营、实参和结果。任何改译均留在本轮报告，未经许可不合并。暂停新增字体适配。

- **当前配套**　[精校 v1.5.3 正式版](reports/v1.5.3-stable-acceptance.md)与[界面增强 v1.1.0 正式版](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0/UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)。基础包晋升自 v1.5.3-rc.1，修订 297 条，另补 10 个无序号键。增强包整合 D1 部队标题与 D2 目标和计分排版，目录为 `UoC2-ZH-Enhanced`。16,805 个英文分支已复核，保留 36 个中文独有形式和 22 条暂译。
- **验收范围**　[原组合实测](reports/v1.5.3-game-test.md)覆盖代表名称、两类增援边缘点击与部署及卡牌结算。增强 v1.0.0-rc.1 在 UI 150% 下通过[《北风行动》三项实机对照](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)后原样转正。任务目标判定和编辑器布局一并延期。
- **复验**　按[正式版验收](reports/v1.5.3-stable-acceptance.md)与[补缺规则](../MAINTENANCE.md#按清单加入缺键)操作。`check_release_153.py` 核验来源候选。另比对正式 ZIP 和两份 CSV 的实际指纹。历史 118 条通过 `check_revisions_152.py --historical` 重放。新改译见[专项表](reports/v1.5.3-military.csv)。不要用旧版 adjudicate.py 或 check_units.py 重写分片。
- **增强进度**　[增强 v1.1.0](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0/UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md) 从 v1.1.0-rc.1 原样转正，六关实测、三关撤回抽查和塔林完成态通过。D1、D2 转入维护与回归。[D3 Alpha 3](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d3-alpha3/UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md) 试装包已通过离线验收，待确认安装。不得把试装样式并入 E1 正式配套。
- **排版**　[E1 第一阶段](reports/layout-e1/)已完成建表及复现检查。查询正式分支、参数与共用位置先用新索引，旧调用索引保留溯源。1,132 个分支尚无确认位置。
- **动态净宽与参数**　[E1 第二阶段](reports/layout-e1/phase2/)已离线复现。358 组带类型实参，4 个键待查。战斗信息样本 13、14 和居中跨度按[第三阶段修订](reports/layout-e1/phase3/ACCEPTANCE.md)解释。
- **风险核对**　[E1 第三阶段](reports/layout-e1/phase3/)已将全部 16,851 个分支列入扫描。先看 150% 下的同一控件与状态，再核对两档辅助比例。保留 9341 的末括号证据，卡面和司令部详情按各自入口判断。上界和候选均不能证明适配。
- **优先级与验证**　按[场景验证流程](../MAINTENANCE.md#先验证改进再扩大回归)先给出单一入口的前后对照和反例，再覆盖同类与共享依赖。主窗口独立核验。不能把索引命中或画出的孤立字串当成玩家已经看到。
- **UI-09**　[固定英文原型](https://github.com/Ned1uM/uoc2-zh/blob/1408807449d4ba2e33819023ed37efc46870f152/UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)已离线验证，独立于 D3。精校词典、正式增强及试装包均未变，不据此推定程序模板已本地化。
- **外部译稿**　导演剪辑版 1.1 的 241 个已改键和 43 个新增键已逐项复核。已将[233 个主键](reports/director-integration/README.md)合并到[工作词典](working/localization/chi/strings.yml)。仅 232 个旧键与 1 个获批补缺，完整复核底稿仍在原工作区。当前处于 planning。先完成相关译文复核与冻结，再统一适配 D1。UI 150% 下两个波兰师存在模型重叠风险。切勿把工作词典当作正式配套。
- **边界**　UI-04、UI-07 暂缓。E1 尚有证据缺口。E2–E4 和后续基础版本尚未启动。R1 仅规划，H1 仅存档评估。以[路线图](../ROADMAP.md)和[台账](../FEEDBACK.md)为准。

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

**版本交付**　两包按[版本规则](../VERSION.md#版本规则)独立编号、配套发布，分别按[发布清单](../RELEASE_CHECKLIST.md)验收。部队名变化必须复验 D1。共享文字或字体变化时，联查 D2 和 D3 的实际使用位置。与增强无关的正文更新可复核后沿用原增强制品。新清单标明配套版本和指纹，主页并列下载链接。保留所有旧包、标签和清单。

## 日常收尾与合并

以下命令在 UoC2-ZH 下用 `python -B -X utf8` 运行。

1. **每批**　只写本批分片、队列和必要证据。运行 `tools/check_queue.py --summary` 和 `tools/project_status.py`，核对分片差异、未完成项、实际改译和存疑。常规复核未达[节点](REVIEW_PLAN.md#集中合并)时，仅维护当批记录。
2. **获准合并**　推进时停止派工，先查 `tools/check_queue.py --complete --summary`，核对基线、分片与联动范围。保留最近候选、完成组、范围与证据，仅将 PROJECT_STATUS.json 的 stage 设为 planning 并更新下一步。常规复核按 20% 累计节点运行 `tools/merge.py --apply` 一次。全量完成后，获准仅改旧项时按[冻结清单](REVIEW_PLAN.md#集中合并)使用 `--corrections`，复核计数不变。裸跑只显示进度。异常即停，不运行 prepare.py，不手改派生表。
3. **合并后**　复查 `tools/project_status.py`，确认新增归零、累计不变。查差异和 reports/format.csv，按[对应检查](README.md#按改动检查)复验，获准更新离线页时用 `tools/report.py` 刷新。合并不触发发版。
4. **两种收尾都要做**　主窗口独立验收后，仅同步本次相关文件到指定仓库的授权分支，核对远端提交。简报本批必查、抽检、实际改译、未决、已合并数、新增验收数和距节点条数。仅维护工具与文档时不推进进度或阶段。
