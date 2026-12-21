# D1-A 至 D1-C 部队标题字体隔离结果

**控件级离线字体选择通过，语言隔离失败。** 独立资源包能选中自定义字体，无须替换共享字体。单字段 `unit_font.font_family` 补丁会同时改变简中、英语、日语、韩语及俄语的部队标题。当前补丁不满足仅增强简中显示的条件，暂停制作完整字体及实机验证。

## 基线及复现

- Steam Build 25892462，基础汉化 v1.5.1；`verify_evidence.py` 通过，`g2_fit.py --test-only` 14/14 通过。
- 第一阶段归档中的 24 项指纹与本机一致。安装的 `strings.yml` 和 v1.5.1 清单相符，正式包 ZIP 指纹符合清单。试验前后已核对全部 24 项及额外读取的 compatibility.pyc 指纹。试验中实际选择的字体文件也逐项核对未变化。
- 新增 [d1_isolation.py](d1_isolation.py) 与 [脱敏结果](d1-isolation-result.json)。程序在 `stage2` 中临时创建隔离包树，复制基础包唯一的语言 YAML，生成自制几何识别字体和单字段补丁，最后删除该临时树。游戏及本机汉化目录均为只读输入。
- `paths._build_package_list(False)` 使用真实包枚举函数，离线场景不验证 Steam DLC 权属；本机全部已存在的官方包作为只读资源来源。实际包选择、YAML 路径、递归合并及 SDL_ttf 字体打开均使用所附游戏代码或二进制的对应函数。使用替身提供必要的状态和依赖，不初始化游戏模块或图形环境。

从 `reports/dynamic-font-feasibility` 目录运行下列命令。需要 Windows Python 3.14、上述本机基线和 FontTools 4.69.1。若 Python 环境已装 FontTools，可省略 `--wheel`；游戏和本机语言目录不同则传入 `--game` 和 `--installed`。

```powershell
python -B -X utf8 stage2/verify_evidence.py
python -B -X utf8 stage2/g2_fit.py --test-only
python -I -B -X utf8 stage2/d1_isolation.py --wheel "<本地 FontTools wheel>"
```

## D1-A 字体解析及包限制

以下行号来自本机 Build 的 Python 字节码源位置。研究仓库没有收录游戏代码或字体。

| 文件与位置 | 发现 |
|---|---|
| `uoc2/constants.pyc:23,711,951–953` | `font_schema.font_family` 为 `str`，默认 LiberationSans，`unit_font` 使用此 schema；启动加载 `unit.yml` 后赋给 `constants.sheet.unit`。本轮静态验证字体族的类型约束，未调用完整启动 schema 验证链。 |
| `engine/gl/scratch.pyc:236–249` | 简中、日语、韩语仅对预置的 Courier、LiberationMono/Sans/Serif 家族进行替换。标准 LiberationSerif 粗体选择 `NotoSerifCJKsc-Bold.otf`；唯一命名的未知家族按字形样式和字重拼为 `UoC2D1Isolation-Bold.ttf`。 |
| `uoc2/paths.pyc:168,267–282,356–362,445–449,496–526,561–573` | `font_dir_abs` 通过原函数生成，路径为 `assets/fonts`，从包列表按序查找；YAML 基础文件与补丁按原逻辑返回。单独的字体文件和 `unit.patch.yml` 经 `packages.yml` 的 `not_moddable`、`addable` 规则静态核对没有命中。隔离执行启用原生 `check_path`，未执行完整包启动检查流程。 |
| `engine/gl/scratch.pyc:251–267` | 字体以 `(name, size, text_decoration)` 为索引缓存；首次打开前经 `font_dir_abs` 取路径，随后直接调用 `TTF_OpenFont`。若独立文件不存在，离线新 Scratch 对残留自定义样式报告 `AttributeError`，未观察到自动回退。 |

## D1-B 基础 → 加入增强 → 撤回

隔离包包含 `config/ui/sheets/unit.patch.yml` 和 `assets/fonts/UoC2D1Isolation-Bold.ttf` 两项，补丁只设置 `unit_font.font_family: UoC2D1Isolation`。A 与 A2 禁用该包，B 启用该包。三次均由真实包列表构建函数重新枚举。语言 YAML 的选择路径和 SHA256 三次相同。

| 语言 | A 使用字体 | B 使用字体 | A2 使用字体 |
|---|---|---|---|
| chi | NotoSerifCJKsc-Bold.otf | UoC2D1Isolation-Bold.ttf | NotoSerifCJKsc-Bold.otf |
| jpn、kor | NotoSerifCJKsc-Bold.otf | UoC2D1Isolation-Bold.ttf | NotoSerifCJKsc-Bold.otf |
| eng、rus | LiberationSerif-Bold.ttf | UoC2D1Isolation-Bold.ttf | LiberationSerif-Bold.ttf |

结果 JSON 记录了真实选择的根目录相对路径、SHA256、打开的文件、字号及测量宽高。`$GAME` 表示游戏根目录，`$ISOLATED` 表示临时隔离树。B 的五种语言均打开 `$ISOLATED/mods/UoC2_D1_IsolationProbe/assets/fonts/UoC2D1Isolation-Bold.ttf`，指纹为 `67bfaa25fdd9e74368c60405a7987e41f840ec0a316ed910d4a8a3d8dfd3ff98`。

固定 22 px，使用同一识别串 `甲乙丙丁戊己AB29（缺编）` 测量文件加载差异。简中标题的 A/B/A2 为 277×32、154×22、277×32 px。副标题（16 px）三次均为 201×23 px，数值字体（22 px）均为 277×32 px。测试字体为矩形标记，且非东亚语言原字体可能缺测试串中的汉字；这些尺寸仅用于识别加载结果与核对控制组的一致性，无法评估阅读体验。

## D1-C 控件范围及缓存

- 归档了五种语言下 `unit.yml`、`combat.yml`、`objective.yml` 和 `score.yml` 共 31 个显式 YAML 字体样式的选择。每种语言仅标题 `unit.unit_font` 的文件发生变化。其余 30 个样式路径和指纹保持一致，三次控制组解析记录的摘要相符；部队副标题和数值字体另经实际 SDL_ttf 打开与测量。未测试 HQ CSS 及其他类型的资源包竞争。
- `uoc2/common/sheets/unit_sheet.pyc:100–109,165` 将 `name_brief`、`type_brief`、数值分别交给 `unit_font`、`unit_type_font`、`value_font`。在所附 uoc2、engine、tools 的全部 `.pyc` 中静态查找 `unit_font`，仅找到该绘制函数和常量 schema 的直接引用。该搜索不排除动态访问和其他未覆盖的路径。
- `tools/draw.pyc:214–218` 的 `paint_text` 调用 `adjust_font` 和 `Scratch.text_surface`；`engine/gl/scratch.pyc:86–91,175–176` 将文字传给 `_render_text` 并作为整串 UTF-8 交给 `TTF_RenderUTF8_Shaded`。整串传递由静态调用链支持，实际标题绘制未运行。
- `uoc2/common/sheet.pyc:64–74` 的 `Sheet.show_unit` 再次调用 `ensure_unit_sheet`，后者在 `unit_sheet.pyc:28–34` 为面板申请由 `Scratch.uniq` 区分的图集键。`unit_sheet.pyc` 模块级常量 `UNIT_SHEET` 指向 `app.constants.sheet.unit`。仅据这些证据无法确定包切换后游戏是否重新读取配置、重置字体缓存或刷新现有面板。
- 在同一离线 Scratch 实例中，A2 恢复 A 的配置后复用 A 的字体句柄，B 的字体句柄与 A 不同。B 在五种语言中共用同一个自定义字体句柄。撤回包后刻意保留 B 的样式，仍会因缓存命中返回已删除包的字体句柄。调用 `clear_surface_cache` 也未清空 `_fonts`。新建 Scratch 时残留 B 样式无法找到字体并抛出异常，恢复 A 样式后可正常打开原字体。此项验证的是离线缓存行为，实际游戏热切换和卸载仍待授权后验证。

## 停止点

D1-A 的静态解析及政策检查，以及 D1-B 的独立资源选择和恢复均得到正向证据。D1-C 的标题专用控件范围在已测离线路径获得支持，但语言隔离不通过。暂无真实按空间调整字号的证据。

建议下一阶段先查找游戏支持的按语言样式选择机制并获得可复现的离线证据，再决定 D1 是否继续。当前几何字体与临时补丁均已清理，不进入完整字体制作、增强资源包交付或游戏测试。
