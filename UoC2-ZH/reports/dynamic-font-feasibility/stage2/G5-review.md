# G5 复核 · 部队标题字体候选

2026-12-21 · [任务](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G5.md) · [Gemini 原稿](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G5-result.md) · [D1 离线结果](d1-isolation-report.md)

本页保留 Alpha 1 选型依据和脚本读取的校验值。[得意黑试装结果](TESTS.md)与[Alpha 2 同源宋体计划](../README.md)分别记录。字体选择无法解决常驻补丁的语言限制。

## 上游查证与取舍

| 候选 | 核实结果 | 采用边界 |
|---|---|---|
| [未来荧黑 v0.93](https://github.com/welai/glow-sans/releases/tag/v0.93) | [作者说明](https://github.com/welai/glow-sans#readme)列明思源黑体衍生、算法生成、多宽度、缺少部分字符和特性。SC Condensed 发行包有 9 个 OTF。项目已归档。 | 适合比较窄体轮廓。单独使用 Condensed 会让短名也变窄。未证明自带按长度切换规则。上游示例涉及带圈字符，不能推断所有复杂汉字都缺失。 |
| [得意黑 v2.0.1](https://github.com/atelier-anchor/smiley-sans/releases/tag/v2.0.1) | [版本说明](https://github.com/atelier-anchor/smiley-sans/blob/v2.0.1/README.md)列出窄斜设计、8,335 个汉字。已核包内独立 TTF 和 OTF。 | TTF 用于 Alpha 1。长名偏瘦，后续保留为对照。 |
| [思源黑体 2.005R](https://github.com/adobe-fonts/source-han-sans/releases/tag/2.005R) | [官方目录](https://github.com/adobe-fonts/source-han-sans/blob/2.005R/README.md)区分 SC 完整版和 CN 地区子集。 | G5 所举 SC 文件不可直接当作 CN 子集。字重轴不能当作汉字宽度轴。未核具体文件字符表。 |
| [思源宋体 2.003R](https://github.com/adobe-fonts/source-han-serif/releases/tag/2.003R) 与 [Noto Serif CJK](https://github.com/notofonts/noto-cjk/tree/Serif2.003/Serif) | 保留为同源风格参考。 | 与游戏文件逐字节相同的公开版本是 [Noto Serif CJK SC Bold 1.001](../README.md#已核实的字体来源)。 |

D1 对未知粗体族查找 `-Bold.ttf`。文件名与字体格式需分别检查，见[加载试验](d1-candidates-report.md)。

## 补查字符与文件来源

从上游发行页读取以下两个 ZIP，在内存中用 FontTools 4.69.1 的 `TTFont.getBestCmap()` 查询 [7 条样本](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G5.md)文本并集与数字 0–9。以下 4 个文件均命中 **39/39**。本次选型仅在内存核对原字体。字符映射无法证明排版后的字形可辨，也不代表覆盖全部部队名或其他语言。

```text
0123456789“”人兵化半师年托摩斯步法洲特甲的第编缺装西里雅青非马（）

SHA-256
9eb59505b8b6a863f8b61b9941fd2ac4b748e501d5c272987c3408052b0765aa  GlowSansSC-Condensed-v0.93.zip
bf629288eac53fc31ff0be445e8dab7844a2a6982dcdeecd3db1cfa358b532d7  GlowSansSC-Condensed-Bold.otf
7ccb05130248e48b178500bbbc875d572f5fef862499305a70f2bfab96d65e8c  GlowSansSC-Condensed-ExtraBold.otf
299c0be6c960ae37361762eca76f7d0cd516615435bb96c0d4b98a1e70178a07  smiley-sans-v2.0.1.zip
139b5dcbe70d6d52de85a62d148784c6af4bd161e38fdb62ba0c1e7e5065fca6  SmileySans-Oblique.otf
b447d7e781f08bc95c4c9f23ba71ed2b8ebb639aa7184485c71c4ca5afcd25c4  SmileySans-Oblique.ttf
```

## 授权核查

以下为选型依据。保留字体名仅按本次查到的对应版声明记录。

- [未来荧黑 OFL.txt](https://github.com/welai/glow-sans/blob/v0.93/OFL.txt) 文件头未列保留字体名。仓库声明 2020 Celestial Phineas，实读字体 name ID 0 为 2021 Project Welai。两处均应保留并核实上游衍生声明。构建脚本的 MIT 许可不替代字体许可。
- [得意黑 LICENSE](https://github.com/atelier-anchor/smiley-sans/blob/v2.0.1/LICENSE) 明列 `Smiley` 与 `得意黑`。[思源黑体](https://github.com/adobe-fonts/source-han-sans/blob/2.005R/LICENSE.txt) 和 [思源宋体](https://github.com/adobe-fonts/source-han-serif/blob/2.003R/LICENSE.txt) 均保留 `Source`。[Noto Serif 的 LICENSE](https://github.com/notofonts/noto-cjk/blob/Serif2.003/Serif/LICENSE) 文件头没有该项声明，不能套用 Adobe 字体的名称限制，拟用文件的内部声明还要单查。
- 按 [OFL 1.1 条件 1–5](https://openfontlicense.org/open-font-license-official-text/)，可本地试样、调整轮廓和字宽、添加 GSUB 或制作子集。随 Mod 或单独免费分发字体及其修改版时保留版权与许可，字体部分继续适用 OFL，修改版面向用户的主名称避开保留名，除非另有明确书面许可。不得单独出售字体，不借作者名义为衍生版背书。两份上游 ZIP 均未另附独立许可文本，Alpha 1 已随包附上对应[许可](../../../release/d1-alpha1/OFL.txt)。独立差分补丁需按实际包含的字体数据另审。未核实的厂商字体授权及“唯一候选”结论不采纳。
