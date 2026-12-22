# G7 · 隔离与回退复测矩阵

[原任务](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G7.md) · [回稿](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G7-result.md) · [原始 11 项设计](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha1/UoC2-ZH/reports/dynamic-font-feasibility/stage2/G7-review.md) · [实测记录](TESTS.md)

同 Build、简中和场景下依次检查基础包、加装单个增强包、退出并撤回增强包后重启。逐层记录配置和顺序、实际字体路径与指纹、离线绘制、实机观察。缺少的证据标未测。

| 用例 | 优先级 | 判据与复用证据 |
|---|---|---|
| T01 | P0 离线 | [独立包](d1-isolation-report.md)只影响部队标题，撤回后配置、路径、基础词典指纹和绘制恢复。 |
| T02 | P0 离线 | [缺字体、同路径、同字段竞争](d1-conflict-report.md)分别记录首次分歧，恢复干净环境后再测。 |
| T03 | P0 离线 | [矩形字体对照](d1-result.txt)的短串、长串、空格及回切结果可复现，测量与渲染宽度一致。 |
| T04 | P0 离线 | [模拟字号边界](g2_fit.py)测等宽及上下 1 px。[整串命中](d1-exact-report.md)另测分段、重复、前后缀和混排误触发。 |
| T05 | P0 实机 | 《卡塞林》已观察增强包五例。仍须同场景冷启动对照基础包和撤回状态，核查副标题、数值、HQ、目标栏。 |
| T06 | P0 实机 | 《卡塞林》长短切换已观察。瓦迪阿卡利特待核实 14796 与 10379 可否同时选择，检查回切、点击区及残影。 |
| T07 | P1 实机 | 按[环境清单](TESTS.md)复测 10379、10798、13211。标题完整、清楚且不超框。轻微覆盖模型不单独判失败。 |
| T08 | P0 离线、P1 实机 | [常驻补丁不识别语言](d1-langguard-report.md)。[启动前选包](d1-language-scope-report.md)仅离线模拟通过。切换语言前退出并撤回。 |
| R01 | P1 离线 | [缺字负对照](d1-paint-report.md)会中断替换。记录缺字符和实际字形，不能假定引擎自动补字。 |
| R02 | P1 实机 | 仅在有受支持的热切换入口并获授权后比较冷热启动。清表面缓存不能证明字体缓存已刷新。 |
| R03 | P2 离线 | 固定同一物理字号，分别改变字体和样式，比较宽高、基线与阴影，区分字形变化和游戏请求字号变化。 |

正常安装路径的加载错误、缺字、文字不完整、非目标控件变化或撤回失败均须停测并定位。实机操作另需授权。
