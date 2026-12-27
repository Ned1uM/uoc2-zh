# 界面增强工作区与历史复现

[开发规范](../DEVELOPMENT.md) · [接手](SOL_HANDOFF.md) · [复核规则](REVIEW_PLAN.md) · [v1.5.1 进度快照](PROGRESS.md) · [当前配套](../VERSION.md#当前配套) · [安装](../README.md) · [排版基准](../ROADMAP.md#界面适配与实测) · [D1 实机清单](reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收)

本工作树维护《统一指挥 II》简体中文界面增强。v1.1.0 与精校正式版 v1.5.3 [通过离线与实机验收](reports/dynamic-font-feasibility/v110/README.md)。现行双包路线见[阶段与交付条件](../ROADMAP.md#阶段与交付条件)，D1 的旧版试验见[历史复现](reports/dynamic-font-feasibility/stage2/README.md#复现)。D1、D2 已完成基本目标，转入维护和回归。[D3 Alpha 3 试装包](reports/dynamic-font-feasibility/d3/a3/README.md)已通过离线复验，尚未安装或实机。[实机清单](reports/dynamic-font-feasibility/d3/a3/TESTS.md)。

以下词典工具和数据供 v1.5.1 复现。当前基础审校和合并由 [main 工作区](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/README.md)维护。

## 冻结工作数据

- `batches`、`reviews` 和 `review_queue` 保留初审、复核及交接证据。查询冻结快照时运行 `python -B -X utf8 tools/project_status.py`。归档流程中的 `merge.py --apply` 会重建 translation_status.json、进度和[对照表](reports/comparison.csv)，仅在独立复现环境按[旧版合并规则](REVIEW_PLAN.md)运行。不要手改派生结果。report.py 生成[离线页](index.html)，其内容以最后导出时为准。
- [术语表](GLOSSARY.md) · [文体](STYLE_GUIDE.md) · [风险线索与专名依据](ISSUES.md) · [待裁决](reports/questions.csv) · [早期记录](REVIEW_HISTORY.md)
- [第一阶段调查](../UoC2-phase1/README.md)和[源指纹](../UoC2-phase1/inventory/files.json)只读。prepare.py 会重建任务及确认样本，仅用于隔离环境复现初始数据，日常禁止运行。

## 冻结工具与检查

从本目录执行 `python -B -X utf8 tools/脚本名.py`。出现异常先查因，勿沿用旧报告。检查后核对修改范围和[格式表](reports/format.csv)。

| 改动 | 检查与结果 |
|---|---|
| 术语或专名 | check_terms → [术语差异](reports/terms.csv)，未覆盖词组人工联查 |
| 复数、标签、动态参数 | check_interface → [界面样例](reports/interface.json) |
| 教程和目标引用 | check_tutorial → [教程引用](reports/tutorial.json) |
| 合并规则、键型、格式或发布 | preflight → [YAML 回读](reports/preflight.json)，内存检查不生成安装包 |

[官方更新与回退](../MAINTENANCE.md) · [完整发布检查](../RELEASE_CHECKLIST.md) · [修改记录](CHANGELOG.md)
