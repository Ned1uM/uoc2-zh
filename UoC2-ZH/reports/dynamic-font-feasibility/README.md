# 增强型汉化研究 · 名称显示

**[同名部队跨兵种的标题间距](stage2/d1-profiles-report.md)**　得意黑原型在 100% 和 150% 下有 5,266/5,392 个标题满足所有已知配对的间距要求。原七例中的 10798 经标点紧排达标，10379 换用另一兵种图仍未达标。离线几何检查尚不能确认实机可读性。

[标题与兵种名册](stage2/d1-roster-report.md) · [标点紧排和原尺寸图](stage2/d1-spacing-report.md) · [此前七例的位置实验](stage2/d1-position-report.md)

[人物相交数据](stage2/d1-clearance-report.md) · [等比缩小与原像素对比](stage2/d1-optical-report.md) · [补空格引起的选档变化](stage2/d1-bearing-report.md) · [窗口尺寸](stage2/d1-layout-report.md) · [共用窗口加宽的副作用](stage2/d1-shared-report.md)

**[按整串标题精确选档](stage2/d1-exact-report.md)**　已验证 5,392 个匹配的不同标题，两档字号均进入面板模拟宽度的有得意黑 5,386 个、直立原型 5,363 个。选档在制作字体时计算，无法感知实际窗口宽度。数字未扣除人物占用，不能用于判定 UI-06 已解决。

[宽度基准](stage2/d1-population-report.md) · [未匹配字段](stage2/d1-fallback-report.md) · [独立包绘制及撤回](stage2/d1-paint-report.md) · [补丁抢占与共存](stage2/d1-conflict-report.md)

**[真实部队名称](stage2/d1-real-report.md)**　从 5,392 个可匹配的不同中文标题中分层留出 73 个。按 14／17 字形切换，得意黑在 22／33 px 的模拟预算下均容纳 68 个，9 个有余量用更宽的字形，5 个仍超宽。[未来荧黑直立原型](stage2/d1-upright-report.md)在两档均容纳 45 个。样本特别多取了长标题，不能推断全体比例。

[22 px 对照](stage2/d1-upright-22.png) · [33 px 对照](stage2/d1-upright-33.png) · [最初七例](stage2/d1-context-report.md) · [阈值复核](stage2/d1-holdout-report.md) · [静态窄体](stage2/d1-compressed-report.md)

**[语言隔离](stage2/d1-language-scope-report.md)**　常驻补丁会改变六种语言的部队标题。在隔离目录中，启动前仅向已确认的简中会话提供增强包，其余语言保留原字体。游戏内自动隔离和切换仍未解决。

**[OTF 与候选字体](stage2/d1-candidates-report.md)**　匹配自定义族请求的文件名后，SDL_ttf 可打开原始 OTF 字节。两档模拟预算下原字体和未来荧黑 Condensed 各容纳 1/7，得意黑 TTF 容纳 3/7。参见 [100%](stage2/d1-candidates-100.png) 与 [150%](stage2/d1-candidates-150.png) 实际离线渲染图。

仅有离线证据。v1.5.1 基础包保持独立。尚无增强包发行或实机验证。此前的[加载与缓存实验](stage2/d1-isolation-report.md)、[G5](stage2/G5-review.md) 和 [G7](stage2/G7-review.md) 保留供复查。

[给执行端的提示词](stage2/PROMPTS.md) · [实验与验收](stage2/TESTS.md) · [G1–G4 复核和路线比较](stage2/README.md)

| 目前知道什么 | 证据及边界 |
|---|---|
| 字号可以按可用空间计算 | 离线短→长→短得到 22→16→22。游戏中还没找到让普通资源包逐实例设置字号的受支持入口。 |
| 字形可以按相邻字符变窄 | D1 在固定 30 px 下用自制矩形字形验证了 OpenType `calt`。8 个连续字符从 240 px 缩到 144 px，2 个字符仍为 60 px。字体不感知可用空间。 |
| 静态样式可以在解析层覆盖 | [颜色补丁](resource-probe/UoC2_DynamicFont_StyleProbe/config/ui/sheets/unit.patch.yml)加入再移除后配置复原，字号始终为 22。独立字体测试另见上方 D1 报告。 |

## 复现

基线为 Steam Build 25892462、简中 v1.5.1。进入本目录后运行以下命令。前两条仅用 Python 标准库读取[归档数据](probe-evidence.json)，不启动游戏。

~~~powershell
python -B -X utf8 stage2/verify_evidence.py
python -B -X utf8 stage2/g2_fit.py --test-only
~~~

[D1 实验](stage2/d1_calt.py)还需要可信的本机 Windows 游戏目录和 FontTools 4.69.1。将下方占位符换成实际路径。若隔离 Python 环境中已有 FontTools，可省去 --wheel。程序核对两个 SDL 库的指纹，在内存中生成字体，不修改安装目录。将输出与[实验记录](stage2/d1-result.txt)对照。

~~~powershell
python -I -B -X utf8 stage2/d1_calt.py "<游戏目录>" --wheel "<本地 FontTools wheel>"
~~~

[早期 probe.py](probe.py)使用固定路径、Python 3.14 和特定 Build 的本机代码，重跑会覆盖同名 JSON。需要重测时使用独立副本，保留原始记录。[第一阶段详细调用链与指纹](https://github.com/Ned1uM/uoc2-zh/blob/e0eb5f78662cb08dfadc061258fada0c2b363394/UoC2-ZH/reports/dynamic-font-feasibility/README.md)可从历史版本回查。
