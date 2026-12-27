# 简中精校工作区

[接手](SOL_HANDOFF.md) · [复核规则](REVIEW_PLAN.md) · [进度](PROGRESS.md) · [版本与验收](../VERSION.md) · [安装](../README.md) · [排版基准](../ROADMAP.md#界面适配与实测) · [发布后复查](reports/recheck-152/README.md)

[v1.5.3 军事专名复核](reports/v1.5.3-military.md)已纳入[基础正式版 v1.5.3](reports/v1.5.3-stable-acceptance.md)。配套[增强正式版 v1.1.0](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0/UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)（D1、D2），仅需 D1 可沿用 v1.0.0。D3 已确定[复用 D2 字体](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/DEVELOPMENT.md#d3-字体复用)，仍在研究阶段。配套版本和验收边界见[版本兼容表](../README.md#版本兼容表)与[两包发布清单](../RELEASE_CHECKLIST.md)。

## 工作数据

- `batches`、`reviews` 和 `review_queue` 保留初审、复核及交接证据。实时进度运行 `python -B -X utf8 tools/project_status.py`。按[集中合并规则](REVIEW_PLAN.md#集中合并)用 `merge.py --apply` 生成 translation_status.json、进度和[对照表](reports/comparison.csv)。常规复核按 20% 节点合并，全量完成后的授权旧项改译用 `--corrections`，复核计数不变。派生结果由对应脚本生成。report.py 生成[离线页](index.html)，其内容以最后导出时为准。
- [汉化调用索引与复验](reports/localization-trace/)以 v1.5.2 为基线，另列 v1.5.3 沿用的候选译文，共 297 条修订及 10 条补缺。按序号或键名定位资源、控件、动态参数与计分拼接。
- [术语表](GLOSSARY.md) · [文体](STYLE_GUIDE.md) · [风险线索与专名依据](ISSUES.md) · [待裁决](reports/questions.csv) · [早期记录](REVIEW_HISTORY.md)
- [第一阶段调查](../UoC2-phase1/README.md)和[源指纹](../UoC2-phase1/inventory/files.json)只读。prepare.py 会重建任务及确认样本，仅用于隔离环境复现初始数据，日常禁止运行。

## 按改动检查

从本目录执行 `python -B -X utf8 tools/脚本名.py`。表中报表由对应脚本写入，获准更新时再运行。出现异常先查因，检查后核对修改范围和[格式表](reports/format.csv)。

| 改动 | 检查与结果 |
|---|---|
| 词条索引、游戏 Build 或控件来源 | 按[离线复验](reports/localization-trace/README.md#离线复验)运行单元测试、`probe.py` 和 `trace.py --verify`。默认不写入 |
| 术语或专名 | check_terms → [术语差异](reports/terms.csv)，未覆盖词组人工联查 |
| 复数、标签、动态参数 | check_interface → [界面样例](reports/interface.json) |
| 教程目标、按钮和说明 | check_tutorial → [教程引用](reports/tutorial.json) |
| 候选和[选择性补缺](REVIEW_PLAN.md#选择性补缺) | `check_release_153.py` 验证两版 ZIP 和受控新增，`check_revisions_152.py --historical` 重放旧稿，`check_unit_review_152.py` 核对 v1.5.2 |
| 已构建版本的本体及 DLC 目标引用 | `check_scenario_refs.py <版本>`，默认只读，加 `--report` 才生成报告 |
| 合并规则、键型、格式或发布 | preflight → [YAML 回读](reports/preflight.json)和[风险线索](reports/screening.csv)，只写验收报表 |

[官方更新与回退](../MAINTENANCE.md) · [完整发布检查](../RELEASE_CHECKLIST.md) · [修改记录](CHANGELOG.md)
