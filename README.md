# 统一指挥 II · 简体中文精校

**[基础汉化 v1.5.2](VERSION.md)** 适用于 Windows Steam Build 25892462 的简体中文（`chi`）。本版修订 500 条部队名称和 12 条兵种类型。已装未改动的 v1.5.2-rc.1 的玩家无需重装，两个 ZIP 逐字节相同。

| 下载 | 修改内容 | 使用方式 |
|---|---|---|
| [基础汉化 v1.5.2 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.2/UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) | 简中词典，决定名称、兵种和其他文本的译法 | 正式版，可单独安装和卸载 |
| [排版增强 D1 Alpha 6 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/d1-alpha6/UoC2-ZH/release/d1-alpha6/UoC2-ZH-D1-Alpha6.zip) | 单位面板标题字体与布局，长名按整名缩小，少量分两行 | 可选试装包，不含词典，可单独撤回 |

两包在 2560×1351 窗口、UI 150% 下完成联装初验。**仅基础包转正**。D1 仍需对照基础包单装、增援窗最终显示和实机撤回。

**排版按一套设置验收。** 开启“忽略系统 UI 缩放”时，以 UI 150% 为准。Alpha 6 随包说明中的双档实测要求已取消，玩家无需切换缩放或分辨率。其他比例的离线检查见[界面适配与实测](ROADMAP.md#界面适配与实测)。

[构建清单](UoC2-ZH/release/v1.5.2/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.2-stable-acceptance.md) · [D1 联装记录与复测清单](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测) · [修改记录](UoC2-ZH/CHANGELOG.md)

## 安装与卸载

1. 完全退出游戏，检查工坊和本地是否有其他中文包或单位面板补丁。将准备替换的旧包备份到 `%LOCALAPPDATA%\.uoc2\_packages` **以外**，只改目录名仍可能被加载。不要混装多个 D1 版本。
2. 从上表下载所需 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。不要使用 GitHub 的源码压缩包。核对以下相对路径，两个包的目录应当并列，不能多套一层。
   - 基础包 `UoC2_ZH_Proofread\localization\chi\strings.yml`
   - 可选增强包 `UoC2-ZH-D1-Alpha6\config\ui\sheets\unit.patch.yml`，同目录树内还应有 `assets\fonts\UoC2D1Serif6-Bold.ttf`
3. 从 Steam 启动简体中文，检查“剧本编辑器”“独立剧本”等菜单。联装时再查看单位标题。显示异常可按[维护流程](MAINTENANCE.md)排查。
4. 退出游戏，将需要撤回的包目录单独移出 `_packages`。只移出 D1 可保留汉化，移出两包后可对照官方中文。不要改动其他剧本或游戏文件。切换语言、更新游戏或换用其他单位面板补丁前先撤回 D1。

## 发展方向

现有 16,805 个英文对应分支已完成首轮复核，另有 36 个中文独有形式。[22 条暂译](UoC2-ZH/release/v1.5.2/后续版本待校对.csv)保留待考。先按[译名规则](UoC2-ZH/REVIEW_PLAN.md#部队名称与兵种)核实文本，再单独检查控件能否完整显示。反馈见[问题台账](FEEDBACK.md)，后续计划见[路线图](ROADMAP.md)。

[发布后全量复查](UoC2-ZH/reports/recheck-152/README.md)记录了 118 条待合并修订，含 [3 处史实订正](UoC2-ZH/reports/recheck-152/README.md#史实订正)和[已用卡牌的回收提示](UoC2-ZH/reports/recheck-152/runtime.md#背面朝上的卡牌)。另有 [10 条原版补缺](UoC2-ZH/reports/recheck-152/runtime.md#原版既有缺键及运行时边界)，涉及剧本编辑器目标全称、配属分队和司令部。[24 个修订的部队名称键](UoC2-ZH/reports/recheck-152/fit.md)已作离线试排。以上变更均未进入下载包。

## 查询词条

[下载离线词条索引](https://github.com/Ned1uM/uoc2-zh/raw/refs/heads/main/UoC2-ZH/reports/localization-trace/汉化词条索引.html) 后用浏览器打开，输入序号、名称或关卡即可查来源和共用位置。索引以 v1.5.2 为准，另列复查稿，使用时无需安装 Mod。详见[使用说明和离线证据](UoC2-ZH/reports/localization-trace/)。

## 项目导航

[项目状态与下一步](PROJECT_STATUS.json) · [复核及额度控制](UoC2-ZH/REVIEW_PLAN.md)

- [技术维护](MAINTENANCE.md) · [发布验收](RELEASE_CHECKLIST.md)
- [Sol 接手指南](UoC2-ZH/SOL_HANDOFF.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
