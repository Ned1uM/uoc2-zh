# 研究分支基础词典基线 v1.5.1

当前基础汉化稳定版见 [v1.5.2](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/VERSION.md)。本分支保留原始复现实验所需的 v1.5.1 快照。

| 项目 | 记录 |
|---|---|
| 分发 | 指定 GitHub 仓库，Git 标签 `v1.5.1` |
| 适配 | Windows 本机 Steam Build 25892462，语言 chi |
| 制品 | [安装包](UoC2-ZH/release/v1.5.1/UoC2_ZH_Proofread-v1.5.1.zip) · [清单](UoC2-ZH/release/v1.5.1/manifest.json) |
| ZIP SHA-256 | `6c43c358ae52573bd2002ac7cf1bb03489ac33c60726bd2953a8ba8c6c892a43` |
| strings.yml SHA-256 | `9173ed7716e7509e8e4bc8ba2b8d0e208f0b406f4f79e2c8651c2aa2704b5883` |
| 来源 | [v1.5.1-rc.2](UoC2-ZH/release/v1.5.1-rc.2/manifest.json)，ZIP 及随包 CSV 逐字节沿用，仅 ZIP 外部文件名变化 |

相比上一稳定版 v1.5.0 累计修订81条，覆盖16,805条英文对应译文和36条中文独有形式。全部16,805条英文分支均有复核或确认记录（100%），7,023条与官方译文不同，[22条暂译](UoC2-ZH/release/v1.5.1/后续版本待校对.csv)继续随包保存。[正式版验收](UoC2-ZH/reports/v1.5.1-stable-acceptance.md)记录安装、加载日志、用户实机测试范围及未测项目。已安装同一候选的用户无需重装。后续排版计划见[反馈台账](FEEDBACK.md)和[发展路线图](ROADMAP.md)。

## 界面增强 D1 Alpha 7

2026-12-25 · Windows Steam Build 25892462 · 简体中文。试装标签 `enhanced-d1-alpha7`，配套 [v1.5.3-rc.1](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3-rc.1/VERSION.md)，对应词典 SHA-256 为 `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e`。

[试装 ZIP](UoC2-ZH/release/d1-alpha7/UoC2-ZH-D1-Alpha7.zip) 的 SHA-256 为 `78a3d8855b3e68592f476bd6f967325bf163f3dc4d44d6092f90ac0684ace29b`。详见[制品清单](UoC2-ZH/release/d1-alpha7/manifest.json)、[离线验收](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md)及[实机待验](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-7-待验范围)。候选语料共 5,412 个不同标题和 10,631 个配对，5,284 个单行和 128 个双行。辅助回归另含历史译文，数字不叠加。部分部队标题通过[联装初验](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-7-联装初验)，统一增强候选尚未发版。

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

现行两包的版本规则以[主线 VERSION.md](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)为准。受测组合和适配范围见[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)，基础词典 SHA-256 见[主线版本记录](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#当前配套)。上文保留 v1.5.1 基线，当前增强版规划见[阶段与交付条件](ROADMAP.md#阶段与交付条件)。

增强版本使用 `enhanced-v1.0.0-rc.1`、`enhanced-v1.0.0` 等标签，兼容修复使用补丁号。原 `d1-alphaN` 和基础包版本标签继续用于各自的归档复现。

- 同一版本目录、标签与压缩包固定不变。新版本建立独立目录，记录来源、适配 Build、指纹、改动和测试范围。回退按[维护流程](MAINTENANCE.md)进行。
- 当前稳定版以 [main 版本记录](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md)及相应标签为准。本页 v1.5.1 仅为研究复现基线。[D1 Alpha 6](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)保留旧组合初验记录。现行试装包为 D1 Alpha 7。
