# T1 界面四项补证

对应 Build 25892462。本目录保存四项独立补证，原逐条记录保持原状。证据包括原版配置、字节码和隔离回放。隔离回放只用合成输入及记录型画布，未启动游戏、读取存档或触发实际界面。

## #9968 移动力惩罚

原版图例 `base/localization/eng/ui.yml:306` 指进入该格的总耗费。配对详文是 #8672、#8673（`base/localization/eng/tooltips.yml:1117–1122`），说明进入敌方司令部或 3 个兵力点的失散官兵所在格时，通常不足 3 点的耗费按 3 点计算。#8546 属于不同的地形火力压制说明。

原版 `lib/uoc2/state/game/router_units.pyc` 的 `unit_move_cost.<locals>.cost:98–104,112–121` 在能通行的数值分支命中条件时直接赋 `c = 3`。隔离回放以无道路、无河流、无敌方控制区且单位非虚弱为固定条件，比较四种目的格。基础耗费为 1 或 2 时，敌司令部和可见阻挡失散官兵都使总耗费为 3。基础耗费 4 的合成反例也返回 3。战争迷雾中失散官兵仍按原数值测算，`A` 特殊值和不可通行值走各自原有分支。

可以排除“额外加 3 点”和代码一律采用 `max(原耗, 3)` 的读法。`4 → 3` 是原版函数接收合成输入的结果。`base/config/terrain/t_MTN.yml:2–6` 给出山区步兵耗费 3 和雪地加 1 的配置，仍需具体关卡同时满足这些地形与触发条件，才能认定实际会显示该反例。若要保守表达，可考虑“移动惩罚（该格按 3 点计）”，另留 #8672 的详文与算法差异待场景取证。

## #9913 配属防空标志

`lib/uoc2/state/entity_types/specialist_types.pyc:14–15` 允许 `aa` 属性。`lib/uoc2/common/sheets/unit_sheet.pyc:642–674` 逐个使用实际配属标志拼出 `id_sheet_spec_flag_<flag>`。`lib/uoc2/state/game/game.pyc:1812–1814` 把 `aa` 和 `at`、`arty` 一起用于牵引配属的渡河停用判定。这些逻辑按能力标志工作。

检索全部 375 个安装版配属定义，`aa` 零条。原版两项 88mm Flak 41（`base/localization/eng/entities.yml:662–663,1092–1093`）对应 `ger_towed_at_dlc4_opt.yml` 和 `ger_towed_at_42.yml` 第 11 行，属性均为 `[towed, at]`。装备名里有 Flak 不会触发此中文短键。作为通用标志可考虑“防空”，但原版实际使用它的部队卡或在途卡仍无证据。

## #10110 弃牌符号和已知回收行为

原版 `base/localization/eng/ui.yml:478` 确有 `Discard (¢20)`。原版拖入回收栏通过 `lib/uoc2/common/deck_ctrl.pyc:215–219` 发出 `deck.discard`，由 `main_screen/campaign_ctrl.pyc:676–684` 或 `game_world/ctrl.pyc:4394–4397` 进入 `action_recoup_card`。隔离回放 `lib/uoc2/state/campaign/campaign.pyc:2018–2023`，未用侦察、海军炮击和空中舰队卡分别返还 5、20、30 点声望，已用状态直接调用内部回收方法时移除卡牌且声望保持原值。各卡 `base/data/entity_types/cards/*.yml:9` 有对应配置。实际能否拖动还受卡牌状态和界面条件限制。

可排除当前回收流程收取固定 20 点声望。安装版 `lib/uoc2`、`lib/engine` 和配置未找到此键的直接引用。动态拼键及确切展示入口仍待补证，不能从当前回收机制反推该旧键显示范围或付款方向。

## #10359 扩展移动

`lib/uoc2/game_world/ctrl.pyc:5046–5047` 的 `_tips_label` 调用 `tips_img`。`lib/uoc2/common/tips.pyc:50,67–86` 的第二张操作图配置包含选择、取消选择、移动和 `id_extended_move`。原生 `tips_img(2)` 在隔离画布读取 `tips/tip_02`，于 `(826,179)` 查此键并绘制简中文本层。原版教程 5（`base/localization/eng/tutorial.yml:23–28`）和教程 6（同文件第 207–208 行）说明同一机制由空格或滚轮触发，扩展移动与同回合攻击互斥。现译“扩展移动”可保留。

## 复跑

在仓库根用兼容安装版 PYC 的 CPython 3.14 运行。默认复算并与 `result.json` 逐字节对照。核实新基线后才使用 `--record` 更新本目录的结果文件。

```powershell
python -B -X utf8 ./UoC2-ZH/reports/text-quality/t1/interface/extra/probe.py --game '游戏根目录'
```
