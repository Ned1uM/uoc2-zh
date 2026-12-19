# 关卡日期标签专项复核（scenario_dates_01）

本轮按剩余词条与数值风险优先复核 `scenario_data` 中尚无独立复核记录的全部日期标签。主代理逐项对照英文显示日期与中文候选的年份、月份、日及缩写年份，关卡日期再核对相应游戏 `main.yml` 的 `start`。同类短日期有可直接解读的数值依据，无需另行派工或开发工具。具体逐条依据见 [生效分片](../reviews/R_scenario_dates_01.jsonl)。

- 战役年份及范围 5 条，关卡完整日期 275 条，合计 280 条。全部现有译文准确传达英文显示日期，无实际改译、无新增译文存疑；不改变原英文日期语义。
- 275 个关卡全部定位到唯一实际定义，266 条显示日期与 `start` 一致。另 9 条英文、原版中文和候选中文显示日期一致，但与关卡定义不同。源资源差异单列，待用户后续授权核查实际显示和意图。
- 7092 英文 Novemeber 为 November 的拼写错误，当前 1942 年 11 月 8 日与关卡起始日期一致；保留精校译文。
- 覆盖的关卡数据包：base（56）、dlc1（25）、dlc10（14）、dlc2（24）、dlc3（11）、dlc4（25）、dlc5（11）、dlc6（21）、dlc7（25）、dlc8（31）、dlc9（32）。

## 原始显示日期与关卡定义不一致

| 序号 | 官方中英文显示日期（译文保持） | 关卡 start | 游戏数据文件 |
|---|---|---|---|
| 6863 | 1942年9月15日（September 15th, 1942） | 1942-09-13 | `dlc4/data/campaigns/stalingrad.usc/scenarios/baku_coup/main.yml` |
| 6874 | 1942年9月20日（September 20th, 1942） | 1942-09-10 | `dlc4/data/campaigns/stalingrad.usc/scenarios/batumi/main.yml` |
| 6911 | 1941年8月18日（August 18th, 1941） | 1942-08-18 | `dlc2/data/campaigns/barbarossa.usc/scenarios/dnieper_crossings/main.yml` |
| 6921 | 1942年12月12日（December 12th, 1942） | 1942-11-12 | `dlc6/data/campaigns/desert.usc/scenarios/el_agheila/main.yml` |
| 6954 | 1944年11月16日（November 16th, 1944） | 1944-11-11 | `base/data/campaigns/west.usc/scenarios/hurtgen/main.yml` |
| 6962 | 1942年9月1日（September 1st, 1942） | 1942-08-09 | `dlc4/data/campaigns/stalingrad.usc/scenarios/kalach/main.yml` |
| 6987 | 1944年8月1日（August 1st, 1944） | 1944-09-01 | `base/data/campaigns/west.usc/scenarios/lombardy_liguria/main.yml` |
| 7022 | 1945年1月1日（January 1st, 1945） | 1945-02-01 | `dlc9/data/campaigns/balaton.usc/scenarios/ploiesti/main.yml` |
| 7069 | 1945年4月4日（April 4th, 1945） | 1945-04-05 | `base/data/campaigns/west.usc/scenarios/sweep_to_the_elbe/main.yml` |

本轮仅同步验收分片和本报告。其余 `scenario_data` 中关卡及战役名称仍待复核；未达集中合并节点，主文件、汇总表、候选包和标签沿用上次合并的记录。
