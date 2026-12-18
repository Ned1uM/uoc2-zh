# 统一指挥 II · 简中精校工作区

[稳定版 v1.1.0](release/v1.1.0/UoC2_ZH_Proofread-v1.1.0.zip) · [暂定清单](release/v1.1.0/后续版本待校对.csv) · [构建记录](release/v1.1.0/manifest.json) · [离线对照页](index.html)

稳定版已通过用户实机试用和加载验收。参阅[安装说明](../README.md)、[版本记录](../VERSION.md)和[接手指南](SOL_HANDOFF.md)。[v1.4.0-rc.1 候选](release/v1.4.0-rc.1/UoC2_ZH_Proofread-v1.4.0-rc.1.zip) 已完成[离线验收](reports/v1.4.0-acceptance.md)，继承前候选63条改译并新增20条修订，提示文本模块全部复核，11个本地资源包目标引用已静态核查；实机测试暂缓。下方重建流程不用于重制已验收稳定版。

[正式版实机试用与日志验收](reports/v1.1.0-acceptance.md) 记录实际加载结果及未测项目。[首版离线核验](reports/v1-rc-readiness.md)和[首版实机记录](reports/v1-rc-game-test.md)留作历史证据。

获准测试时先检查工坊和本地同路径中文包冲突。解压后保持独立包目录，目标为 `%LOCALAPPDATA%\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml`。不要覆盖已有包或游戏本体。使用简体中文核验，退出游戏后移走本次新增的独立目录即可撤回，核查原中文是否恢复。

- [进度及统计口径](PROGRESS.md) · [完整对照表](reports/comparison.csv) · [按批次统计](reports/batches.csv)
- [待裁决](reports/questions.csv) · [风险与证据](ISSUES.md) · [静态检查](reports/preflight.json)
- [术语](GLOSSARY.md) · [文体](STYLE_GUIDE.md) · [修改记录](CHANGELOG.md) · [协作](AGENTS.md)
- [第一阶段调查](../UoC2-phase1/README.md) · [源文件指纹](../UoC2-phase1/inventory/files.json)

## 如何复现

在本目录使用本机 Python 3.14，保留相邻的 UoC2-phase1 目录和其中的 vendor。按顺序运行，某步报错时先核实原因，不继续使用上次生成的报告。

```powershell
python -B -X utf8 tools/delta.py
python -B -X utf8 tools/prepare.py
python -B -X utf8 tools/merge.py
python -B -X utf8 tools/report.py
python -B -X utf8 tools/preflight.py
```

delta 重新提取英中 YAML，比较键路径、文件归属、原文和官方中文。reports/delta.jsonl 列出新增、变更和删除，requeue.jsonl 单列新增与变更。当前版本核对无变化。游戏更新后另建快照，人工处理移除、改名、分支类型及覆盖关系，按来源和键路径迁移已核实的未变记录。禁止将旧序号直接套用到新版本。prepare 和 merge 会在本机文件集或哈希变化时停止。

prepare 以冻结的第一阶段清单重建任务和已确认样本。batches 保存初审、修订，reviews 保存复核证据。merge 生成唯一的综合状态文件 translation_status.json 和报表，按批号排序累计。软换行由 layout 按标点及候选断点调整，需在游戏中确认。不要直接修改派生文件。preflight 仅在内存中试写完整的中文 YAML 并读回，核验内容、层级与键型。

规则检查、独立语义复核、样本确认分别记录。复核总数包括样本和规则核对，不能等同于人工逐句复核量。中文独有分支与同键 default 联查，不纳入英文初审总数。

复核交接时运行 `python -B -X utf8 tools/check_queue.py --complete` 对账。合并后运行 `python -B -X utf8 tools/check_terms.py`，查阅 [术语差异](reports/terms.csv)。该项只查列出的词组，不替代语义复核。

合并后执行 `python -B -X utf8 tools/check_interface.py`，检查当前冻结版本的复数分支、菜单共用标签和格式化样例。[界面离线报告](reports/interface.json)不包含游戏实测。

执行 `python -B -X utf8 tools/check_tutorial.py`，核对六个教程关卡的本机目标引用、选定的目标名与按钮文字。见[教程检查结果](reports/tutorial.json)。
