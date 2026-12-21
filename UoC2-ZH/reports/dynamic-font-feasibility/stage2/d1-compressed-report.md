# 未来荧黑 SC Compressed Bold · 部队标题离线对照

**Compressed Bold 在 22 和 33 px 下均容纳 2/7 条标题。** 相比游戏原字体与 Condensed Bold，各新增一条 10848。10379、12409、14018 和 10798 仍超出模拟左界，最短的 14796 原来已能完整显示。保留 Compressed 作直立窄体对照，暂不建议把它用于所有部队标题。 [逐项数据](d1-compressed.json) · [复现脚本](d1_compressed.py)

## 字体身份与加载

官方 v0.93 发布包 `GlowSansSC-Compressed-v0.93.zip` 的 MD5 与上游校验表相符。ZIP 的 SHA-256 为 `fe0fa382c8f5be8c1632cbc5837f7da3730b18b4dba12d351812d07d6d6bb56f`。包内 `GlowSansSC-Compressed-Bold.otf` 的 SHA-256 为 `8e9c8145a17723954741e4b6a3b4c5a1d70a1c66ac4169719c723d5bb20ad2a0`。字体内部为 `Glow Sans SC Compressed Bold`、`Version 0.93`，签名 `OTTO`，包含 `CFF ` 轮廓表。七例及 0–9 数字涉及的 **39/39** 个码位均有映射。 [官方 v0.93 资产清单](https://github.com/welai/glow-sans/releases/expanded_assets/v0.93) · [上游校验表](https://github.com/welai/glow-sans/releases/download/v0.93/md5-v0.93.txt)

Windows Build 25892462 的原生粗体解析请求 `D1GlowSCCompressed-Bold.ttf`。隔离包只放同名字体的 `.otf` 时查找失败。将原 OTF 字节按所需 `.ttf` 文件名放入隔离包后，原生路径指向该文件，游戏随附 SDL_ttf 实际打开成功。文件指纹不变，两档各七条的灰度光栅与直接打开原 OTF 逐像素一致。相同流程也复核了 Condensed，原字体和 Condensed 的预期矩形及光栅指纹与[上一轮](d1-candidates-report.md)一致。临时探针仅设置简中测试环境，自动语言隔离仍未通过。 [语言隔离结果](d1-language-scope-report.md)

## 七例尺寸与可读性

22 px 和 33 px 的表面高分别为 32 px 和 48 px。三套字体的表面纵向均落入相应模拟区间 `[10,42)` 和 `[16,64)`。余量以完整文字表面判定，负数表示超出模拟的 232／349 px 宽度；PNG 展示完整原像素，未真的裁剪左侧文字。

| n | 22 px 宽度 · Noto／Condensed／Compressed | 22 px 余量 | 33 px 宽度 · Noto／Condensed／Compressed | 33 px 余量 |
|---|---:|---:|---:|---:|
| 13211 | 298／268／238 | −6 | 448／402／358 | −9 |
| 12409 | 311／280／249 | −17 | 467／420／374 | −25 |
| 14018 | 311／282／252 | −20 | 467／423／378 | −29 |
| 10798 | 324／287／256 | −24 | 486／431／384 | −35 |
| 10379 | 346／309／275 | −43 | 519／463／413 | −64 |
| 10848 | 280／250／223 | +9 | 420／375／335 | +14 |
| 14796 | 214／194／174 | +58 | 321／291／261 | +88 |

1:1 对照中，完整光栅里的番号、引号、括号和缺编标记在两档均可辨。22 px 下，Compressed 的数字与邻近汉字更紧，10379 的「雅」「斯」等密笔画字也比 Condensed 更紧凑。33 px 的细节更清楚。按模拟左界裁剪时，五条超宽样本在两档均有非零像素落在左界之外，不能保证番号完整。10798 的 1／2 px 正余量属于上一轮得意黑 TTF，Compressed 仍缺 24／35 px。14796 已经容纳，改用 Compressed 仍会缩窄约 19%。这些观察来自静态离线图，实机可用宽度、混合背景下的扫读和动态字号均未验证。

[22 px 对照原图](d1-compressed-100.png) · [33 px 对照原图](d1-compressed-150.png)

![33 px 原字体、Condensed 与 Compressed 对照](d1-compressed-150.png)

## 复现

在 `reports/dynamic-font-feasibility` 运行。沿用 [D1 基线](d1-isolation-report.md)的游戏路径、Windows Python 3.14 和 FontTools 4.69.1。`--fetch` 在内存读取上游两份 ZIP，也可用 `--archives "<已有两份 ZIP 的目录>"`。默认逐字节核对 JSON 和 PNG，追加 `--record` 可重新记录。临时包随运行清理，不留字体文件。

```powershell
python -I -B -X utf8 stage2/d1_compressed.py --fetch --wheel "<本地 FontTools wheel>"
```
