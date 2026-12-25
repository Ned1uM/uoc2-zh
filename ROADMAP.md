# 《统一指挥 II》界面增强研究路线

全项目阶段、版本及优先级以[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)为准。调用链、资源字段、离线证据和复查工具统一维护在主线[本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)。本页记录研究分支的方案及验收边界，具体执行以[项目状态](PROJECT_STATUS.json)及用户授权为准。

## 方案 B 与推进顺序

按 D1、D2、D3 顺序推进方案 B。定制字体提供整名排版，面板 YAML 只给指定面板字段接入字体或调整样式，中文专用 CSS 处理普通窗口。基础包维护译文，增强资源单独配套、验收与撤回。调用资料已归入主线，D1 Alpha 7、D2 Alpha 1 和 D3 Alpha 1 尚未开始开发。

| 阶段 | 路径 | 验收重点 |
|---|---|---|
| D1 · UI-06 部队名称 | [Alpha 6](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md)已离线验收，与 v1.5.2-rc.1 [联装实机初验](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)无异常。正式版沿用受测词典。后续 Alpha 7 拟为 16 个短名键、15 个不同标题补整名规则 | 按[主线试排](https://github.com/Ned1uM/uoc2-zh/blob/main/UoC2-ZH/reports/recheck-152/fit.md)复验复用规则、全部相关兵种、模型、徽章、蓝字及增援。对应全名键 16800 按实际控件另验 |
| D2 · UI-01 目标与计分 | 优先研究独立字体经 objective 面板 YAML 接入指定字段，保留 5947 现译。主目标用 `objective_font`，额外目标用 `bonus_name_font`。保留同字体字段中的奖励数字可读性 | 检查列宁格勒-诺夫哥罗德与柳班。目标存在时，地图优先读 5947，改 5947 会影响地图，即使 1667 仍为全称。里程碑 8990 独立保留全称 |
| D3 · UI-03 司令部 | 有新证据时优先试 `hq_sheet_chi.css` 的 `#hq_name`，查 4197、4190 和同类方面军。现译保留，UI-03 仍暂缓 | 核对地域、番号、层级、指挥点与将领。详情、选择器及增援提示分别核验 |

### D2 离线参考

对期限为正且未设 `no_length_modification` 的 `take_by_turn`、`take_hold` 目标，`game.yml` 的难度修正为简单 +2、普通 +1，经典和困难均不加。列宁格勒-诺夫哥罗德的主目标 1 因此可显示第 **2、3、4** 回合，柳班进攻战的额外目标 4 为第 **12、13、14** 回合。列宁格勒资源值 2 与早期[实机记录](UoC2-ZH/reports/v1.5.1-game-test.md)所载第 4 回合相容。

同 Build 的 SDL_ttf 在 UI 150% 离线测得下列文字需求，容器可用宽度按当前布局核算。尚未实机复核这些数值，也未验证方案 B 的修复效果。

| 场景与显示路径 | 需求与可用宽度 |
|---|---|
| 列宁格勒-诺夫哥罗德 · 追踪目标，主目标名称与时限 | 合计 378 px，可用 255 px |
| 柳班进攻战 · 追踪目标，额外目标名称与说明分两行 | 分别 231、232 px，每行可用 255 px |
| 两关 · 追踪分数 | 按场景测得 418 或 430 px，可用 337 px |

追踪分数由 `score.yml` 的 `objective_font` 和 `objective_font_turns` 分别控制名称和期限，另查已完成状态及分值。UI-09 的 26 条记录由计分函数拼接 `Destroy` 或 `Keep … Alive`，仅登记，保留共用短名。[目标、计分与地图调用依据](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

## 界面适配与实测

沿用[主线标准](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#界面适配与实测)。开启“忽略系统 UI 缩放”（`ui.ignore_system_ui_scaling: true`），**D1、D2、D3 统一以 UI 150%（`ui.scale: 150`）作为唯一设计与常规实机验收基准**。同一控件随界面等比缩放，字号、位置、字距、分行和容许遮挡共用一套规则。

- **面板。** 同一 Build、场景和窗口下观察文字与模型的相对位置。记录实际窗口尺寸与 UI 设置，按需对照官方中文、基础包、联装及撤回。不要求玩家切换缩放或分辨率重复测试。
- **离线。** 保留 100% 等其他比例的自动检查。取整引起的微小间距差异不单独阻止交付。出现实际裁切、缺字或遮挡关键信息时定位原因，有具体反馈再按原配置复现。Alpha 6 归档脚本的多画布检查保留用于复现。
- **增援。** 44 px 为内部绘字字号。仍在 150% 下单独核对部队和司令部增援的最终显示、屏幕边缘裁切与点击区。见[实机复测清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#实机复测清单)及[反馈台账](FEEDBACK.md)。

## 全量文本长度排查计划

见主线[全量文本长度排查计划](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#全量文本长度排查计划)。

## 长篇文本换行与排版优化

UI-08 随主线[长篇文本换行与排版优化](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md#长篇文本换行与排版优化)处理。先核对《冬季风暴行动》7894 电报与 7895 形势说明各自的控件和入口。150% 下简报弹窗正文名义宽 666 px，战役选关侧栏正文名义宽 414 px。战役开场弹窗移除形势说明，独立剧本分支保留该区域，实际关卡入口仍需核实。按控件整理普通正文断行，保留语义分段、列表、变量和控制符。换行替换成空格仍保留同样的分词边界，以 SDL_ttf 离线测宽，两个样本连写后在弹窗均由 6 行变 5 行，7895 在侧栏仍为 8 行。[控件与复现资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)

UI-02 保持关闭，UI-04 与 UI-07 保持暂缓。22 条暂译和后续考证按[主线路线图](https://github.com/Ned1uM/uoc2-zh/blob/main/ROADMAP.md)处理。
