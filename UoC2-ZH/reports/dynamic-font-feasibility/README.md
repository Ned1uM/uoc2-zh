# v1.6.0 动态字号专项 · 第一阶段技术可行性报告

## 1. 结论

基线为 v1.5.1 正式版、Git 提交 `cbbd20983503e1df8a51e83db943b45396f361c2`、Steam Build 25892462。主工作树原有四份历史考证文件的未提交删除保持原状；专项在独立工作树完成。

| 验证问题 | 结论 | 证据级别 |
|---|---|---|
| 游戏原生是否存在测宽后缩字号 | 存在。目标面板的场景大标题按宽度在25和18档之间选字号，并在小字号路径分行 | 本机原始字节码 |
| 部队详情标题原生是否逐名称缩字 | 未发现。部队名称以固定 unit_font 和 midright 锚点绘制 | 原始调用链、原生测量函数离线复现 |
| 独立资源 Mod 能否调整部队标题样式 | 在资源解析层成立。独立 unit.patch.yml 仅改变标题颜色，恢复包列表后颜色恢复 | 实际 get_yml、check_path、_patch_obj 离线调用 |
| 独立普通 Mod 能否注入逐次绘制的字号计算 | 当前 Build 未找到受支持、可维护的加载入口 | 资源加载、字体 schema 和应用模块扫描 |
| 短→长→短 | 离线用游戏原测量函数和游戏 SDL_ttf 实现22→16→22；原固定路径为22→22→22 | 独立测量进程，未接入游戏 UI |
| 方面军和主要目标名称 | 若未来取得受支持的绘制接口，算法可复用，但剩余矩形来源不同，主要目标存在字号下限仍放不下的情况 | 原始调用链及实际字形度量 |

**第一阶段结论为受阻。** 文字测量和动态字号选择在技术上成立，现有资源包接口只能更改静态样式，尚无法让算法参与游戏每次名称绘制。短→长→短的游戏内实测、样式探针的实际可见性、实际卸载回退和画面验收均未完成。按专项任务0的退出条件，这轮提交可行性报告及离线证据，不交付动态字号正式 Mod。

## 2. 原生调用链与可维护加载入口

以下文件均位于本机游戏安装目录，源行号来自编译代码对象；涉及动态执行的入口依据当前 Build 进行只读静态核查。未导入或运行游戏主程序。

### A. 部队详情面板

1. `lib/uoc2/common/sheet.pyc` 的 `Sheet.show_unit`（64行）调用 `ensure_unit_sheet`，参数包括实际 widget 矩形尺寸和当前单位。
2. `lib/uoc2/common/sheets/unit_sheet.pyc` 的 `ensure_unit_sheet`（28行）生成 scratch atlas 条目并调用 `_render_unit_sheet`（37行）。
3. `_render_unit_sheet` 字节码偏移2256–2450处读取 `UNIT_SHEET.unit_font`、`app.locale.get(unit.name_brief)`，随后直接调用 `paint_text(ctx, font, text, (w-u_waist, u_unit_h), ui_scale, align="midright")`。空名称回退为 id 文本。未在这条路径比较文本宽度，也未根据名称选择字号。
4. `lib/tools/draw.pyc` 的 `adjust_font`（151行）复制 font 字典，将 `font_size` 经 `scale_int` 乘 UI 缩放，再调用字体属性查询；该函数没有文本或可用矩形参数。`painted_text_rect`（207行）测量文本并按字体对齐，`paint_text`（214行）生成文字 surface 并绘制。
5. `lib/engine/gl/scratch.pyc` 的 `Scratch._extents`（218行）通过 SDL_ttf 的 `TTF_SizeUTF8` 获取宽高；`Scratch._ttf_font_filename`（236行）为 chi 将 LiberationSerif 映射到 **NotoSerifCJKsc-Bold.otf**，并以 `TTF_OpenFont` 加载，使用轻度 hinting。这比先前 NotoSans 近似测宽更接近实际渲染链。
6. `config/ui/sheets/common.yml` 的名义面板宽250、边框1；`unit.yml` 的标题22、腰部留白12、副标题16。字节码计算标题锚点时扣去面板边框和腰部留白。人物图像和阴影绘制可能进一步压缩安全区，因此不能把375 px直接认作150%下可用宽度。

### B. 原生可参考的字号适配

`lib/uoc2/common/sheets/objective_sheet.pyc` 的 `_render_objective_sheet`（37行）在2250之后取场景大标题，在偏移2524–2608处调用 `painted_text_rect` 并判断标题右端是否超限；偏移2694–2866处复制标题样式、使用 `small_title_size` 并调用 `split_text`。对应 `objective.yml` 的 title_font=25、small_title_size=18。该机制只在场景大标题这条绘制分支中生效。主要目标名和部队名是另外的绘制分支，没有复用它。

### C. 资源包加载与脚本入口核查

- `lib/uoc2/main.pyc` 接收 Steam 已安装包并调用 `paths.init_packages`；`lib/uoc2/paths.pyc` 的 `all_non_game_package_dirs`（267行）将工坊包根目录置于本地用户包之前，`_build_package_list`（270行）再加入官方游戏包。已通过 v1.5.1 实机日志确认当时语言包在 DLC10 至 DLC1、base 之前。
- `_Paths.get_yml`（496行）沿包优先级查找完整 YAML 及 `.patch.yml`，反转路径列表后以低至高顺序合并；`tools/yaml_.pyc` 的 `_patch_obj`（43行）递归覆盖字典或替换标量。
- `lib/uoc2/constants.pyc` 的 `init_constants`（928行）加载 common.yml、unit.yml 和 objective.yml，并应用各自 schema。模块 `font_schema` 将 `font_size` 验证为正整数，允许字体、颜色、阴影和装饰等静态属性，未发现基于文字长度的计算式、回调或 auto-fit 字段。
- `_Paths.__init__` 仅把游戏 bin 目录加入 sys.path。扫描游戏自有 engine、tools、uoc2 下 489 个 pyc、13,149 个代码对象，未发现常规用户资源包脚本注册或动态字体样式回调。匹配到的 `WorldView.load_dynamic` 和三个调用点属于地图瓦片及地形缓存加载。`uoc2.main` 有交互调试控制台参数，但未发现其作为 Mod 包自动加载接口的证据。
- 这些结论限定在已检查的本机 Build、资源配置和应用字节码。未穷举游戏原生二进制内部实现或开发者未公开的扩展入口，也未调用调试控制台修改游戏进程。

## 3. 独立资源样式探针

探针路径：[UoC2_DynamicFont_StyleProbe/config/ui/sheets/unit.patch.yml](resource-probe/UoC2_DynamicFont_StyleProbe/config/ui/sheets/unit.patch.yml)。

探针只定义 `unit_font.color: [1.0, 0.2, 0.2]`。不包含语言文件、字体文件或游戏程序。通过从游戏 pyc 提取的原始 get_yml、check_path 和 _patch_obj 函数，在受控包列表及普通 YAML 安全解析下执行：

| 状态 | 解析顺序 | 标题颜色 | 标题字号 | 其他 unit.yml 内容 |
|---|---|---|---:|---|
| 基线 | base/unit.yml | [0.91, 0.89, 0.86] | 22 | 原值 |
| 独立探针加入 | base/unit.yml → probe/unit.patch.yml | [1.0, 0.2, 0.2] | 22 | 原值 |
| 从受控列表移除探针 | base/unit.yml | [0.91, 0.89, 0.86] | 22 | 原值 |

路径检查、覆盖、反向恢复及其他样式等值断言通过。未将探针复制到游戏加载目录，未实际启动游戏验证画面颜色和卸载。这个探针验证静态配置资源通路，无法验证逐次字号适配。

## 4. 短→长→短实验

使用游戏自带 SDL2_ttf 2.24.0、SDL2.dll 和简中替换字体，调用从原字节码提取的 Scratch._ttf_font、Scratch._extents、Scratch.text_extents_no_css、Scratch.font_properties_no_css，以及 adjust_font、painted_text_rect、align_with_font。实验通过离线 app/scratch 上下文连接真实字形度量，未调用游戏主渲染器或绘制实际面板。

短名为14796“第999非洲师（缺编）”，长名为12409“第29步兵师（摩托化）（缺编）”，再返回14796。离线算法每次从默认的独立样式副本开始，逐档向16寻找满足宽度和实验垂直边界的最大整数逻辑字号。未成功时返回 overflow 及最小字号的宽度，未强行继续缩字。

### 100% 缩放（模拟可用宽232 px）

| 切换 | 原路径逻辑字号 / 字形宽 | 离线适配逻辑字号 / 字形宽 |
|---|---:|---:|
| 短 | 22 / 214 px | 22 / 214 px |
| 长 | 22 / 311 px | 16 / 226 px |
| 短 | 22 / 214 px | 22 / 214 px |

### 150% 缩放（模拟可用宽349 px）

| 切换 | 原路径逻辑字号 / 物理字号 / 字形宽 | 离线适配逻辑字号 / 物理字号 / 字形宽 |
|---|---:|---:|
| 短 | 22 / 33 / 321 px | 22 / 33 / 321 px |
| 长 | 22 / 33 / 467 px | 16 / 24 / 340 px |
| 短 | 22 / 33 / 321 px | 22 / 33 / 321 px |

固定锚点、字号恢复、共享样式字典保持原值、恰好容纳与超一像素的边界断言均通过。模型在100%和150%均选择在默认阈值内的最大字号，恰好容纳时为22，超一像素时为21。

实验宽度计算采用面板名义宽度减两侧边框、右侧腰部留白及4逻辑像素的附加安全间距。即100%时232 px、150%时349 px。实验垂直边界取正常短名22字号的字体矩形。屏幕上的人物图像、阴影、实际容器和点击区域尚未被纳入，因此此处的安全矩形仅为乐观的离线边界。真实游戏内仍可能需要更小可用宽度。

150%下额外样例：

| 序号 | 名称 | 离线结果 |
|---:|---|---|
| 13211 | 第3步兵师（摩托化）（缺编） | 17，339 px |
| 12409、14018 | 第29／60步兵师（摩托化）（缺编） | 16，340 px |
| 10798 | 第131“半人马”装甲师（缺编） | 下限16仍354 px，超5 px，返回 overflow |
| 10379 | 第101“的里雅斯特”摩托化步兵师 | 下限16仍378 px，超29 px，返回 overflow |
| 10848 | 第136“法西斯青年”装甲师 | 18，344 px |
| 14796 | 第999非洲师（缺编） | 22，321 px |

这一结果证明动态字号算法可以复用游戏实际度量，并证明原固定路径不会自行恢复/缩小字号。未证明这些名称在实际人物安全区中都能容纳。

## 5. 方面军和主要目标名称评估

| 显示位置 | 真实技术入口 | 当前限制 | 150%度量与处理方向 |
|---|---|---|---|
| 方面军标题 | `uoc2/game_world/hq_ctrl.pyc` 的 HQCtrl._init_sheet（135行），`hq_sheet.yml`、`hq_sheet.css` 的 hq_name / title_right | name_full 优先并回退 name_brief。标题 CSS 为20 px，指挥点34 px。Label.set_value 更新文本 stub；字号仍由静态 CSS 提供。没有找到按最终文本和压缩后 title_right 宽度调整字号的配置挂钩 | 4197 采用实际 CJK 度量在20、16、15、14档分别为317、254、232、222 px。示例剩余宽240 px时15可容纳，仍须实际测量CP宽度、标题行高和基线 |
| 主要目标名 | `_render_objective_sheet` 的偏移4540–4730（目标名称 Row）和偏移4902–5056（独立右对齐时限 Row） | 目标字体16、时限12；先算状态对应时限字符串及剩余宽度，否则仍可能交叠。现有场景大标题的小字号逻辑没有覆盖目标行 | 5947 在150%下默认16档约264 px，下限12档仍198 px。用实际“第4回合”和“第10回合”模板，时限估宽114/124 px。在名义预算257 px、保留6 px间距的示例中名称剩137/127 px，相比下限仍缺61/71 px |

方面军可能从动态字号受益。主要目标有明确的下限失败案例，即便获得接口也需要留给后续布局或短名方案。两条路径本阶段只评估，未接入算法、修改任何译文或改动游戏 UI。

## 6. 兼容性、风险与下一步边界

| 项目 | 具体情况 |
|---|---|
| 普通 YAML 资源包 | 可撤销配置覆盖。多个 Mod 修改同一路径时按优先级叠加，须在实际工坊及本地包共存时核对 |
| 动态实现 | 需要受支持的逐次名称绘制或控件布局回调，能够读取最终本地化文本、缩放、有效字体和真实安全矩形，并覆盖当前实例的字号 |
| 字体度量 | SDL_ttf 提供真实文字宽高，但实际 surface 的阴影、字形边缘、单位人物及裁剪范围仍需读取。缓存必须包含文本、字号、缩放、语言与布局状态 |
| 兼容与稳定性 | 当前离线代码对象为 Build 25892462 专项证据。游戏更新后需重新定位加载与绘制路径。调试控制台、非文档脚本执行方式或替换核心字节码不属于可维护资源 Mod |
| 发布决策 | 本阶段无可用动态运行入口。按附件要求停在可行性报告，继续保持 v1.5.1 正式版。只有可维护入口及实际短长短、卸载复测通过后，才进入后续两处实现 |

若游戏开发者提供扩展接口，建议最小契约包含以下能力：

- 单位标题绘制前回调，传入最终文本、字体样式副本、可用矩形、右锚点、缩放。
- 实际字体的测量 API，保留阴影、对齐、行高及点击区域。
- 允许对当前实例绘制的字号进行覆盖，并对控件更新、语言及分辨率变化重新测量。
- 支持独立包注册和卸载恢复，无需更改游戏核心文件。

## 7. 复现材料和基线指纹

- [probe.py](probe.py) 离线复现脚本。
- [probe-evidence.json](probe-evidence.json) 完整结果、全部字号尝试、相关 game 文件测试前后 SHA-256、静态扫描命中记录。
- [资源样式探针](resource-probe/UoC2_DynamicFont_StyleProbe/config/ui/sheets/unit.patch.yml) 只含一个静态颜色覆盖。

在当前独立工作树下复跑：

```powershell
python -B -X utf8 UoC2-ZH/reports/dynamic-font-feasibility/probe.py
```

复跑需匹配已安装的 Windows Build、Python 3.14 字节码格式和 v1.5.1 语言包。离线路径使用游戏自带 SDL_ttf 动态库，并在独立 Python 进程结束时释放字体句柄。生成的是研究证据，不是可分发的动态字体实现。

| 基线文件 | SHA-256 |
|---|---|
| uoc2.exe | `d93ed5dbde6f29e91fefee2f32365516cba522c11ce5be9e60bf4b4b06cdff93` |
| packages.yml | `16a453e5f0903a36bdcc41aa5ff33242ff085c7d260cf906c9863cece0d4377c` |
| lib/uoc2/common/sheets/unit_sheet.pyc | `af87b3afad34a94f80ebafeb43761aaef3ee08ed6efaa00dc9a17ab907feadb6` |
| lib/uoc2/common/sheets/objective_sheet.pyc | `0677bbbb8750bdbc1b6a7dd1b4c531011d27f72ed11cecbd27e766623b5efe89` |
| lib/uoc2/game_world/hq_ctrl.pyc | `d78e6320b34fcdf22e12ad3c3da18f4f25a285cf3aafa38ee657ee236b763a00` |
| lib/tools/draw.pyc | `1bd5d4587f4a778d77d8f359ffa2c38ba1db4a4b9c5d5b69e0a38a66e4f8ecfe` |
| lib/engine/gl/scratch.pyc | `21c83639619e7391b02bc7c779bc8be89cd0ce2f3ab988caea8dd1682df4db04` |
| _packages/base/config/ui/sheets/unit.yml | `9b07019261be7ec216a84fd4beb5c88ed3655412e72c7d645312144d17456287` |
| _packages/base/assets/fonts/NotoSerifCJKsc-Bold.otf | `2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b` |
| bin/win64/SDL2_ttf.dll | `86febaf2ca137e417808a646b5920cdd10d7093b30a2071abde40b012c923c3d` |
| installed_localization_sha256 | `9173ed7716e7509e8e4bc8ba2b8d0e208f0b406f4f79e2c8651c2aa2704b5883` |

原 v1.5.1 安装 ZIP SHA-256 `6c43c358ae52573bd2002ac7cf1bb03489ac33c60726bd2953a8ba8c6c892a43`。测试前后记录的游戏及安装语言文件指纹均一致；原仓库 17 项维护回归测试通过。当前语言 chi、UI缩放150%（仅查询设置），未启动游戏、安装探针、修改现有译文或正式版、推送提交。
