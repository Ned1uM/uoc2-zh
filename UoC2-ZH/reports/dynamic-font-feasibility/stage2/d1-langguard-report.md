# D1 · 部队标题的语言选择与预启动判定

**自动隔离仍未通过。** 原生窗口能按语言追加 CSS，但部队标题由面板样式单独绘制。20 组字体请求都无法让 `chi` 单独改用另一文件。28 个合成设置场景中，原生设置函数有 13 次返回 `chi`，仅 2 次符合保守的预启动候选条件。没有启用任何包。

[离线脚本](d1_langguard.py) · [脱敏证据](d1-langguard-result.json) · [可移植单测](test_d1_langguard.py) · [此前的包选择实验](d1-language-scope-report.md)

## 字体和 CSS 的作用范围

- **内建映射。** 取 `Scratch._ttf_font_filename` 两张替换表的键并集，加一个独立族作对照。5 个族与 `SUFFIXES` 中 4 种字形、字重组合逐一配对，传入 `chi/jpn/kor/eng/ger/rus`。与同一语言的原始部队标题相比，18 组改变六种语言的文件名，1 组只改变英、德、俄，1 组不变。每一组的简中、日、韩文件名都一致。日、韩是模拟代码。这里只比较原生解析的文件名，未验证 120 次请求的文件可用性。
- **共享文件。** 本轮先用 `uoc2/constants.pyc` 的原生规则校验四份基础面板 YAML。31 个显式字体样式中，简中标题与另外 26 个样式共用 `NotoSerifCJKsc-Bold.otf`，包含副标题和独立数值。覆盖这个文件会波及这些控件。`objective.bonus_description_font` 和 `score.objective_font_turns` 未填字重，原生校验补为 `normal`，直接交给 `_FakeCSSNode` 则默认 `bold`。此前[控件实验](d1-isolation-report.md)的前后路径对照仍有意义，统计共享字体文件时应先补全默认值。
- **语言 CSS。** 原生 `Builder._load_css:461–482` 在简中会为本机 `options.css` 追加 `options_chi.css`，英文仅取前者。基础 `sheet.css` 两者一致。模拟存在 `sheet_chi.css` 时，简中也会追加它。此处只记录交给 CSS 构造器的文件名。部队栏的 `Sheet.show_unit:73–74` 接收绘好的表面，标题走 `_render_unit_sheet:100` → `UNIT_SHEET.unit_font` → `paint_text:215` → `adjust_font:156` → `font_properties_no_css:116`。这条静态调用链没有使用窗口 CSS 选择标题字体，尚无证据证明该入口能控制标题。

## 合成设置对照

受控调用 `init_settings:223–278`、`yaml_load`、`validate_data` 和本 Build 的完整设置校验规则。模拟 Windows 正式环境、非 Deck。所有输入来自脚本中的固定字节串，Steam 查询、文件读取、保存和日志都由内存替身接管。原生加载函数中的 YAML 解码器换为仓库 PyYAML 6.0.5 的 `CSafeLoader`，只对照普通数据类型。结果列记录设置函数返回值或向外抛出的异常，不能推定最终界面语言或整款游戏的报错处理。

| 合成输入 | 设置函数结果 | 预判 |
|---|---|---|
| 明确请求简中，文件为 `language: chi`，模拟 Steam 英语 | `chi`，未查询 Steam | 候选 |
| 同上并指定有效的 `ui.scale: 150`，未提供 Steam 语言 | `chi`，未查询 Steam | 候选 |
| 有效的 `{}` 或仅含合法 UI 设置 | 默认 `eng`，未查询 Steam | 拒绝 |
| `language: chi` 但 `ui.scale: 130` 无效 | 整份设置失效，模拟 Steam 英语时为 `eng`，简中时为 `chi` | 均拒绝 |
| 文件缺失，模拟 Steam 为 `schinese` 或 `tchinese` | 两者都回退到 `chi` | 均拒绝 |
| 重复语言键、`eng` 和 `chi` 顺序互换 | 测得后一个值生效 | 均拒绝 |
| `zzz` 或 `CHI` | 原字符串通过设置校验 | 均拒绝 |
| 未闭合的列表、无效 UTF-8 | 分别抛出 `ParserError` 和 `UnicodeDecodeError` | 均拒绝 |

**判定边界。** 预判要求明确请求 `chi`、两份非空快照逐字节相同、文件显式指定 `chi`，并通过两种安全 YAML 加载器与完整设置校验。拒绝重复键、锚点、别名、合并键、显式标签及任何 Steam 回退。12 次模拟 Steam 查询均未放行。两份快照和请求均由场景给出，无法排除检查后设置又改变，也无法确认真实会话。候选仍需要[包冲突检查](d1-conflict-report.md)与独立的启动验证。

**选项菜单切换。** 模拟无活动地图的简中会话，调用原生 `OptCtrl.slot_menu_event:908–912` 选择英文，进入 `DebugCtrl.reload_css`。记录到模拟保存、清除表面缓存、重新读取设置、`set_language("eng")` 和 `system.reload_windows` 通知。证据表明普通选项菜单也会走这条路径。通知已拦截，未执行接收方。未观察到这两个函数直接重建包列表或面板常量。预启动判定无法保证切换后仍然隔离。

## 复现

在 `stage2` 目录执行。第一条仅使用标准库验证判定逻辑和归档记录。第二条需要 Windows Python 3.14、[既有探针](../probe.py)默认位置的可信 Build 25892462 及仓库随附的 PyYAML。实验前后核对本轮 24 个输入文件的路径与 SHA-256 汇总，涵盖本机代码、随附的纯 Python 校验库和基础样式，与旧探针的 24 项清单不同。脚本独立构造三份校验定义，未初始化游戏入口。默认只核对已有 JSON。

```powershell
python -B -X utf8 -m unittest -v test_d1_langguard
python -I -B -X utf8 d1_langguard.py
```
