# G1–G4 复核与技术选择

[研究入口](../README.md) · [D1 验收标准](TESTS.md) · [执行提示词](PROMPTS.md)

## 标题字体实验

[D1 Alpha 1 试装与验收](d1-alpha-report.md) · [54 个标题的处理记录](d1-alpha-names.csv) · [语言选择与预启动判定](d1-langguard-report.md)

上轮 [D1-E 联合离线复测](d1-acceptance-report.md)与[当时的 54 个未通过标题](d1-remaining.csv)保留为试装包的对照。

[自动补空格](d1-prefix-report.md) · [汉字间距](d1-refine-report.md) · [混排试验](d1-mixed-spacing.json) · [扩充字符集复测](d1-replay.json)

[同名部队跨兵种的间距复核](d1-profiles-report.md) · [标题与类型名册](d1-roster-report.md) · [标点紧排](d1-spacing-report.md)

[固定窗口标题位置](d1-position-report.md) · [等比缩小](d1-optical-report.md) · [逐像素避让](d1-clearance-report.md) · [负左边距](d1-bearing-report.md)

[窗口布局](d1-layout-report.md) · [共用窗口加宽的副作用](d1-shared-report.md)

[5,392 个标题联合选档](d1-population-report.md) · [整串精确匹配](d1-exact-report.md) · [48 个排除字段](d1-fallback-report.md)

[含阴影绘制与缺字](d1-paint-report.md) · [同路径字体和补丁竞争](d1-conflict-report.md)

[真实标题的 73 例复测](d1-real-report.md) · [直立三档与斜体对照](d1-upright-report.md) · [双份记录交叉校验](test_d1_real.py)

[未来荧黑 Compressed](d1-compressed-report.md) · [中文 calt 原型](d1-context-report.md) · [长度阈值与独立样本](d1-holdout-report.md)

[语言隔离](d1-language-scope-report.md) · [OTF、未来荧黑与得意黑对照](d1-candidates-report.md) · [先前的资源加载和缓存验证](d1-isolation-report.md)

## Gemini 交接

两份回稿均已复核。原稿按收到的字节归档，研究结论以复核记录为准。

| 任务 | 原稿 | 复核结论 |
|---|---|---|
| [G5 字体与授权](G5.md) | [回稿](G5-result.md) | [部分采纳](G5-review.md)，4 个文件均覆盖 39 个样本字符，未选定发行字体。 |
| [G7 隔离与回退](G7.md) | [回稿](G7-result.md) | [修订矩阵](G7-review.md)，共 11 项。T01、T08 见[离线选包](d1-language-scope-report.md)和[选项菜单切换](d1-langguard-report.md)。 |

## G1　按上下文选择窄字形（D1）

随游戏提供的 SDL_ttf 2.24.0 通过 [TTF_GetHarfBuzzVersion](https://wiki.libsdl.org/SDL2_ttf/TTF_GetHarfBuzzVersion) 返回 HarfBuzz 8.1.1。存在 TTF_SetFontSize 符号，但没有证据显示普通 Mod 能在绘制前调用它。采用两份自制字体做对照，实验组在连续 6 个匹配字符时触发替换，窄字形宽度设为原宽的 60%。字号固定为 30 px。

| 输入 | 对照宽度 px | 启用 calt 后 px |
|---|---:|---:|
| 2 字 / 5 字 | 60 / 150 | 60 / 150 |
| 6 字 / 8 字 | 180 / 240 | 108 / 144 |
| 4 字、空格、4 字 | 249 | 249 |
| 第29步兵师（摩托化）（缺编）对应符号序列 | 450 | 270 |
| 切回 2 字 | 60 | 60 |

[原始输出](d1-result.txt)各列依次为是否启用规则、输入、测宽、渲染表面宽和高。TTF_SizeUTF8 与 TTF_RenderUTF8_Shaded 的宽度一致。实验只证明矩形字形的选择机制。空格在本规则中中断匹配，混排和分段绘制需复测。不能据此推断真实汉字的可读性。

## G2　离线字号算法

[参考实现与 14 项测试](g2_fit.py)直接读取[原始测量](../probe-evidence.json)的 14 组记录。回稿的 80 个字号元组逐项相符。选择满足宽高且能证实为最大的字号。较高档数据缺失时返回 unknown，测完仍放不下才返回 overflow。

| 缩放与模拟安全宽 | 原字号可用 | 缩字改善 | 仍超限 | 数据不足 |
|---|---:|---:|---:|---:|
| 100% · 232 px | 1 | 4 | 2 | 0 |
| 100% · 222 px | 1 | 0 | 4 | 2 |
| 150% · 349 px | 1 | 4 | 2 | 0 |
| 150% · 339 px | 1 | 1 | 4 | 1 |

222 px 和 339 px 分别比原模拟值少 10 个物理像素。早期测量在首次容纳后停止，缺失的更小档位不能用线性缩放补齐。七个样例不足以推算全库修复率。

## G3　两处仍需独立验证的布局

- **方面军 UI-03。** 4197 在 240、230、220 px 下预计分别可用 15 档、14 档、下限仍超 2 px。测量借用部队字体。名义值 277.5 px 尚未扣除 cp_total，待核实 hq_name 的实际字体、title_right 内容宽度及指挥点区域。全名优先，缺失时退回短名。
- **目标 UI-01。** 5947 在 150% 模型的 12 档宽 198 px。无时限时余 59 px，示例第 3、4、10 回合分别缺 61、61、71 px。名称与时限分开绘制。优先留到目标栏专项比较时限另起一行、扩大区域和目标短名。当前不改地图 1667、目标 5947 或里程碑 8990。

## G4　其他路线与证据

[Steam 新闻](https://steamcommunity.com/app/809230/allnews/)可交叉确认 Courier 中文字体回退和界面缩放修复。[社区指南](https://steamcommunity.com/sharedfiles/filedetails/?id=1912050840)说明 YAML 资源补丁流程。[工坊](https://steamcommunity.com/app/809230/workshop/)的条目不证明存在脚本权限。回稿 8 个原始链接中 4 个未能直接读取，CSS 帖子与特定工坊包实现暂不作为决策依据。

| 路线 | 当前判断与重新评估条件 |
|---|---|
| A 原生适配、B 静态配置 | 场景大标题有 25→18 档，未见应用到名称。需确认实际消费属性的控件。 |
| C 逐键预设、D 字体 | 未找到逐键样式消费端。优先验证 D1 的字体隔离能力。 |
| E 正式插件、F 自定义控件、I 开发者协作 | 首轮扫描已查 co_names、部分字符串常量及动态执行符号，仍不能排除其他接口。若取得受支持的绘制前回调，重新评估真实动态字号。 |
| G 配置助手、H 外置窗口 | 可辅助管理或阅读。缺少原始文字时无法恢复已裁掉的番号。 |
| J 核心改造、K 图形后处理 | 前者维护和分发风险高，后者缺少完整字形与布局信息，暂不推进。 |

[旧版逐路线实验设计](https://github.com/Ned1uM/uoc2-zh/blob/e0eb5f78662cb08dfadc061258fada0c2b363394/UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)
