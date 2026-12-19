# 当前稳定版 v1.1.0

| 项目 | 记录 |
|---|---|
| 分发 | 私人仓库，Git 标签 `v1.1.0` |
| 适配 | Windows 本机 Steam Build 25892462，语言 chi |
| 制品 | [安装包](UoC2-ZH/release/v1.1.0/UoC2_ZH_Proofread-v1.1.0.zip) · [清单](UoC2-ZH/release/v1.1.0/manifest.json) |
| ZIP SHA-256 | `ee673c537d4ab12df6f80a91d2c798fd5c1225eda22140cfee59b9ffb40dc26f` |
| strings.yml SHA-256 | `9b9f4d2ba4bfdf7fd3e7a8ff33a1adc3a73c8cb14b2116138bb4a0835ae6f67d` |
| 来源 | [v1.1.0-rc.1](UoC2-ZH/release/v1.1.0-rc.1/manifest.json)，ZIP 及随包 CSV 逐字节沿用，仅 ZIP 外部文件名变化 |

相对 v1.0.0 实际修改 73 条，覆盖 16,805 条英文对应译文和 36 条中文独有形式。累计 7,366 条复核或确认记录，6,300 条与原译不同，[474 条暂定](UoC2-ZH/release/v1.1.0/后续版本待校对.csv) 继续随包保存。[正式版验收](UoC2-ZH/reports/v1.1.0-acceptance.md) 记录安装指纹、实机加载、柏林战役试用及未测事项。已安装该版本的本机无需重装。已知排版反馈按台账暂缓处理。

## 当前候选 v1.5.0-rc.2

- [安装包](UoC2-ZH/release/v1.5.0-rc.2/UoC2_ZH_Proofread-v1.5.0-rc.2.zip) · [清单](UoC2-ZH/release/v1.5.0-rc.2/manifest.json) · [离线验收](UoC2-ZH/reports/v1.5.0-acceptance.md)。Build 25892462，较 v1.4.0-rc.1 改变775条，相对 v1.1.0 累计858条。16,747条复核或确认记录、60条暂定，等待用户实机测试。
- ZIP SHA-256 `3bdd59f8535b3180044cfd7077bc9cffeaca6017f13c9f1c8698f5cb300eabce`；strings.yml SHA-256 `5c7f328517596fbeb1e42c6192814f3fb2c4b54637a6a6fc3dcd14407903e0ea`。

## 历史版本

- [v1.4.0-rc.1](UoC2-ZH/release/v1.4.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.4.0-acceptance.md)
- [v1.3.0-rc.1](UoC2-ZH/release/v1.3.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.3.0-acceptance.md)
- [v1.2.0-rc.1](UoC2-ZH/release/v1.2.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.2.0-acceptance.md)
- [v1.1.0-rc.1](UoC2-ZH/release/v1.1.0-rc.1/manifest.json) · [验收记录](UoC2-ZH/reports/v1.1.0-rc.1-acceptance.md)
- [v1.0.0](UoC2-ZH/release/v1.0.0/manifest.json) · [验收记录](UoC2-ZH/reports/v1-rc-game-test.md)

各版本清单保存完整指纹，交付差异见[修改记录](UoC2-ZH/CHANGELOG.md)。

## 版本规则

- 修订号用于已确认的局部错误和小范围兼容修复。次版本用于成组优化。重大兼容性或安装方式变化再考虑主版本。路线图不自动触发发布。
- 同一版本目录、标签与压缩包固定不变。新版本建立独立目录，记录来源、适配 Build、指纹、改动和测试范围。回退按[维护流程](MAINTENANCE.md)进行。
- 当前稳定版以本页与对应标签为准。工作树中的候选和构建时状态不得替代已验收基线。
