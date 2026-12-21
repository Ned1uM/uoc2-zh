# G5 · 简中标题字体候选与再分发证据调查

- **查阅日期**：2026年12月21日
- **目标环境**：《统一指挥 II》（Unity of Command II）Windows Steam Build 25892462；基础简中包 v1.5.1；离线实验环境 SDL_ttf 2.24.0 / HarfBuzz 8.1.1；目标字号逻辑 22 px（150% 缩放下物理 33 px）。
- **声明**：本报告仅基于公开可查证的上游原始资料整理条款证据与技术事实，**不构成法律意见或法律保证**。未下载或转交任何字库文件，未使用游戏随附字体作为可分发来源。所有“预测/推断”均已显式标注，与“已查证事实”和“证据缺口”区分。

---

## 1. 结论总览：首选、备选与暂不推荐

在“零费用、可独立指定部队详情顶部标题字体、优先原生窄体简中粗体、允许本地制作小样及后续免费 Mod 再分发”的约束下，调查结果如下：

| 定位 | 候选字体（上游家族） | 核心理由 |
|---|---|---|
| **首选（原生窄体实验）** | **未来荧黑 Glow Sans SC Condensed**（`welai/glow-sans` v0.93） | **唯一查证到具备原生多字宽家族（含 `Condensed` 与 `Compressed`）且支持简体中文多字重、采用 SIL OFL 1.1 的开源静态 OTF 家族**。但仓库已于 2023-08-27 归档，官方明确说明存在部分汉字缺失、算法生成轮廓质量瑕疵及无 `ccmp`/`locl` 特性，**必须通过实机/小样严格筛选**。 |
| **备选 1（风格化窄体）** | **得意黑 Smiley Sans**（`atelier-anchor/smiley-sans` v2.0.1） | **原生窄体**，覆盖 GB/T 2312-1980 全部 6,763 字及《通用规范汉字表》全部 8,105 字（共 8,335 汉字），提供静态 `.otf` / `.ttf`，采用 **SIL OFL 1.1**。但**字身倾斜（Oblique）且仅单一粗黑字重**，官方 README 明确推荐用于标题/游戏嵌入；需验证斜体在军事 UI 与 22 px 下的可读性。 |
| **备选 2（稳健自制窄形对照基线）** | **思源黑体 Source Han Sans SC**（`adobe-fonts/source-han-sans` v2.005） | 非原生窄体，但为高质量静态简中粗体黑体（含 `Bold` / `Heavy`），采用 **SIL OFL 1.1**。在 22/33 px 下黑体横竖笔划比宋体更耐横向压缩，适合作为“普通中文字体制作窄字形 / 启用 `calt`”方案的首选源字体。 |
| **基线对照（原探针同源）** | **思源宋体 Source Han Serif SC / Noto Serif CJK SC**（v2.003） | 题目给定离线探针 `NotoSerifCJKsc-Bold.otf` 的官方上游来源，采用 **SIL OFL 1.1**。**不推荐直接作为窄化目标**（宋体横细竖粗，横向压缩易导致横画过细断裂或糊笔），仅作宽幅与风格对照基线。 |
| **暂不推荐（授权或技术受限）** | **HarmonyOS Sans SC / Alibaba PuHuiTi 3.0** | 虽可免费商用，但采用**厂商自定义字体许可协议**，并非 SIL OFL 1.1，**对修改轮廓、注入 `GSUB/calt`、子集化后随公开 Mod 再分发存在明确授权风险或条款待核**。不建议作为开源/社区 Mod 衍生字体源。 |

> **关于“具备汉字宽度轴（`wdth`）的可变字体”的结论**：在本次检索到的开源简中字体中，**未查证到官方发布且稳定支持汉字 `wdth`（宽度轴）的可变字体**。`Source Han Serif` v2.003 与 `Source Han Sans` v2.005 虽提供 Variable OTF/TTF，但已知公开轴为字重轴（`wght`），不包含面向汉字的 `wdth` 轴；且即使存在可变字体，项目离线实验环境（SDL_ttf 2.24.0 / HarfBuzz 8.1.1）与游戏实际调用链是否支持运行时设置 `wdth` 轴亦属**待验证项**。因此现阶段不应押注可变宽度轴。

---

## 2. 候选字体对比表

| 候选字体 | 最新查证版本 / 状态 | 上游作者与官方发布页 | 简中覆盖与字形来源 | 字宽 / 字重 / 倾斜 | 静态单字体 TTF/OTF | 额外步骤与不确定性 |
|---|---|---|---|---|---|---|
| **未来荧黑 Glow Sans SC (`Condensed` / `Compressed`)** | **v0.93**（2021-09-09 发布；仓库于 2023-08-27 归档只读） | Project Wêlai / Celestial Phineas；[welai/glow-sans Releases](https://github.com/welai/glow-sans/releases) | 基于 **Source Han Sans** 衍生（同源），配 Fira Sans / Raleway 拉丁字符。**注意**：官方 FAQ 承认部分复杂汉字因难以压缩被暂时移除。 | **原生 5 种字宽**（Compressed / Condensed / Normal / Extended / Wide），9 种字重（共 44 款/语系），正体。 | **是**（提供静态 **OTF**；官方 FAQ 明确说明暂无 TTF）。 | 1. 需从 `GlowSansSC-Condensed-v0.93.zip` 等解压提取单个 `Bold`/`Heavy` OTF；<br>2. **证据缺口**：未读取 `.otf` 的 `cmap` 表，无法 100% 保证固定样本中每个汉字、全角括号 `（）` 与弯引号 `“”` 均未缺失；<br>3. 算法压缩轮廓在 **22 px** 下可能出现笔画粗细不均或粘连。 |
| **得意黑 Smiley Sans** | **v2.0.1**（2024 年更新） | atelierAnchor（oooooohmygosh、曾祥东等）；[atelier-anchor/smiley-sans](https://github.com/atelier-anchor/smiley-sans) | 独立设计。官方 README 宣称覆盖 **GB/T 2312-1980（6,763 字）** 与 **《通用规范汉字表》（8,105 字）**，总计 **8,335 汉字**，含拉丁/西里尔/希腊/数字及 200+ 标点。 | **原生窄体**，单一偏粗黑体字重，**带倾斜（Oblique）**。 | **是**（Release 含 `.otf`、`.ttf`、`.woff2` 共 4 文件）。 | 1. 无需转换或拆包 TTC，可直接用于 SDL_ttf；<br>2. **证据缺口**：未实际读取 `cmap`，样本逐字覆盖待本地脚本校验；<br>3. 部分笔画采用美术字风格，在 **22 px** 下的规范性与倾斜排版观感需实机验证。 |
| **思源黑体 Source Han Sans SC** | **v2.005**（待从 GitHub Release 页面二次核对精确日期） | Adobe / Google；[adobe-fonts/source-han-sans](https://github.com/adobe-fonts/source-han-sans) | 完整泛 CJK 字符集（含完整简体中文、`（）`、`“”`、数字）。 | 常规字宽（非原生窄体），7 种字重（含 `Bold` / `Heavy`），正体。 | **是**（官方提供 Subset OTF 静态单文件，如 `SourceHanSansSC-Bold.otf`）。 | 1. 若用于制作窄字形，需使用构建工具（如 `fontTools`）对轮廓执行横向缩放/调宽并添加 `GSUB/calt`；<br>2. 仅作为开源高质量黑体加工母版，**不会自动变窄**。 |
| **思源宋体 / Noto Serif CJK SC（基线对照）** | **v2.003** | Adobe / Google；[adobe-fonts/source-han-serif](https://github.com/adobe-fonts/source-han-serif) · [notofonts/noto-cjk](https://github.com/notofonts/noto-cjk) | 完整泛 CJK 字符集，单字重 65,535 字形。与题目探针 `NotoSerifCJKsc-Bold.otf` 同源。 | 常规字宽，7 种字重（含 `Bold`），正体。 | **是**（官方提供 OTF、OTC、Super OTC、Subset OTF、Variable OTF/TTF）。 | 1. 若下载为 `.ttc` / Super OTC 需先解包提取 SC 子集，推荐直接取官方 `Subset OTF`；<br>2. **宋体横向压缩风险高**，仅作宽度基线对照。 |
| **HarmonyOS Sans SC / Alibaba PuHuiTi 3.0** | 厂商持续/阶段性发布 | 华为 / 阿里巴巴 | 完整简体中文常用字覆盖，常规字宽黑体。 | 常规字宽（非原生窄体），多字重。 | 视官方分发包而定（常见为静态 TTF/OTF）。 | **授权风险**：非 OFL 1.1，**不推荐用于修改并公开再分发的社区 Mod**。 |

---

## 3. 逐项授权证据表（字体与构建工具分开评估）

### 3.1 字体授权证据（仅整理条款事实与证据缺口，不作法律保证）

| 评估维度 | **Glow Sans SC v0.93** | **Smiley Sans v2.0.1** | **Source Han Sans / Serif & Noto CJK** | **HarmonyOS Sans / Alibaba PuHuiTi** |
|---|---|---|---|---|
| **许可证名称与官方来源** | **SIL Open Font License 1.1**（[README-en.md](https://github.com/welai/glow-sans/blob/master/docs/README-en.md)：“Glow Sans fonts are released under SIL Open Font License 1.1.”；源码采用 **MIT License**）。 | **SIL Open Font License 1.1**（[README.md](https://github.com/atelier-anchor/smiley-sans)：“本字体的发布遵守 SIL Open Font License v1.1. Copyright © 2022–2024 atelierAnchor.”）。 | **SIL Open Font License 1.1**（[source-han-serif/LICENSE.txt](https://github.com/adobe-fonts/source-han-serif/blob/master/LICENSE.txt)）。 | 厂商自定义许可（如 *HarmonyOS Sans Fonts License Agreement*，[参考第三方声明存档](https://github.com/xiaohuohumax/subset-font/blob/main/licenses/HarmonyOS_Sans.txt)）。 |
| **本地制作小样** | 允许（OFL 1.1 免费使用与研究）。 | 允许（OFL 1.1 免费使用与研究）。 | 允许（OFL 1.1 免费使用与研究）。 | **待核**（通常允许本地使用，但需逐字核对官方原协议对“修改/测试”的限制）。 |
| **修改轮廓或字宽** | **允许**（OFL 1.1 允许制作 Modified Version）。 | **允许**（OFL 1.1 允许制作 Modified Version）。 | **允许**（OFL 1.1 允许制作 Modified Version）。 | **待核 / 高风险**（多数厂商免费商用字体禁止未经书面许可修改字库文件）。 |
| **加入 `GSUB/calt` / 子集化** | **允许**（属于 OFL 1.1 允许的修改行为）。 | **允许**。 | **允许**。 | **待核 / 高风险**（同上，尤其禁止衍生再分发）。 |
| **改名后随免费 Mod 在公开 GitHub 发布 / 独立发布补丁** | **允许（需履行附带义务）**。必须保留版权声明、附带完整 OFL 1.1 文本，且衍生版**不得使用任何被声明为 Reserved Font Name（RFN）的名称**，必须改名。 | **允许（需履行附带义务）**。同左，且若 `LICENSE` 中声明了 RFN，衍生版必须改名。 | **允许（需履行附带义务）**。同左；**证据缺口**：本次未直接抓取 `LICENSE.txt` 原文（GitHub 单文件页未在搜索索引中），需在本地下载确认具体 RFN 字符串（例如 `Source` / `Noto` 等）。 | **不推荐 / 待核**（存在禁止独立再分发或禁止修改后分发的风险，缺乏明确授权证据）。 |
| **授权延续与禁止单独售卖** | 衍生字体**必须继续以 SIL OFL 1.1 发布**，不得单独售卖字体文件本身（OFL 1.1 核心条款）。 | 同左。 | 同左。 | 不适用。 |
| **保留字体名（RFN）检查说明** | 官方 FAQ ([openfontlicense.org/ofl-faq/](https://openfontlicense.org/ofl-faq/) §5.7) 明确指出：**默认没有任何名称被保留为 RFN，只有版权声明中显式列出的名称才是 RFN**。 | 同左，需以发行包内 `LICENSE` 文件全文为准。 | 同左，需以发行包内 `LICENSE.txt` 全文为准。 | 不适用。 |

### 3.2 构建与检测工具授权区分

| 工具 | 官方仓库 / 许可证 | 与字体授权的区分 |
|---|---|---|
| **fontTools** | [fonttools/fonttools](https://github.com/fonttools/fonttools/blob/main/LICENSE) — **MIT License** | 工具仅用于本地读取 `cmap`、修改 `glyf`/`CFF` 轮廓与注入 `GSUB/calt`。MIT 协议不具有传染性，**不会改变产出字体的 SIL OFL 1.1 授权属性**。 |
| **Glow Sans 构建脚本** | [welai/glow-sans](https://github.com/welai/glow-sans/blob/master/docs/README-en.md) — **MIT License** | 仓库明确区分：“Glow Sans fonts are released under SIL Open Font License 1.1. Source codes are under MIT License.” |

---

## 4. 如何确认汉字“实际变窄”而非仅改 advance 导致重叠

当通过修改字体度量（`hmtx` / `advanceWidth`）或启用 `calt` 进行窄化时，**严禁仅凭字符串总像素宽度变小来判定成功**。必须在测试脚本中同时核查以下两项指标：

1. **轮廓包围盒宽度（Glyph Bounding Box Width）验证**：
   - 使用 `fontTools` 或 FreeType 分别导出原字形与窄字形的轮廓边界（`xMin`, `xMax`），确认 `bbox_width = xMax - xMin` **同步按比例缩小**，而非仅缩小 `advanceWidth`。
   - 检查左右字怀留白（Sidebearings）：`LSB = xMin`、`RSB = advanceWidth - xMax` 应保持合理非负值（或与目标字距一致），避免相邻汉字笔画物理交叠。
2. **渲染像素级重叠检测（HarfBuzz + SDL_ttf 离屏渲染）**：
   - 在固定样本上，分别在 **22 px（逻辑）** 与 **33 px（150% 物理）** 下输出单字与整串渲染位图。
   - 若逐字渲染并叠加时发现红色/高亮重叠像素区，或视觉上出现“第3”“（缺编）”括号贴字、引号粘连，即判定为**伪变窄（重叠）**。

---

## 5. 最小样本检查方法与淘汰理由（90% / 85% / 80% / 75% 梯度）

固定使用任务给出的 **7 条部队详情标题样本**（特别关注最宽的 `n=10379` 原宽 519 px、`n=10798` 原宽 486 px，以及含 `（）`、`“”` 的组合）。

> **说明**：以下数值比例为**检查梯度设计**，不是实机测量结果。模拟安全宽度 `349 px` 下，`519 px` 样本若要单行完全容纳，需压缩至约 **67.2%**（已低于 75% 梯度），这意味着在保留原字号与不省略文字的前提下，**单靠轻度窄体可能仍无法让最极端样本落入 349 px**，必须结合真实游戏窗口宽度再作最终判断。

| 宽度梯度 | 检查方法（22 px 与 33 px 双字号） | 建议淘汰理由（满足任一即淘汰该梯度/字体） |
|---|---|---|
| **原宽 90%** | 渲染 7 条样本，检查 `n=14796`（321 px → 约 289 px）与普通标题清晰度；核对数字与弯引号对齐。 | 出现个别汉字缺字（豆腐块）、`（）` 或 `“”` 异常偏移。 |
| **原宽 85%** | 重点检查“摩托化”“缺编”“装甲师”等高密度笔画汉字在 **22 px** 下是否糊笔。 | 任意高笔画字（如“编”“装”“雅”“斯”）内部留白完全闭合或不可辨认。 |
| **原宽 80%** | 对比 `Glow Sans SC Condensed`、`Smiley Sans` 与自制窄体 `Source Han Sans` 在 **33 px** 下的轮廓锐利度与横竖比例。 | 出现明显横画断裂、笔画粗细剧烈失衡、斜体导致中文与阿拉伯数字视觉错位。 |
| **原宽 75%** | 极限可读性压测：在无放大辅助下快速扫读 7 条样本，确认能否准确识别番号（如 `101`、`131`、`136`、`999`）与“（缺编）”后缀。 | 需停顿辨认番号或专名、字符发生物理重叠、或可读性明显低于基础字号缩小方案。 |

---

## 6. 仍需本地核验清单（证据缺口汇总）

1. **逐字 `cmap` 覆盖实测**：本次未下载任何字体文件，无法直接读取 `.otf`/`.ttf` 的 `cmap` 表。本地拿到官方 Release 后，须用 `fontTools` 校验 7 条样本中**全部汉字、数字 `0–9`、全角括号 `（）` 与中文弯引号 `“”`** 100% 存在（尤其是 `Glow Sans SC Condensed`）。
2. **许可证原文 RFN 字段核对**：因部分 GitHub 单文件页未在搜索索引中，本地拉取各上游发行包时，必须人工核对包内 `LICENSE` / `LICENSE.txt` 全文中的 **Reserved Font Name** 列表，确保衍生包命名不冲突。
3. **游戏真实控件宽度与加载链**：离线模拟安全宽度 `349 px` 尚未经实机验证。须确认游戏是否支持独立指定部队详情标题字体、以及 SDL_ttf 2.24.0 / HarfBuzz 8.1.1 在实机渲染路径下对目标 `.otf`/`.ttf` 及 `calt` 的实际生效情况。
4. **22 px / 33 px 渲染观感与轮廓质量**：重点核查 `Glow Sans SC Condensed` 在 22 px 下是否存在算法压缩带来的局部毛刺或笔画粘连，以及 `Smiley Sans` 的倾斜字形在游戏面板中是否协调。