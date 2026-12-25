# v1.5.2 基础汉化离线查错

以已发布的 v1.5.2 ZIP 和 Steam Build 25892462 为基线。下文按原版配置、方法名与源行号说明判定条件，未执行游戏进程。所列关卡用于复测定位。改译只进入[复核稿](changes.csv)。

## 确认的边界文案错误

### 9893 把允许的截止回合排除在外

- 实际 ZIP 的 `strings.yml` 中 `id_sheet_unit_kill_turn` 显示“在第 {} 回合前消灭单位”。英文 UI 原文 `base/localization/eng/ui.yml:224` 用 *Before Turn*，同一机制的编辑器提示 9332 用 *by the specified turn*，现译为“最迟须在指定回合内消灭指定单位”。原版简中为“在回合{}结束前摧毁单位”，其截止语义成立。发布译文把英文 UI 的歧义带进了中文。
- `lib/uoc2/common/sheets/objective_sheet.pyc` 的 `bonus_objective_sub_text:353–357` 对 `unit_kill` 模型传入唯一格式化实参，即目标的 `model.turns`。不传部队番号、阵营、剩余回合或奖励数值。无截止期限的 `turns=-1` 走 `id_sheet_unit_kill`，不使用 9893。
- `lib/uoc2/state/game/actions/turn.pyc` 的 `EndTurn.apply:268–274` 按 `turn_seq` 推进阵营行动阶段，整轮阶段结束才累加关卡全局回合。通常的行动阶段开始时，`StartTurn.apply:93–99` 遍历全部目标，首回合无部署阶段时走初始化分支。`lib/uoc2/state/entities/objective.pyc` 的 `ObjectiveState.set_state_start_turn:260–271` 对未终局目标调用模型。`lib/uoc2/state/entities/objective_models.pyc` 的 `UnitKill.get_state_start_turn:450–462` 在目标部队仍存在且**全局回合大于**期限时才最终失败。`UnitKill.future_state:438–442` 与 `get_state:444–448` 分别识别该部队的阵亡变更和已不存在。期限既不取玩家独有行动次数，也不只看敌方阶段。以下样本均为玩家先行动，紧接对手阶段仍属同一全局回合。修订为“最迟第 {} 回合消灭单位”。
- 9332 是剧本编辑器解释，9893 是额外目标面板上由模型参数生成的玩家提示。样本中的补给、声望、令牌、配属分队和司令部升级来自独立的奖励字段。目标达成时 `ObjectiveState._set_captured:293–301` 另记达成回合、结算分数／声望并发放对应奖励。`candidate_checks.py` 分别校验发布包和复核稿。后者特选第 1 回合作为边界样例。

按 Build 25892462 的 `*/data/**/objectives.yml` 解析模型，23 处 `unit_kill` 中有 17 处无期限、6 处使用 9893。下表是完整有限期样本，路径在 `_packages/` 下，表中的目录均读其 `objectives.yml` 和 `main.yml`。

| 关卡与文件目录 | 目标 ID、对象 | 截止回合 | 阶段顺序 | 奖励字段 |
|---|---|---:|---|---|
| 堡垒行动南线 `dlc8/data/campaigns/zitadelle.usc/scenarios/zitadelle_south` | 7，消灭第375步兵师，单位 132 | 6 | 轴心国、苏军 | 30 声望 |
| 塔曼 `dlc8/data/campaigns/kursk.usc/scenarios/taman` | 3，消灭第98步兵师，单位 498 | 5 | 苏军、轴心国 | 30 声望 |
| 同上 | 5，消灭第370步兵师，单位 494 | 5 | 苏军、轴心国 | 令牌 `objective_5` |
| 捕鲟与猎鸨 `dlc4/data/campaigns/stalingrad.usc/scenarios/crimea_1942` | 3，第47集团军，单位 102 | 1 | 轴心国、苏军 | 工兵配属分队 |
| 第3次哈尔科夫战役 `dlc4/data/campaigns/stalingrad.usc/scenarios/3rd_kharkov` | 7，第25坦克军，单位 365 | 1 | 轴心国、苏军 | 战区补给 |
| 伊庇鲁斯进攻 `dlc6/data/campaigns/desert.usc/scenarios/epirus_offensive` | 4，朱莉亚师，单位 49 | 1 | 盟军、轴心国 | 司令部升级 |

### 9329–9331 编辑器把严格小于写成“不得超过”

9329 兵力点损失、9330 配属分队损失、9331 城市及桥梁毁坏的提示继承了英文 *more than* 的包含性措辞。实际 `objective_models.pyc` 中 `LossMaxStep` 和 `LossMaxSpec` 继承 `_ObjectiveFulfilled`，其 `future_state`／`get_state:189–197` 在计数达到模型 `num` 时即最终失败。`DestroyMax.future_state`／`get_state:420–428` 同样如此。玩家面板 9894、9895、9897 已正确使用“少于 {}”。复核稿已把编辑器三句同步为“须少于 NUM”。原版资源含 23 处兵力点损失模型及 1 处摧毁数量模型，后者为 `dlc9/data/campaigns/berlin.usc/scenarios/prague_moravia/objectives.yml` 目标 7，`num=3`。未找到预置的配属分队损失模型，9330 的证据为编辑器选项和模型逻辑。

### 背面朝上的卡牌

按[机制说明纠错规则](../../REVIEW_PLAN.md#机制说明纠错)订正 9247，保留 8731、8732 的回收说明。原文及新旧译文见[逐条对照](changes.csv)。以下为 Build 25892462 的静态核查，代码路径相对 `lib/uoc2/`。

- **提示冲突**　`common/deck_ctrl.pyc` 的 `DeckCtrl._set_tooltip`（788–818）给已用的可复用牌填入免费或付费说明 8731、8732。在关卡允许用牌时，同一张牌还会显示页脚 9247。原版详情允许弃牌腾槽，页脚却禁止拖入回收栏。
- **操作和结算**　`state/proxy/deck_proxy.pyc` 107–119 和 `common/deck_ctrl.pyc` 215–223 区分使用与回收。`state/game/actions/card.pyc` 15–32、115–135 禁止再次打出已用牌，行动阶段仍允许回收。`state/campaign/campaign.pyc` 2018–2023 先移出卡牌，仅未用牌增加相应回收声望。1131–1133 在下次会议开始时重置仍留在牌组的可复用牌。
- **对照实例**　苏军“炮火准备”付费牌的回收值为 10（`_packages/base/data/entity_types/cards/arty_prep_soviet.yml`）。未用时回收可得 10 声望，用后回收腾出槽位、声望不变。若要下次再用，应保留此牌。
- **离线排版**　按 `tooltip_card.yml` 和 `tooltip_card.css` 的 `footer_text`，UI 150% 使用原版宋体常规体 21 px、宽 300 px。新稿保留一个末尾换行，自动排成 3 行，行宽 295、294、126 px，比稳定版多一行。拖放反馈与整框裁切未实测。

### 其他已核机制

| 序号 | 判断与依据 |
|---|---|
| 9333、9896 | 俘获时按失散官兵的兵力点累计，达到目标即可。对照 `state/game/actions/move.pyc` 127–136、`objective_models.pyc` 209–213、484–487。剧本 `prague_moravia` 目标 8 的阈值为 135。使用“战俘数”，不换算成人数，参数顺序为目标数、当前数。 |
| 9336、9337 | `colmar_pocket` 目标 4 以消灭单位奖励配属分队，目标 5、6 分别以占领、俘获奖励升级。见 `objective_rewards.pyc` 168–174、192–197 和 `state/entities/hq.pyc` 761–790。奖励按行动所属司令部发放，升级选项中仍有付费项。 |
| 9636 | `state/gamelike/gamelike.pyc` 864–870、913–919 按延迟顺序读取卡车数，到期才与可用数相加。三个计数器表示各回合转为可用的数量。 |
| 10031 | `state/game/combat.pyc` 110–114 和 1018–1019 按两格之间的通行条件判断，和 8568 的格边说明一致。 |
| 9891、9899、9902、9905–9907 | 存活、占领和守住分别核对。占领截止回合允许在该回合行动，`market_garden` 阿纳姆的 4／5 是绝对回合。337 份目标表未找到 `hold=0` 样本，编辑器中“守1回合”的特殊分支未做实测，暂不改。 |

## 简中字体缺字

第 2881、2882 条中 `Reşiţa` 的 `ş` 和 `ţ`，第 9129 条暗号中的 `č` 都会画成带叉方框。三处拉丁原文沿用官方简中，缺字不依赖 D1。按 `engine/gl/scratch.pyc` 的 `_ttf_font_filename` 与 `_ttf_font`，简中按控件选用字体，整行绘制时不逐字换字体。

| 位置 | 原生简中字形与字号 | 修订稿 |
|---|---|---|
| 2881 单位面板配属分队 | Noto Serif CJK SC Bold，16／24 px | 75毫米雷希察反坦克炮 |
| 2882 配属分队详细提示 | 同上，14／21 px | 与短名一致 |
| 9129 里程碑详情 | Noto Serif CJK SC Regular，14／21 px | “Zacnete s vystehovanim!” 即“开始疏散！” |

- 罗马尼亚资料记载该炮的名称和口径，中文用名与游戏地名 2232 一致。未补写原条目未列的年份。[罗马尼亚国防部军事期刊](https://gmr.mapn.ro/webroot/fileslib/upload/files/arhiva%20GMR/2021%20gmr/2021/4%20proceedings%202021/NISTORESCU.pdf#page=6) · [中国外交部对雷希察市的译名](https://www.mfa.gov.cn/gjhdq_676201/gj_676203/oz_678770/1206_679426/1206x2_679446/201705/t20170531_9344064.shtml)
- 游戏英文保留捷克语暗号“Začněte s vystěhováním!”。在词典内使用整句去附标转写，准确拼法仍见[复查表](changes.csv)的英文原文。中文释义采用与 263 同名的“开始疏散！”，按斯洛伐克国防部对该暗号的释义核实。[斯洛伐克国防部](https://www.mod.gov.sk/start-the-evacuation/) · [捷克国防部展览资料](https://www.mo.gov.cz/assets/multimedia-a-knihovna/publikace/vystavy/snp.pdf#page=6)
- 以 6 个 `*CJKsc-*.otf` 分别绘制原文，再将目标字符替换成 U+10FFFF，所得整行像素完全相同。拆分组合附标也不能恢复字符。原始词典 2,293 个不同静态字符有 3 个不支持，修订后 2,288 个全部覆盖。计数不含换行和制表符，不包括动态实参、玩家输入或未来 DLC。检查命令见[复查总表](README.md#离线验收)。

## 原版既有缺键及运行时边界

按[选择性补缺](../../REVIEW_PLAN.md#选择性补缺)逐项核实。Build 25892462 的原版英中词典和 v1.5.2 均缺[清单中的 10 个键](supplements.csv)。每一项都能定位到玩家可打开的控件。仅在复核稿补入，未动地图、剧本或正式包。

| 缺文 | 玩家操作与实际读取位置 | 复核稿 |
|---|---|---|
| 5 个目标全称 | 在剧本编辑器中“复制为独立剧本”，选中目标，打开“名称（全称）”。《通往斯摩棱斯克之路》目标 1、2、3、5，《苏沃洛夫行动》目标 2 | 用现有中英文短名组成全称，如“叶尔尼亚（Yelnya）”。地图、目标面板和结算仍用中文短名 |
| 1 个配属分队全称 | 《波尔多》盟军“比利牛斯”旅和“第九连”（879、880）。开启详细提示，查看配属分队图标 | 两处共用“西班牙民族联盟”，沿用 2830。UI 150% 原版宋体粗体 21 px 测宽 147 px，标题栏宽 255 px |
| 4 个司令部极简名称 | 复制剧本后查看“司令部极简名称”，或在战役关卡的同机轮流对战中切至所属阵营，打开司令部选择器 | 按各自原始标识补 AdA、6SS、1BA、Ka。6 处部署均无同图重名，详情页原有译名不动 |

**离线证据**　以原版文件构造输入，用内存对象代替窗口和写入目标，分别调用原查词、控件取值与名称生成逻辑。两份词典各取值 19 次（5 个目标框、2 个分队提示、6 个司令部编辑框和 6 个选择器标签）。稳定版均返回 `ERR`，复核稿均与清单相符。未启动游戏或实际复制、保存剧本，未验证实机裁切。

- **编辑器**　`main_screen/ctrl.pyc` 1049–1058、1733–1755 与 `lib/tools/prep/update_campaign.pyc` 61–74 说明复制时保留战役名册与关卡数据。`scenario_editor/edit_ctrl.pyc` 1952–1953、1973–1974 分别填入短名、全称和极简名称。普通目标面板 `common/sheets/objective_sheet.pyc` 181 只取短名。
- **确认编辑的限制**　`lib/tools/localization.pyc` 169–176 和 `scenario_editor/edit_ctrl.pyc` 1647–1669 按名称生成标识，汉字会转成下划线。纯中文全称会让叶尔尼亚与亚尔采沃、罗斯拉夫与德米多夫分别产生相同标识。按用户选择，五个全称保留英文，正序和逆序确认均未冲突。原有纯中文短名在编辑器重新确认时仍有同类风险。未改短名或编辑器逻辑。
- **分队与司令部**　`common/tooltips.pyc` 286–295 直取分队全称。`state/entities/hq.pyc` 46、90–92 继承战役名册，`game_world/ctrl.pyc` 3656–3666 为当前行动阵营查极简名称。原版 245 个标识末段为一至三个字母或数字的极简名均沿用末段，按同例保留本战役的 6SS，另一战役已有的 SS6 不改。以上未标根目录的代码路径均相对 `lib/uoc2/`。

**筛查范围**　原版 4,448 份 YAML 中有 55 个不同的文本标识未列入全局词典，含测试模板、设计说明和继承记录。科尔马包围圈单位 369 实际继承战役名册中的短名，部署表的失效引用无需补入。其余线索未逐项认定，本轮只处理上表 10 个键。

## ZIP 数字、格式及模块查找

- 唯一成员为 `UoC2_ZH_Proofread/localization/chi/strings.yml`，1,354,838 字节，SHA-256 为 `78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979`。用 PyYAML 纯 Python 与其 C 路径解析结果相同。节点检查确认 16,786 个顶层键、16,841 个字符串分支及 22 组复数映射。没有重复键、别名、合并键、无效标签或替换字符。保留一个故意只含半角空格的空提示键。
- 原版英文 39 个模块共 16,805 分支，按逻辑路径已全部覆盖。19 个英文 `/1` 叶键为数字，官方中文和正式 ZIP 均为引号内的字符串，属于原版语言结构差异。36 个中文独有叶键为 12 组的 `/2`、`/3`、`/4`，发布值逐组等同中文 `default`。`lib/tools/localization.pyc` 的 `_MyDefaultDict.__init__:17–23`、`__missing__:25–26` 有默认值规则，`LocalizationManager.get:223–237` 按第一个实参选分支，再把所有实参按序送入格式化。当前中文各同组分支和默认值相同，未发现因此改变显示的情况。
- 240 条含动态字段，共 298 个字段。逐条解析签名并以位置可辨的合成值格式化，有日期格式的用日期实参。已核对 16,805 个英中对应分支的参数、控制符、换行次数与首末换行。发布 YAML 有 1,427 个含换行的字符串，与英文相符，未见误留的字面转义序列或不可见控制字符。卡牌 n569 的 `//` 是相对官方简中唯一变化的卡牌分段符，同游戏英文 `cards.yml:68` 一致。v1.5.2 相对 v1.5.1 的 512 个实际变化值均保持这些字段和控制符签名。
- `lib/tools/localization.pyc` 的 `LocalizationManager.load_locale:98–110` 枚举各语言目录下的普通 `.yml`，通过资源包路径加载并合并为该语言词典，按顶层键查询，不要求中文镜像英语文件名。正式包只覆盖同一路径的简中字典。原版 10 个 DLC 的语言文本已并入本体语言目录。`LocalizationManager.get:208–221` 对简中缺键有条件回退。此 Build 的 `lib/library.zip` 内 `BUILD_CONSTANTS.pyc` 将 `PRODUCTION_MODE` 设为假，即使 `default_to_eng` 为假，英文有该键时仍可回退。此次 10 个键在英中均缺，直接查词仍返回 `ERR: 该键`。非本地化字面值原样返回。详见[回退与离线重放](../localization-trace/汉化逆向笔记.md)。

## 复核方法

使用仓库 Python `-B -X utf8` 从内存读取 ZIP 和 YAML。YAML 节点保留键类型与行号，按完整逻辑路径对照原版 39 个英文模块和简中字典。场景样本从实际目标、部队、司令部及分队类型 YAML 验证，调用关系按本机只读资源的方法名与源行号定位。词汇扫描用于发现额外路径，只有可核实的调用关系或模型行为才作为缺陷证据。未启动游戏。
