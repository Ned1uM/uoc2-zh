# 《统一指挥 II》简体中文精校

适用于 Windows Steam Build 25892462 的简体中文（`chi`）。**日常使用可下载 v1.5.2，测试新译文请选 v1.5.3-rc.1。** 两者都能单独使用。 要改善单位面板的长名称显示，可加装《统一指挥 II》简体中文界面增强。目前增强包处于试装阶段。

| 下载 | 内容 | 状态 |
|---|---|---|
| [基础包 v1.5.3-rc.1 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3-rc.1/UoC2-ZH/release/v1.5.3-rc.1/UoC2_ZH_Proofread-v1.5.3-rc.1.zip) | 相对 v1.5.2 修订 297 条，另补 10 个缺键 | 候选，部分部队标题通过联装初验 |
| [增强包 D1 Alpha 7 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/enhanced-d1-alpha7/UoC2-ZH/release/d1-alpha7/UoC2-ZH-D1-Alpha7.zip) | 仅调整部队标题，按新词典重新排版，不含词典 | 独立试装包，部分部队标题通过联装初验 |
| [基础包 v1.5.2 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.2/UoC2-ZH/release/v1.5.2/UoC2_ZH_Proofread-v1.5.2.zip) | 简中词典，本版修订 500 条部队名称和 12 条兵种类型 | 正式版，可单独安装和卸载 |
| [增强包 D1 Alpha 6 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/d1-alpha6/UoC2-ZH/release/d1-alpha6/UoC2-ZH-D1-Alpha6.zip) | 单位标题字体与布局，长名按整名缩小，少量分两行 | 可选试装，不含词典，可单独撤回 |

## 版本兼容表

| 基础包 | 增强包 | 已确认的范围 |
|---|---|---|
| v1.5.3-rc.1 | 不安装 | [基础包验收](UoC2-ZH/reports/v1.5.3-rc.1-acceptance.md)通过，原版字体下长标题仍可能越框 |
| v1.5.3-rc.1 | D1 Alpha 7 | [离线配套检查](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md)覆盖 5,412 个标题、10,631 个配对。[联装初验](FEEDBACK.md#d1-alpha-7-联装初验)已确认部分标题，单装、增援点击区和独立撤回待验 |
| v1.5.3-rc.1 | D1 Alpha 6 或更早 | 不建议联装。旧版未按本次 163 个新增完整标题适配 |
| v1.5.2 | 不安装 | 基础包可独立使用。原版字体下部分长名有超宽风险，单装画面未逐项实测 |
| v1.5.2 或原样的 v1.5.2-rc.1 | D1 Alpha 6 | 2560×1351 窗口、UI 150% 联装初验正常。极长名、徽章和模型边界、增援最终显示与实机撤回仍待专项复测 |
| v1.5.2 | D1 Alpha 5 或更早 | 请勿混装。旧包按旧译文匹配标题，不能保证新版名称的排版 |

v1.5.2 与受测候选 ZIP 逐字节相同，已装未改动的候选无需重装。两版词典的 SHA-256 前缀均为 `78d3fb16abf9`。核对[完整指纹与适配依据](VERSION.md#当前配套)后再更换版本。基础包与增强包配套测试、独立发版，只启用一份增强包。

**排版按一套设置验收。** 开启“忽略系统 UI 缩放”时，以 UI 150% 为准。Alpha 6 随包说明中的双档实测要求已取消，玩家无需切换缩放或分辨率。其他比例的离线检查见[界面适配与实测](ROADMAP.md#界面适配与实测)。

[候选清单](UoC2-ZH/release/v1.5.3-rc.1/manifest.json) · [实机复测顺序](UoC2-ZH/reports/v1.5.3-rc.1-acceptance.md#实机复测顺序) · [150% 面板原图](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-150.png) · [增援内部原图](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-d1-alpha7/UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-reinforcement.png)

[稳定版清单](UoC2-ZH/release/v1.5.2/manifest.json) · [正式版验收](UoC2-ZH/reports/v1.5.2-stable-acceptance.md) · [Alpha 6 联装记录](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#alpha-6-离线验收与复测) · [修改记录](UoC2-ZH/CHANGELOG.md)

## 安装与卸载

1. 完全退出游戏，检查工坊和本地是否有其他中文包或单位面板补丁。将准备替换的旧包备份到 `%LOCALAPPDATA%\.uoc2\_packages` **以外**，只改目录名仍可能被加载。
2. 从本页顶部下载所需 ZIP，解压到 `%LOCALAPPDATA%\.uoc2\_packages`。不要使用 GitHub 的源码压缩包。核对以下相对路径，两个包的目录应当并列，不能多套一层。
   - 基础包 `UoC2_ZH_Proofread\localization\chi\strings.yml`
   - 候选配套增强包 `UoC2-ZH-D1-Alpha7\config\ui\sheets\unit.patch.yml`，同目录树内应有 `assets\fonts\UoC2D1Serif7-Bold.ttf`。稳定版配 Alpha 6 时路径里的两处版本数字均为 6
3. 从 Steam 启动简体中文，检查“剧本编辑器”“独立剧本”等菜单。联装时再查看单位标题。显示异常可按[维护流程](MAINTENANCE.md)排查。
4. 退出游戏，将需要撤回的包目录单独移出 `_packages`。只移出增强包可保留汉化，移出两包后可对照官方中文。不要改动其他剧本或游戏文件。切换语言、更新游戏或换用其他单位面板补丁前先撤回增强包。

## 发展方向

现有 16,805 个英文对应分支已完成首轮复核，另有 36 个中文独有形式。[22 条暂译](UoC2-ZH/release/v1.5.2/后续版本待校对.csv)保留待考。先按[译名规则](UoC2-ZH/REVIEW_PLAN.md#部队名称与兵种)核实文本，再单独检查控件能否完整显示。反馈见[问题台账](FEEDBACK.md)，后续计划见[路线图](ROADMAP.md)。

本轮已将[发布后初稿](UoC2-ZH/reports/recheck-152/README.md)与[同类军事专名专项](UoC2-ZH/reports/v1.5.3-military.md)合入候选。例子包括皇家东肯特团（Buffs）第4营和第22“阿尔卑斯猎兵”步兵师。五个编辑器目标全称改用中英双名，游戏短名保持原样。详见[全部改译](UoC2-ZH/release/v1.5.3-rc.1/相比稳定版的改动.csv)和[独立补缺](UoC2-ZH/reports/recheck-152/supplements.csv)。

## 查询词条

[下载离线词条索引](https://github.com/Ned1uM/uoc2-zh/raw/refs/heads/main/UoC2-ZH/reports/localization-trace/汉化词条索引.html) 后用浏览器打开，输入序号、名称或关卡即可查来源和共用位置。索引保留 v1.5.2 预览，另列 v1.5.3-rc.1 的改译、补缺和候选行号，使用时无需安装 Mod。详见[使用说明和离线证据](UoC2-ZH/reports/localization-trace/)。

## 项目导航

[项目状态与下一步](PROJECT_STATUS.json) · [复核及额度控制](UoC2-ZH/REVIEW_PLAN.md)

- [技术维护](MAINTENANCE.md) · [发布验收](RELEASE_CHECKLIST.md)
- [Sol 接手指南](UoC2-ZH/SOL_HANDOFF.md) · [工作区](UoC2-ZH/README.md) · [第一阶段资料](UoC2-phase1/README.md)
