# D1 · 研究依据与复现

[正式版验收](enhanced-v1.0.0.md) · [来源候选](enhanced-v1.0.0-rc.1.md) · [Alpha 7 候选词典适配](d1-a7-report.md) · [Alpha 6 统一单行高度](d1-a6-report.md) · [Alpha 5 配旧复核稿 `888df9d`](d1-a5-report.md) · [Alpha 4 逐名定位](d1-a4-report.md) · [Alpha 3 全称版](d1-a3-report.md) · [Alpha 2 单行版](d1-serif-alpha-report.md) · [五例保真实验](d1-serif-report.md) · [实测与复测](TESTS.md) · [Alpha 1 验收](d1-alpha-report.md)

现行组合为精校 v1.5.3 与增强 v1.0.0。常规实机按[统一排版基准](../../../../ROADMAP.md#界面适配与实测)及 [150% 清单](TESTS.md#增强正式版实机验收)执行。以下历史报告保留各阶段的脚本、输入和判据。

增强正式版沿用候选 ZIP，保留 Alpha 7 字体与排版。按[现行复现命令](enhanced-v1.0.0.md#复现)核验两个 ZIP 的实际词典、标题与兵种和隔离撤回。Alpha 7 的[试装包、原尺寸图与离线复现](d1-a7-report.md)及 Alpha 6 的[联装初验记录](TESTS.md#alpha-6-离线验收与复测)留作归档。跨控件调用链见主线[本地化追踪资料](https://github.com/Ned1uM/uoc2-zh/tree/main/UoC2-ZH/reports/localization-trace)。

## 按问题查证

| 问题 | 结论与依据 |
|---|---|
| 字体如何加载 | [查找顺序和缓存](d1-isolation-report.md) · [OTF 与 TTF 对照](d1-candidates-report.md) · [独立包绘制](d1-paint-report.md)。文件名须匹配查找规则，改扩展名不会转换轮廓。 |
| 哪些改动会影响别处 | [同名资源与补丁竞争](d1-conflict-report.md) · [语言范围](d1-language-scope-report.md) · [启动前选择](d1-langguard-report.md)。常驻补丁会影响其他语言。 |
| 为什么不直接加宽 | [面板尺寸](d1-layout-report.md) · [共用窗口影响](d1-shared-report.md)。共用窗口加宽曾导致战斗栏数字重叠。 |
| 为什么单独检查增援窗 | [增援画布与标题位置](d1-a3-report.md)记录 44 px 内部绘字。最终缩放、边缘裁切和点击范围看[实机画面](TESTS.md#实机复测清单)。 |
| 怎样保留字形比例 | [Alpha 6 的整名配对与规则](d1-a6-report.md#成品回读与限制) · [早期整串选档原型](d1-exact-report.md) · [等比轮廓实验](d1-optical-report.md) · [标题位置](d1-position-report.md)。早期窄体的字号下限不可直接套用到宋体。 |
| 怎么检查可读性 | [图层相交](d1-clearance-report.md) · [标点间距](d1-spacing-report.md) · [首字边距](d1-bearing-report.md) · [自动补空格](d1-prefix-report.md) · [相邻字距](d1-refine-report.md)。相交像素与文字裁切分开判定。 |
| 哪些标题被覆盖 | [真实样本](d1-real-report.md) · [全量宽度](d1-population-report.md) · [兵种名册](d1-roster-report.md) · [同名跨兵种](d1-profiles-report.md) · [排除字段](d1-fallback-report.md) |
| Alpha 1 如何收尾 | [D1-E 联合复测](d1-acceptance-report.md)留下 [54 条](d1-remaining.csv)。[Alpha 1 处理表](d1-alpha-names.csv)区分 39 条显示简称与 15 条字距调整。 |

## 复现

当前配套按[验收复现](enhanced-v1.0.0.md#复现)运行。历史试验可从本目录运行标准库检查，校验早期实验记录、离线字号算法及归档证据。全部操作可离线完成。

```powershell
python -B -X utf8 verify_evidence.py
python -B -X utf8 g2_fit.py --test-only
python -B -X utf8 -m unittest discover -p "test*.py"
```

[Alpha 1 完整重建](d1-alpha-report.md#复现)另需匹配的本机资源、Python 3.14、FontTools 4.69.1 和指定上游文件。[早期探针](../probe.py)会覆盖[原始记录](../probe-evidence.json)，仅在独立副本重跑。[样式补丁](../resource-probe/UoC2_DynamicFont_StyleProbe/config/ui/sheets/unit.patch.yml)是测试输入，不能安装。

常规检查默认跳过需要本机依赖的原生用例。宋体用例见 [A/B 复现](d1-serif-report.md#复现)、[Alpha 2 复现](d1-serif-alpha-report.md#复现)、[Alpha 3 复现](d1-a3-report.md#复现)、[Alpha 4 复现](d1-a4-report.md#复现)、[Alpha 5 复现](d1-a5-report.md#复现)和[Alpha 6 复现](d1-a6-report.md#复现)。下列 Alpha 1 历史用例需本机 FontTools 轮包及含得意黑、未来荧黑 Condensed 和 Compressed 的归档目录。包的原生检查从探针读取基础词典路径，只接受 v1.5.1 指纹且没有 `--baseline` 选项。令 `$base` 指向已核验的 v1.5.1 备份。下例只在脚本进程中指定基线。

```powershell
@'
import runpy
import sys
from pathlib import Path

import d1_candidates as native

script = "test_d1_alpha_package.py"
baseline, wheel = sys.argv[1:]
native.p.INSTALLED = Path(baseline).resolve(strict=True)
sys.argv = [script, "--native", "--wheel", wheel]
runpy.run_path(script, run_name="__main__")
'@ | python -B -X utf8 - $base $wheel
python -B -X utf8 test_d1_alpha_font.py --archives $archives --wheel $wheel
```

## 历史实验

- **G1／G2。** [矩形字形实验](d1_calt.py)与[结果](d1-result.txt)验证了 SDL_ttf 2.24.0、HarfBuzz 8.1.1 的 `calt`。在本目录运行 `python -I -B -X utf8 d1_calt.py "<游戏目录>" --wheel "<本地 FontTools wheel>"`。[离线选档](g2_fit.py)核对 80 个测量元组，缺少更大档证据时返回 `unknown`。
- **G3／G4。** 目标名称与时限分开绘制，司令部还须扣除指挥点空间。原生插件等路线在找到受支持的绘制回调后再评估。[早期调用链](https://github.com/Ned1uM/uoc2-zh/blob/e0eb5f78662cb08dfadc061258fada0c2b363394/UoC2-ZH/reports/dynamic-font-feasibility/README.md) · [路线比较](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md)
- **G5／G7。** 当前保留[字体来源与指纹](G5-review.md)和[隔离复测矩阵](G7-review.md)。任务原文和回稿按 `d1-alpha1` 标签查阅。
- **早期排版对照。** 旧版[静态窄体](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-compressed-report.md)、[中文上下文](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-context-report.md)、[长度阈值](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-holdout-report.md)与[直立原型](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-upright-report.md)反映早期样本。脚本、输入、数值和复跑所需原图保留在本目录。
