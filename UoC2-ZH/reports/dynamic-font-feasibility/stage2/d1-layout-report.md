# D1 · Sheet 尺寸链与简中 CSS 加宽入口

**Build 25892462 的隔离布局在 100% 和 150% 下分别得到 320×490 和 479×734 px 的 `Sheet` 窗口。** `sheet_chi.css` 能只为 `chi` 扩大窗口，英、日文对照仍用原尺寸。这个入口影响整个简中 `Sheet`，`unit.yml` 仍从官方路径读取，标题字体族仍为 `LiberationSerif`。 [27 组数据](d1-layout.json) · [复现脚本](d1_layout.py)

## 尺寸与缩放链

| 源位置 | 静态证据 |
|---|---|
| `base/config/ui/yml/sheet.yml`；`base/config/ui/css/sheet.css:2–9` | `sheet` 只有一个 `#content` 子节点。根窗口四边 padding 35 px，子节点显式宽 250、高 420 px。`shared.css:9–15` 还有纵向流与子节点内侧 padding。原生布局复算中，内侧 padding 未扩大显式子节点尺寸。 |
| `uoc2/game_world/ctrl.pyc:3574–3579`；`engine/ui/builder.pyc:281–300,437–457,461–475` | 游戏创建 `sheet.yml` 和 `sheet.css`，随后把 `Sheet` 加到窗口。构建器加载常规 CSS，若存在再追加 `sheet_<language>.css`。按原生样式、布局和布局矩形创建窗口。当前所查官方包只有基础 `sheet.css`。 |
| `tools/css/css_node.pyc:77–78,126–158`；`tools/css/css_properties.pyc:117`；`tools/css/layout.pyc:1329–1347,1387–1391` | 宽高与每条 padding 边独立执行 `int(value × scale)`。150% 时四边 padding 各 52 px，内容宽高 375×630 px，形成窗口 479×734 px。 |
| `engine/ui/window.pyc:121–130`；`uoc2/common/sheet.pyc:64–74`；`tools/rect.pyc:215–222` | `add_widget(Sheet)` 未指定子矩形，使用窗口矩形的 `to_origin()`，保留其完整宽高。`Sheet.show_unit` 将此矩形的整数宽高传给 `ensure_unit_sheet`。 |
| `uoc2/common/sheets/unit_sheet.pyc:37–64,96–105` | 渲染器按传入宽高创建表面。去掉双边 shadow 和 border 得到局部宽 `w`，标题在 `(w − waist, unit_h)` 右对齐。在完整离线表面上需要给这两个坐标各加一次 shadow。 |

`base/config/ui_scaling.yml` 的 `enabled` 包含 `sheet`。构建器与部队标题渲染器均按这一标识决定是否使用大于 100% 的 UI 设置。隔离对照从启用集中移除 `sheet` 后，请求 150% 仍按 100% 计算窗口、标题锚点和 22 px 字号，语言专用 CSS 仍能选中。这里控制的是整张 Sheet 的缩放。

## 宽度覆盖对照

探针在隔离包用 `sheet_chi.css` 仅修改 `#content` 宽度，原生查找确认文件选择。从实际规则提取尺寸项，使用游戏的 CSS 属性缩放、布局与尺寸取整函数复算，再按渲染函数的公式计算坐标。未初始化完整 UI 或合成画面。所有坐标以窗口渲染表面为原点，单位为物理像素。

| `chi` 内容宽设置 | 100% 窗口 | 100% 标题锚点 | 150% 窗口 | 150% 标题锚点 |
|---|---:|---:|---:|---:|
| 250 px，原值 | 320×490 | (271, 63) | 479×734 | (407, 94) |
| 298 px，+48 | 368×490 | (319, 63) | 551×734 | (479, 94) |
| 330 px，+80 | 400×490 | (351, 63) | 599×734 | (527, 94) |

在 shadow 平移后的标题局部坐标中，三组的右锚 x 分别为 236／355、284／427、316／475。原探针的 232／349 px 是对基础局部锚点另扣间距得到的模拟预算；新增的窗口宽度不能自动当成实机可用宽度。英、日语在两组覆盖下仍只加载 `sheet.css`，各自保持 320×490 和 479×734 px 的基线。标题 YAML 和粗体字号均与同缩放基线一致。

## 影响范围

`Sheet.show_combat`、`show_info`、`show_legend` 在 `uoc2/common/sheet.pyc:76–89` 也取同一个 `self.rect.int_size()`。战斗、目标、积分和图例渲染均用该宽高创建表面，再各自计算内容区，例如目标、积分和图例的标题排版判断直接读取内部 `w`。部队副标题与主标题共享右锚，数值及其他子区域仍用各自的布局字段。若进一步采用加宽 CSS，应以整张简中面板为验收范围。实机窗口对屏幕的锚定、人物和边框占用、阴影与点击区均未在本探针验证。 [语言隔离范围](d1-language-scope-report.md)

## 复现

在 `stage2` 使用已核验 Build 25892462、基础 v1.5.1 与 Windows Python 3.14 运行。默认重算并逐字节校验归档，明确更新时追加 `--record`。临时 CSS 随运行清理。

```powershell
python -I -B -X utf8 d1_layout.py
```
