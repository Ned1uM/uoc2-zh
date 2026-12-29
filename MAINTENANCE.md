# 简体中文界面增强技术维护

[接手指南](UoC2-ZH/SOL_HANDOFF.md) · [研究复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md#复现) · [验收清单](RELEASE_CHECKLIST.md) · [基础包维护](https://github.com/Ned1uM/uoc2-zh/blob/main/MAINTENANCE.md)

## 状态维护与复用

[开发规范](DEVELOPMENT.md)集中维护字体分工与共享资源回归。`enhancement_work` 记录专项进展，`d2_prototype` 和 `d3_prototype` 分别追踪原型证据。D1、D2 的基本目标已完成，已随增强 v1.1.0 正式发布。

- `enhancement` 保存当前正式组合，`enhancement_candidate` 保留已转正的[来源候选](UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md)。按[正式复验说明](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#复现)检查十个成员、压缩归档、实际词典与整包撤回。不要用只识别四个文件的 D1 历史检查器验收合包。
- [项目状态](PROJECT_STATUS.json)中的 `stable`、`candidate`、`scope` 和实测标记对应 v1.5.1 复现基线。[主线状态](https://github.com/Ned1uM/uoc2-zh/blob/main/PROJECT_STATUS.json)记录实际交付的基础包。历史构建过程见[原维护说明](https://github.com/Ned1uM/uoc2-zh/blob/5a6694178f09c8bde4a1e46b8b70709c0faa995b/MAINTENANCE.md)。
- [增强正式清单](UoC2-ZH/release/enhanced-v1.1.0/manifest.json)记录精校 v1.5.3 的版本和指纹。基础清单保留首发时的增强 v1.0.0-rc.1 记录。复验脚本先核对候选配对，再逐字节比对候选与正式 ZIP。按[当前配套复现](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#复现)核验新目录、实际词典和归档证据。Alpha 7 的选档和标题并集留作[历史复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md#复现)。
- [Alpha 6 清单](UoC2-ZH/release/d1-alpha6/manifest.json)记录打包时状态。[联装实机记录](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测)对应 v1.5.2-rc.1，正式版沿用受测词典。保留归档的 ZIP、随包说明和清单。
- 复现旧版本时按[该版脚本和输入](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md#复现)核对离线结果，不用新词典替换基线。基础译名、配套字体和展示控件分别记录。

- 两包按[主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)独立编号、配套发布。新增组合计入新版清单和[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)，已发清单保持原样。正文更新未影响增强项时，复核实际影响后可沿用旧增强版。紧急译文修复可先单发。

## 改译时的长度检查

按[主线改译检查](https://github.com/Ned1uM/uoc2-zh/blob/main/MAINTENANCE.md#改译时的长度检查)核对文本。改部队名称须复验 D1 的完整标题、兵种和模型配对，核实前导空格、标点、连字及动态名称。全名须查实际控件。改动单行后检查统一高度，双行检查人名、番号和建制断点。保留完整译名。

开启“忽略系统 UI 缩放”时，按[150% 统一基准](ROADMAP.md#界面适配与实测)确定字号及位置。其他缩放沿用同一方案，保留离线防裁切检查。模型相交比例用于挑选边界样本，实际可读性看首字、面部、武器、徽章与兵种行。增援窗最终画面独立核对。

## 共享字体维护

D3 复用 D2 额外目标粗体。维护时按[使用位置](DEVELOPMENT.md#字体与控件)追踪原始名称、翻译及共同命中的完整字符串。D1 单位标题字体继续独立。动到共享粗体时，对照[回归与验收](DEVELOPMENT.md#回归与验收)检查 D2 与 D3，再按实际版本复验 D1。

[固定英文原型](UoC2-ZH/reports/dynamic-font-feasibility/fixed-english/README.md)同时涉及计分和额外目标粗体。改译目标短名时须重取实际拼接整串，核实共用入口和前后缀反例。撤回原型应恢复试验前的两份字体，核对全部增强成员。保留其他实验时须按该组合另建基准。

试装时只撤回 D3，须退出游戏并整体移出试装目录，恢复原来的增强 v1.1.0。按 [Alpha 3 六态复现](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md#复现)核对两次回放、全部成员及详情实际打开的字体。保留 D1、D2 时应恢复原粗体及其引用，只移走 CSS 会残留新规则。整体撤回只保留精校包。实际操作需单独获准。

## 官方更新

Build、字体、词典或面板样式变化时，先核对原版加载路径、字体指纹、整名命中与相关控件。具体组合通过验证后再更新兼容范围。基础包的增删改与词典迁移按[官方更新流程](https://github.com/Ned1uM/uoc2-zh/blob/main/MAINTENANCE.md#官方更新)执行。

## 升级与回退

仅获准后操作。退出游戏，按[安装说明](README.md)核对目录，检查所有 Steam 库工坊、本地其他中文包及同路径补丁。工坊可能优先。不可删除用户剧本、擅自退订或覆盖未知内容。相同指纹无需重装。升级先将本项目旧包完整备份到加载目录外。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml"
```

按实际组合到[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)核对记录的基础版本和词典指纹。复现 Alpha 6 联装时，对照[基础词典清单](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.2/UoC2-ZH/release/v1.5.2/manifest.json)的 `yaml_sha256` 和 [D1 清单](UoC2-ZH/release/d1-alpha6/manifest.json)的 `files_sha256`。获准启动后核对本次日志的加载顺序、语言及资源错误。画面以实际观察或脱敏截图为准。

退出游戏后将整个 `UoC2-ZH-Enhanced` 目录移出 `_packages`，保留基础包。旧 Alpha 目录也须移出加载目录，避免与当前增强包共存。获准重启时与单装画面对照，检查字体、位置和点击区是否恢复。切换语言、升级游戏或换用其他面板补丁前先撤回增强包。基础包另按[主线流程](https://github.com/Ned1uM/uoc2-zh/blob/main/MAINTENANCE.md#升级与回退)回退。
