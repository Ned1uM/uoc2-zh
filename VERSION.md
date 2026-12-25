# 当前稳定版 v1.5.2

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

## 当前配套

### 基础候选 v1.5.3-rc.1 与 D1 Alpha 7

2026-12-25 · Windows Steam Build 25892462 · 简体中文。两个包已离线验收并联装实测，部分部队标题[初验通过](FEEDBACK.md#d1-alpha-7-联装初验)。两包仍须分别完成验收。D1 是专项试装，统一增强候选尚未发行。

| 内容 | 来源或 SHA-256 |
|---|---|
| [基础候选](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3-rc.1/UoC2-ZH/release/v1.5.3-rc.1/UoC2_ZH_Proofread-v1.5.3-rc.1.zip) · `v1.5.3-rc.1` | `11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217` |
| [候选清单](UoC2-ZH/release/v1.5.3-rc.1/manifest.json) · strings.yml | `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e` |
| [D1 Alpha 7](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-d1-alpha7/UoC2-ZH/release/d1-alpha7/UoC2-ZH-D1-Alpha7.zip) · `enhanced-d1-alpha7` | `78a3d8855b3e68592f476bd6f967325bf163f3dc4d44d6092f90ac0684ace29b` |
| [增强清单](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/release/d1-alpha7/manifest.json) · 标题字体 | `82f740f4b3454628cc54e2e3fb7275f80611155a1979a08c0a5bd27ab72d92e1` |

[基础包验收](UoC2-ZH/reports/v1.5.3-rc.1-acceptance.md)核对 297 处改译、10 个补缺、零删除。增强包按候选 5,412 个完整标题与 10,631 个配对回归。5,284 个单行，128 个双行。保留[构建时的实机清单](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-7-待验范围)和[原尺寸对照](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png)。

### 稳定基础版与既有联装初验

[基础包 v1.5.2](README.md#版本兼容表)仅含词典，可独立安装。对应的《统一指挥 II》简体中文界面增强为 [D1 Alpha 6](https://github.com/Ned1uM/uoc2-zh/tree/d1-alpha6/UoC2-ZH/release/d1-alpha6)，暂无增强包正式版。此组合在 Steam Build 25892462 的简中环境下联装初验通过。基础包原版字体下部分长名有超宽风险。请勿搭配 Alpha 5。

| 联装核对项 | 依据 |
|---|---|
| v1.5.2 与 v1.5.2-rc.1 | 两版词典的完整 SHA-256 见页首，均为同一份受测译文 |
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

两包配套测试，各自编号、独立安装、撤回、验收和发版。每个包转正均须明确授权。相同数字在两个包中不表示配套。

| 发行线 | 标签和版本号 | 交付方式 |
|---|---|---|
| 《统一指挥 II》简体中文精校 | 沿用 `vX.Y.Z`，候选加 `-rc.N` | 主线仅交付简中词典。修订号用于已确认的局部问题，次版本用于成组优化 |
| 《统一指挥 II》简体中文界面增强 | 使用 `enhanced-` 前缀，如 `enhanced-v1.0.0-rc.1`、`enhanced-v1.0.0` | 每个版本只提供一个统一增强包。D1、D2、D3 为内部专项。通过验收的新增功能递增次版本，兼容性修复递增修订号，如 v1.0.1、v1.0.2 |

- 已有 `d1-alpha1` 至 `d1-alpha6` 等试验标签原样保留。D1 Alpha 7 属专项试装，使用独立标签 `enhanced-d1-alpha7`。首个统一候选和后续功能见[路线图](ROADMAP.md#增强包版本计划)。计划号不代表已有制品或发布日期。
- 每个增强版本标明 Steam Build、适配的基础包版本和词典 SHA-256。依据[配套检查](MAINTENANCE.md#两包配套与兼容性)更新[主页兼容表](README.md#版本兼容表)。纯正文修订未触及增强项时，复核后可沿用增强包。紧急译文修复可单独交付。
- 新版本独立建目录，保留既有压缩包、清单、候选、标签及测试证据。正式版沿用受测内容，按[发布清单](RELEASE_CHECKLIST.md)核验。重大兼容性或安装方式变化再考虑主版本升级。
