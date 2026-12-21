# D1 · 部队标题与图像类型对应表

**5,392 个精确去重标题对应 9,357 个显式的标题—部队类型组合。** 1,845 个主编号关联多种类型，其中 783 个因合并同译名的不同编号而新增类型。显式组合覆盖 553 种类型，均有类型配置、v1.5.1 中文副标题与左右肖像路径。基础关卡的分段复算另找到 1,185 个带条件的补充组合，供人物避让的离线压力对照。 [对应表](d1-roster.json) · [读取接口](d1_roster.py)

## 静态配对与读取

沿用 [真实标题采样](d1-real-report.md) 的 428 份官方 `units.yml` 和主 n。只用官方记录中显式同时出现的 `name_brief`、`type` 建立主映射，共读到 12,031 次匹配的带类型记录。对同一中文显示文本，合并其不同本地化编号的全部类型；附表有 1,007 个非主编号到主 n 的映射。没有用单位名称字面或类型前缀猜配。对比旧例时，10379 应先归到主 n 10375，其显式类型为 `ita_inf_42`、`ita_mot_dlc6`。

- `load_pairs()` 返回 `dict[int, set[str]]`，键只有主 n。`load_aliases()` 提供旧编号到主编号的查询。
- `load_type_resources()` 返回各类型的 `definitions` 及 `portraits`。路径均相对游戏 `_packages` 目录。记录覆盖显式类型和额外分段类型的并集，共 589 种。所有类型均有官方定义、中文副标题及左右肖像，左肖像各只有一个官方路径。文件仅查存在位置，未读取图像像素或尺寸，也未收录任何游戏图像。
- 游戏单位详情使用 `unit_sheet.pyc:82–84` 的 `unit/{unit.type}/sheet_L`，战斗另使用防御方 `sheet_R`。`entities_view/unit.pyc:224–227` 从有效 `unit_type.name_brief` 取得 `type_brief`，部队详情在 `unit_sheet.pyc:107–113` 对其执行本地化。脚本从对应类型 YAML 取相同副标题键，并核对安装简中词典。

## 分段及日期边界

`CampaignDoc.get_upgraded_unit_type` 在 `campaign_doc.pyc:585–610` 先看分段按 unit ID 指定的字符串类型，再看按原 type 指定的替换，最后调用 `UnitTypes.get_history_unit_type` 查日期。`campaign_doc.pyc:543–546` 取分段首个非空 situation 中最早的基础场景日期。官方 `unit_type_upgrades.yml` 有英军装甲和新西兰步兵两条日期链；日期选择函数以游戏代码中的严格比较为准。

另扫描了 147 个具起日的分段，其中 72 份提供 `unit_types.yml`。仅对分段明确列出的**基础场景**中的无类型部队记录，通过相同 `.usc` 与 unit ID 取官方定义，再用原生函数推导条件类型。1,185 个新增组合涉及 883 个标题，按原 type 替换 1,174 个、按 unit ID 5 个、日期历史 6 个。每个条件组合记录一个基础关卡、分段、unit ID、原类型和日期。`load_segment_pairs()` 只返回这个单独集合。例如 12409 的显式类型为 `ger_mot_dlc4`，冬季风暴的受检分段另有 `ger_wmot_dlc4`。

这两张表分别反映官方显式配对和指定分段输入下的类型推导。分段声明可包含整数 ID 转交，`_Segment.get_unit_upgrades` 和 `Campaign._upgrade_units_for_segment` 另行处理；它会牵涉目标 unit ID 及名称，未在条件表中替原标题追加类型。带变体标记的场景、增援、战术卡、存档变化、玩家改名，以及其他包覆盖同名资源均超出本次映射。实机是否经过对应分支及哪个实例可选中仍待核实。

## 复现

在 `stage2` 运行。第一条重算官方静态记录和分段规则，默认逐字节校验归档；明确重录时加 `--record`。第二条用标准库核对归档与三个读取接口。

```powershell
python -I -B -X utf8 d1_roster.py
python -B -X utf8 test_d1_roster.py
```
