# 《统一指挥 II》界面增强研究路线

全项目的阶段、版本号和工作优先级以[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)为准。本页只记录 D1、D2、D3 的研究顺序与验收边界，具体执行以[项目状态](PROJECT_STATUS.json)及用户授权为准。

## 阶段与交付条件

| 研究顺序 | 范围 | 验收重点 |
|---|---|---|
| D1 · UI-06 部队名称 | [Alpha 6](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md)已离线验收，与 v1.5.2-rc.1 通过[联装实机初验](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)。正式版沿用受测词典，D1 仍为试装包 | 同场景对照基础包单装、联装和撤回。检查极长名、徽章、模型关键部位，单独验证增援窗最终显示和点击区 |
| D2 · UI-01 目标栏 | 独立检查目标名称、时限与奖励 | 对照列宁格勒-诺夫哥罗德战役与柳班进攻战。地图 1667 和里程碑 8990 保留全名 |
| D3 · 司令部及其余长名 | 按遗留问题安排。UI-03 保留现译，有新证据时再核查 4197、4190 和同系列方面军 | 核对地域、番号、层级与指挥点的可读性 |

主线[发布后复查](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/recheck-152/README.md)的修订尚未合并。基础包[史实纠错规则](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/REVIEW_PLAN.md#史实纠错)及 [v1.7.0 考证规划](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#v170-军事历史考证)以主线为准，研究分支保留已测词典。若换用新词典，按[24 个名称键的试排](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/recheck-152/fit.md)复验整名、兵种配对及适用控件。现有联装结论限于受测组合。

## 界面适配与实测

沿用[主线标准](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#界面适配与实测)。开启“忽略系统 UI 缩放”（`ui.ignore_system_ui_scaling: true`），**D1、D2、D3 统一以 UI 150%（`ui.scale: 150`）作为唯一设计与常规实机验收基准**。同一控件随界面等比缩放，字号、位置、字距、分行和容许遮挡共用一套规则。

- **面板。** 同一 Build、场景和窗口下观察文字与模型的相对位置。记录实际窗口尺寸与 UI 设置，按需对照官方中文、基础包、联装及撤回。不要求玩家切换缩放或分辨率重复测试。
- **离线。** 保留 100% 等其他比例的自动检查。取整引起的微小间距差异不单独阻止交付。出现实际裁切、缺字或遮挡关键信息时定位原因，有具体反馈再按原配置复现。Alpha 6 归档脚本的多画布检查保留用于复现。
- **增援。** 44 px 为内部绘字字号。仍在 150% 下单独核对部队和司令部增援的最终显示、屏幕边缘裁切与点击区。见[实机复测清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#实机复测清单)及[反馈台账](FEEDBACK.md)。

## 全量文本长度排查计划

见主线[全量文本长度排查计划](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#全量文本长度排查计划)。

## 长篇文本换行与排版优化

见主线[长篇文本换行与排版优化](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#长篇文本换行与排版优化)。
