# 研究分支基础词典基线 v1.5.1

当前基础精校正式版见 [v1.5.3](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/VERSION.md)。本分支保留原始复现实验所需的 v1.5.1 快照。

| 项目 | 记录 |
|---|---|
| 分发 | 指定 GitHub 仓库，Git 标签 `v1.5.1` |
| 适配 | Windows 本机 Steam Build 25892462，语言 chi |
| 制品 | [安装包](UoC2-ZH/release/v1.5.1/UoC2_ZH_Proofread-v1.5.1.zip) · [清单](UoC2-ZH/release/v1.5.1/manifest.json) |
| ZIP SHA-256 | `6c43c358ae52573bd2002ac7cf1bb03489ac33c60726bd2953a8ba8c6c892a43` |
| strings.yml SHA-256 | `9173ed7716e7509e8e4bc8ba2b8d0e208f0b406f4f79e2c8651c2aa2704b5883` |
| 来源 | [v1.5.1-rc.2](UoC2-ZH/release/v1.5.1-rc.2/manifest.json)，ZIP 及随包 CSV 逐字节沿用，仅 ZIP 外部文件名变化 |

相比上一稳定版 v1.5.0 累计修订81条，覆盖16,805条英文对应译文和36条中文独有形式。全部16,805条英文分支均有复核或确认记录（100%），7,023条与官方译文不同，[22条暂译](UoC2-ZH/release/v1.5.1/后续版本待校对.csv)继续随包保存。[正式版验收](UoC2-ZH/reports/v1.5.1-stable-acceptance.md)记录安装、加载日志、用户实机测试范围及未测项目。已安装同一候选的用户无需重装。后续排版计划见[反馈台账](FEEDBACK.md)和[发展路线图](ROADMAP.md)。

## 当前配套

精校 v1.5.3 与增强 v1.1.0 已正式配套，含 D1 和 D2。D3 的小范围试装与正式版分开验收。[增强 v1.2.0](ROADMAP.md#阶段与交付条件)仍为规划，未制作候选版。

**增强 v1.1.0 正式版**　2026-12-27，沿用 D1 正式资源，加入 D2 Alpha 4 目标与计分排版。通过[六关实测、撤回对照和塔林完成态复核](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)。[下载 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.1.0/UoC2-ZH/release/enhanced-v1.1.0/UoC2-ZH-Enhanced-v1.1.0.zip) · [正式清单](UoC2-ZH/release/enhanced-v1.1.0/manifest.json) · [附注标签](https://github.com/Ned1uM/uoc2-zh/tree/enhanced-v1.1.0)

2026-12-26 制作的[来源候选 v1.1.0-rc.1](UoC2-ZH/release/enhanced-v1.1.0-rc.1/manifest.json)及其[离线验收](UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md)按原样保留。正式版只改 ZIP 外部文件名，包内说明保留候选标识。已装该候选版无需重装。

### 正式组合

Windows Steam Build 25892462，简体中文。基础包和增强包分别编号、安装和撤回。精校 [v1.5.3](https://github.com/Ned1uM/uoc2-zh/tree/v1.5.3) 也可配套[仅含 D1 的旧版 v1.0.0](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)。同一时间只启用一份增强包。

| 项目 | SHA-256 |
|---|---|
| 增强 v1.1.0 ZIP | `96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90` |
| 旧版增强 v1.0.0 ZIP | `7504ab7c696c3785bd21696c77ca5804c1f34fd2c0f0b501df37a5074c0a4f19` |
| 精校 ZIP | `11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217` |
| 精校词典 | `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e` |

[界面增强主页与下载](README.md) · [精校主页与兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表) · [增强清单](UoC2-ZH/release/enhanced-v1.1.0/manifest.json) · [离线与实机验收](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)

## 未编号的离线研究

[固定英文原型](UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)派生自精校 v1.5.3 与增强 v1.1.0 的配套资源。未打包、未实机，不进入兼容表。D3 Alpha 3 只作独立兼容性对照。两项若合用，须从同一基线重新生成共享字体并复验，不能相互覆盖。

## D3 Alpha 3 小范围试装

2026-12-27 · 配套精校 v1.5.3。附注标签 `enhanced-d3-alpha3`。从增强 v1.1.0 和 [Alpha 2 离线原型](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md)派生，包含 D1、D2、D3，与正式增强版本互斥。已完成三档离线验收，待确认后安装。尚无实机结果。

[试装 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-d3-alpha3/UoC2-ZH/release/d3-alpha3/UoC2-ZH-Enhanced-D3-Alpha3.zip) · [清单](UoC2-ZH/release/d3-alpha3/manifest.json) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md) · [实机清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md)

ZIP 为 97,607,082 字节，SHA-256 为 `eadb969eec15dbc59365dc36dcaa8a3d5948856c0db3a03c26d3da24639b829e`。

## 界面增强 D1 Alpha 7 归档

2026-12-25 · Windows Steam Build 25892462 · 简体中文。试装标签 `enhanced-d1-alpha7`，配套 [v1.5.3-rc.1](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3-rc.1/VERSION.md)，对应词典 SHA-256 为 `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e`。

[试装 ZIP](UoC2-ZH/release/d1-alpha7/UoC2-ZH-D1-Alpha7.zip) 的 SHA-256 为 `78a3d8855b3e68592f476bd6f967325bf163f3dc4d44d6092f90ac0684ace29b`。候选语料共 5,412 个不同标题和 10,631 个配对，5,284 个单行和 128 个双行。辅助回归另含历史译文，数字不叠加。[制品清单](UoC2-ZH/release/d1-alpha7/manifest.json) · [离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md) · [原组合实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)

## 来源候选 v1.5.1-rc.2

- [安装包](UoC2-ZH/release/v1.5.1-rc.2/UoC2_ZH_Proofread-v1.5.1-rc.2.zip) · [清单](UoC2-ZH/release/v1.5.1-rc.2/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.1-rc.2-acceptance.md) · [累计改动表](UoC2-ZH/release/v1.5.1-rc.2/相比稳定版的改动.csv)。
- 第二轮复核60条历史专名，较 rc.1 新增48条实际改译，相对 v1.5.0 累计81条，已通过用户实机及日志验收并原样晋升 v1.5.1。候选清单保留构建时状态。

## 上一候选 v1.5.1-rc.1

- [安装包](UoC2-ZH/release/v1.5.1-rc.1/UoC2_ZH_Proofread-v1.5.1-rc.1.zip) · [清单](UoC2-ZH/release/v1.5.1-rc.1/manifest.json) · [验收与核查](UoC2-ZH/reports/v1.5.1-acceptance.md) · [改动表](UoC2-ZH/release/v1.5.1-rc.1/相比稳定版的改动.csv)。
- 相对 v1.5.0 修订33条，包括32个缺编名称与朱可夫全名。[实机记录](UoC2-ZH/reports/v1.5.1-game-test.md)确认代表缺编名称与朱可夫全名正常显示；UI-01 原版遮挡且 Mod 加重，历史短名待确认。其他长名称未逐项实测。

## 来源候选 v1.5.0-rc.2

- [安装包](UoC2-ZH/release/v1.5.0-rc.2/UoC2_ZH_Proofread-v1.5.0-rc.2.zip) · [清单](UoC2-ZH/release/v1.5.0-rc.2/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.0-acceptance.md)。已通过用户实测并以原始字节晋升正式版，源候选清单保留构建时状态。

## 历史版本

- [v1.5.0](UoC2-ZH/release/v1.5.0/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.0-stable-acceptance.md)
- [v1.1.0](UoC2-ZH/release/v1.1.0/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.1.0-acceptance.md)
- [v1.4.0-rc.1](UoC2-ZH/release/v1.4.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.4.0-acceptance.md)
- [v1.3.0-rc.1](UoC2-ZH/release/v1.3.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.3.0-acceptance.md)
- [v1.2.0-rc.1](UoC2-ZH/release/v1.2.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.2.0-acceptance.md)
- [v1.1.0-rc.1](UoC2-ZH/release/v1.1.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.1.0-rc.1-acceptance.md)
- [v1.0.0](UoC2-ZH/release/v1.0.0/manifest.json) · [验收记录](UoC2-ZH/reports/v1-rc-game-test.md)

各版本清单保存完整指纹，交付差异见[修改记录](UoC2-ZH/CHANGELOG.md)。

## 版本规则

按[主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)维护包、标签和配套记录。新版本清单互记对方版本与指纹，已发清单、ZIP 和标签保持原样。新增兼容组合写入新版清单和[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)。回退按[维护流程](MAINTENANCE.md)执行。
