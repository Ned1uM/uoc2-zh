# 当前稳定版 v1.5.3

2026-12-25 · Windows Steam Build 25892462 · 简体中文（`chi`）

## 当前配套

| 制品与状态 | 标签 | ZIP SHA-256 |
|---|---|---|
| [基础包 v1.5.3](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) · 正式版 | `v1.5.3` | `11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217` |
| [增强包 v1.1.0](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.1.0/UoC2-ZH/release/enhanced-v1.1.0/UoC2-ZH-Enhanced-v1.1.0.zip) · 正式版，含 D1 和 D2 | `enhanced-v1.1.0` | `96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90` |
| [增强包 v1.0.0](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-v1.0.0/UoC2-ZH/release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) · 旧版，仅含 D1 | `enhanced-v1.0.0` | `7504ab7c696c3785bd21696c77ca5804c1f34fd2c0f0b501df37a5074c0a4f19` |

2026-12-27，增强 v1.1.0 与精校 v1.5.3 正式配套。沿用 [v1.1.0-rc.1](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0-rc.1/UoC2-ZH/release/enhanced-v1.1.0-rc.1/manifest.json) 的全部 ZIP 字节，仅更改外部文件名。包内说明保留候选标识，已安装该候选版无需重装。[验收记录](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0/UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md)涵盖三档离线复验、UI 150% 六关实测、三关整包撤回抽查与塔林完成态。

[增强正式清单](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0/UoC2-ZH/release/enhanced-v1.1.0/manifest.json)和[版本兼容表](README.md#版本兼容表)登记当前组合。[基础清单](UoC2-ZH/release/v1.5.3/manifest.json)保留首发时配套的 v1.0.0-rc.1 记录。基础包的 `strings.yml` SHA-256 为 `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e`。

- **基础包**　[正式版验收](UoC2-ZH/reports/v1.5.3-stable-acceptance.md)保留受测候选 ZIP 和两份 CSV 的全部字节。相对 v1.5.2 [修订 297 条](UoC2-ZH/release/v1.5.3/相比稳定版的改动.csv)，[补齐 10 键](UoC2-ZH/reports/recheck-152/supplements.csv)。16,805 个已复核英文分支、36 个中文独有形式和 10 个补缺合计 16,851 个词典分支。[22 条暂译](UoC2-ZH/release/v1.5.3/后续版本待校对.csv)继续保留。
- **增强 v1.0.0**　2026-12-26，v1.0.0-rc.1 通过[正式版验收](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)并原样转正。保留受测 ZIP 和包内候选说明，已安装者无需重装。《北风行动》验证了单装、联装和只撤回 `UoC2-ZH-Enhanced` 后的显示。两类增援点击与部署见[原组合实测](UoC2-ZH/reports/v1.5.3-game-test.md)。

专项进度另见[增强包版本计划](ROADMAP.md#增强包版本计划)。D1、D2 的基本目标已完成。增强 v1.1.0 已正式发布。[D3 Alpha 3](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d3-alpha3/UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md) 试装包已通过离线验收，未安装、未实机。

基础包 v1.6.0 规划中的 [E1 建表](UoC2-ZH/reports/layout-e1/)、[动态宽度与参数](UoC2-ZH/reports/layout-e1/phase2/)及[第三阶段排版风险扫描](UoC2-ZH/reports/layout-e1/phase3/)已完成离线验收。另列证据缺口，未完成全库净宽与像素验证，未实机。正式译文及两包制品不变，未制作新候选。

## 来源候选 v1.5.3-rc.1 与 D1 Alpha 7

[基础候选](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3-rc.1/UoC2-ZH/release/v1.5.3-rc.1/manifest.json)已原样晋升。[D1 Alpha 7](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/release/d1-alpha7/manifest.json)保留原标签和[构建证据](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md)。试装版的目录名和说明只适用于该归档。

## 上一稳定版 v1.5.2

| 项目 | 记录 |
|---|---|
| 包名 | 《统一指挥 II》简体中文精校（基础包） |
| 分发 | 指定 GitHub 仓库，Git 标签 `v1.5.2` |
| 适配 | Windows 本机 Steam Build 25892462，语言 chi |
| 制品 | [安装包](UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) · [清单](UoC2-ZH/release/v1.5.2/manifest.json) |
| ZIP SHA-256 | `10083ee7c801efbf455fd3fd1da929015cc058301f1e279254df233bf18358de` |
| strings.yml SHA-256 | `78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979` |
| 来源 | [v1.5.2-rc.1](UoC2-ZH/release/v1.5.2-rc.1/manifest.json)，ZIP 及随包 CSV 逐字节沿用，仅 ZIP 外部文件名变化 |

相比 v1.5.1 [修订 512 条](UoC2-ZH/release/v1.5.2/相比稳定版的改动.csv)，含 500 条部队名与 12 条兵种类型。覆盖 16,805 条已复核英文分支及 36 条中文独有形式。7,003 条与官方中文不同，[22 条暂译](UoC2-ZH/release/v1.5.2/后续版本待校对.csv)继续保留。

### v1.5.2 与 D1 Alpha 6 联装初验

[基础包 v1.5.2](README.md#版本兼容表)仅含词典，可独立安装。对应的《统一指挥 II》简体中文界面增强为 [D1 Alpha 6](https://github.com/Ned1uM/uoc2-zh/tree/d1-alpha6/UoC2-ZH/release/d1-alpha6)。此组合在 Steam Build 25892462 的简中环境下联装初验通过。基础包原版字体下部分长名有超宽风险。请勿搭配 Alpha 5。

| 联装核对项 | 依据 |
|---|---|
| v1.5.2 与 v1.5.2-rc.1 | 两版词典的完整 SHA-256 见上方 v1.5.2 记录，均为同一份受测译文 |
| D1 Alpha 6 ZIP SHA-256 | `34a4f317a047973db0d86a0c1a628fbd6eec8b953ede85aa00b3434ff3379930` |
| 证据边界 | [Alpha 6 清单](https://github.com/Ned1uM/uoc2-zh/blob/d1-alpha6/UoC2-ZH/release/d1-alpha6/manifest.json)中的 v1.5.1 和实测标志记录构建时基线。后续适配看[联装实测记录](UoC2-ZH/reports/v1.5.2-stable-acceptance.md)及[增强包待验项](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测) |

## 来源候选 v1.5.2-rc.1

- [候选包](UoC2-ZH/release/v1.5.2-rc.1/UoC2_ZH_Proofread-v1.5.2-rc.1.zip) · [原始清单](UoC2-ZH/release/v1.5.2-rc.1/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.2-rc.1-acceptance.md) · [部队名称与兵种专项复核](UoC2-ZH/reports/v1.5.2-unit-review.md)
- 已通过实测并原样晋升 v1.5.2，已安装该候选的玩家无需重装。原清单保留构建时状态。

## 来源候选 v1.5.1-rc.2

- [安装包](UoC2-ZH/release/v1.5.1-rc.2/UoC2_ZH_Proofread-v1.5.1-rc.2.zip) · [清单](UoC2-ZH/release/v1.5.1-rc.2/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.1-rc.2-acceptance.md) · [累计改动表](UoC2-ZH/release/v1.5.1-rc.2/相比稳定版的改动.csv)。
- 第二轮复核60条历史专名，较 rc.1 新增48条实际改译，相对 v1.5.0 累计81条，已通过用户实机及日志验收并原样晋升 v1.5.1。候选清单保留构建时状态。

## 上一候选 v1.5.1-rc.1

- [安装包](UoC2-ZH/release/v1.5.1-rc.1/UoC2_ZH_Proofread-v1.5.1-rc.1.zip) · [清单](UoC2-ZH/release/v1.5.1-rc.1/manifest.json) · [验收与核查](UoC2-ZH/reports/v1.5.1-acceptance.md) · [改动表](UoC2-ZH/release/v1.5.1-rc.1/相比稳定版的改动.csv)。
- 相对 v1.5.0 修订33条，包括32个缺编名称与朱可夫全名。[实机记录](UoC2-ZH/reports/v1.5.1-game-test.md)确认代表缺编名称与朱可夫全名正常显示；UI-01 原版遮挡且 Mod 加重，后续按[目标与地图联动](ROADMAP.md#留作界面适配研究)处理。其他长名称未逐项实测。

## 来源候选 v1.5.0-rc.2

- [安装包](UoC2-ZH/release/v1.5.0-rc.2/UoC2_ZH_Proofread-v1.5.0-rc.2.zip) · [清单](UoC2-ZH/release/v1.5.0-rc.2/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.0-acceptance.md)。已通过用户实测并以原始字节晋升正式版，源候选清单保留构建时状态。

## 历史版本

- [v1.5.1](UoC2-ZH/release/v1.5.1/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.1-stable-acceptance.md)
- [v1.5.0](UoC2-ZH/release/v1.5.0/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.0-stable-acceptance.md)
- [v1.1.0](UoC2-ZH/release/v1.1.0/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.1.0-acceptance.md)
- [v1.4.0-rc.1](UoC2-ZH/release/v1.4.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.4.0-acceptance.md)
- [v1.3.0-rc.1](UoC2-ZH/release/v1.3.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.3.0-acceptance.md)
- [v1.2.0-rc.1](UoC2-ZH/release/v1.2.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.2.0-acceptance.md)
- [v1.1.0-rc.1](UoC2-ZH/release/v1.1.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.1.0-rc.1-acceptance.md)
- [v1.0.0](UoC2-ZH/release/v1.0.0/manifest.json) · [验收记录](UoC2-ZH/reports/v1-rc-game-test.md)

各版本清单保存完整指纹，交付差异见[修改记录](UoC2-ZH/CHANGELOG.md)。

## 版本规则

基础包与界面增强包**独立编号、配套发布、分别验收**。两包各有一个安装目录，可单独安装和撤回。基础包只含词典，统一增强包按版本纳入 D1、D2、D3 等专项。

| 发行线 | 标签 | 编号原则 |
|---|---|---|
| 简体中文精校 | `vX.Y.Z`，候选加 `-rc.N` | 修订号用于局部订正，次版本用于成组优化 |
| 简体中文界面增强 | `enhanced-vX.Y.Z`，候选加 `-rc.N` | 兼容性修复递增修订号，纳入已验收的新功能递增次版本 |

1. 每次发布都给出明确的配套组合。主页并列展示两个下载链接、各自的正式或候选状态与验收范围。一个包转正不会改变另一个包的状态。
2. 修改部队名、兵种或配对关系，必须用新词典复验 D1。新增名称、分行、徽章和副标题均须复核。出现不匹配时先更新增强资源，再推荐新组合。改动目标、司令部名称或其共用字体时，按[配套检查](MAINTENANCE.md#两包配套与兼容性)复查所有使用位置。
3. 仅修改与增强无关的正文，复核后可沿用现有增强包。只更新增强资源时同样可沿用已核验的基础包。未变化的一方保留原版本号和下载文件。
4. 同批生成的两份清单互记对方的版本、标签和 ZIP SHA-256，增强清单另记基础词典指纹、Steam Build 和适用语言。复用历史制品时，在新清单和[兼容表](README.md#版本兼容表)登记新配对，保留旧清单原有记录。
5. 每个新版本使用独立目录和附注标签。保留历史候选、Alpha、制品、清单和证据。紧急单包修复按[兼容性检查](MAINTENANCE.md#两包配套与兼容性)单列，未验证的组合不推荐。发版前按[发布清单](RELEASE_CHECKLIST.md)分别核验。
