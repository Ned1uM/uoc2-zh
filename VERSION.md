# 当前稳定版 v1.5.2

| 项目 | 记录 |
|---|---|
| 分发 | 指定 GitHub 仓库，Git 标签 `v1.5.2` |
| 适配 | Windows 本机 Steam Build 25892462，语言 chi |
| 制品 | [安装包](UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) · [清单](UoC2-ZH/release/v1.5.2/manifest.json) |
| ZIP SHA-256 | `10083ee7c801efbf455fd3fd1da929015cc058301f1e279254df233bf18358de` |
| strings.yml SHA-256 | `78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979` |
| 来源 | [v1.5.2-rc.1](UoC2-ZH/release/v1.5.2-rc.1/manifest.json)，ZIP 及随包 CSV 逐字节沿用，仅 ZIP 外部文件名变化 |

相比 v1.5.1 [修订 512 条](UoC2-ZH/release/v1.5.2/相比稳定版的改动.csv)，含 500 条部队名与 12 条兵种类型。覆盖 16,805 条已复核英文分支及 36 条中文独有形式。7,003 条与官方中文不同，[22 条暂译](UoC2-ZH/release/v1.5.2/后续版本待校对.csv)继续保留。

基础包仅含词典，可以单独安装。此次[实机验收](UoC2-ZH/reports/v1.5.2-stable-acceptance.md)搭配 D1 Alpha 6。D1 仍为可选试装组件，原字体下部分长名称有超宽风险。请避免将本版与 D1 Alpha 5 混用。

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

- 修订号用于已确认的局部错误和小范围兼容修复。次版本用于成组优化。重大兼容性或安装方式变化再考虑主版本。[路线图](ROADMAP.md)中的版本号仅为建议，不代表开发已启动或已承诺发布。
- 同一版本目录、标签与压缩包固定不变。新版本建立独立目录，记录来源、适配 Build、指纹、改动和测试范围。回退按[维护流程](MAINTENANCE.md)进行。
- 当前稳定版以本页与对应标签为准。工作树中的候选和构建时状态不得替代已验收基线。
