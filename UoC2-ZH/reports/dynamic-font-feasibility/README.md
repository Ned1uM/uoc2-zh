# 增强型汉化研究 · 名称显示

**[D1-A 至 D1-C 离线结果](stage2/d1-isolation-report.md)**　独立包中的测试字体可由原生解析函数选中，并由 SDL_ttf 打开。每种语言对照 31 个样式，仅部队标题改变，但英、日、韩、俄文标题也被替换。撤回须恢复配置，单清表面缓存不足。游戏内加载、卸载与可读性未测。v1.5.1 基础包保持独立。

下一步优先研究如何避免影响其他语言。[G5 字体筛选](stage2/G5-review.md)和 [G7 测试矩阵](stage2/G7-review.md)已复核。暂不制作完整字库。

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
