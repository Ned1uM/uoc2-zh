# 界面增强 v1.0.0 正式版验收

2026-12-26 · Windows Steam Build 25892462 · 简体中文（`chi`）

**D1 部队标题排版通过验收。** 基础精校继续使用 v1.5.3。增强包从 [v1.0.0-rc.1](enhanced-v1.0.0-rc.1.md) 原样转正，ZIP 只改外部文件名，已安装候选版的玩家无需重装。包内 `README.txt` 保留候选版标识，正式状态见新清单与标签。

| 制品 | 标签与清单 | ZIP SHA-256 |
|---|---|---|
| [精校主页](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md) · [精校 v1.5.3 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) | [v1.5.3 清单](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/release/v1.5.3/manifest.json) | `11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217` |
| [界面增强主页](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/README.md) · [增强 v1.0.0 ZIP](../../../release/enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip) | [enhanced-v1.0.0 清单](../../../release/enhanced-v1.0.0/manifest.json) | `7504ab7c696c3785bd21696c77ca5804c1f34fd2c0f0b501df37a5074c0a4f19` |

基础词典 `strings.yml` 的 SHA-256 为 `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e`。基础清单保留当时的增强候选记录，新组合由[增强正式清单](../../../release/enhanced-v1.0.0/manifest.json)和[版本兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)登记。候选 ZIP 内的字体、面板补丁、说明和许可与实测文件逐字节比对一致，基础词典也一致。

## 北风行动实机对照

开启“忽略系统 UI 缩放”，UI 150%，显示器 2560 × 1440，有边框窗口配置为 2560 × 1351。由“新关卡 → 独立剧本 → 北风行动”进入简单难度、默认变体。首次建立开局，之后读取同一存档。每次更换组合都完全退出并重启游戏。第一回合在萨尔布吕肯东南侧选中党卫军第17“古兹·冯·伯利辛根”装甲掷弹兵师。

| 轮次 | 日志中的两个 Mod 及先后顺序 | 同一部队的画面 |
|---|---|---|
| 基础包单装 | 仅 `UoC2_ZH_Proofread` | 标题向左越出，姓名前段被裁切 |
| 加装受测候选 | `UoC2-ZH-Enhanced`、`UoC2_ZH_Proofread` | 姓名完整，编制另起一行。蓝色兵种、模型、徽章和下方数值可辨 |
| 只撤回增强包 | 仅 `UoC2_ZH_Proofread` | 标题和蓝字位置回到单装状态，原有截断重现，基础译文保留 |

三个画面分别对应基础包原有显示、D1 生效和单独撤回成功。旧版 Alpha 目录不可与本版同时加载。增强资源会影响其他语言，切换语言前须移出增强包并重启。

## 离线复验

从两份正式 ZIP 读取资源。以[Alpha 7 排版记录](d1-a7-report.md)核对整名、兵种配对、徽章、蓝字和增援视口，并在隔离目录检查仅撤回增强包时面板与基础词典的状态。下表为离线测量。

| 离线画布 | 标题 | 标题与兵种配对 | 边框最小余量 | 徽章最小净距 | 蓝字最小净距 | 双行最小行距 |
|---|---:|---:|---:|---:|---:|---:|
| 100% 部队面板 | 5,412 | 10,631 | 2 px | 2 px | 2 px | 2 px |
| 150% 部队面板 | 5,412 | 10,631 | 4 px | 3 px | 5 px | 3 px |
| 增援内部画布，44 px 绘字 | 5,412 | 10,631 | 5 px | 4 px | 6 px | 4 px |

## 实测范围

- [原组合实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)覆盖代表性长名、《左翼进攻战》的部队增援和《卡塞林隘口战役》的司令部增援。两个列表的左右边缘均可点击并完成部署。该轮使用精校 v1.5.3-rc.1 和 D1 Alpha 7，词典、字体和面板补丁与本次相同。
- 本次实机补齐新版安装目录与同场景三次对照。未重做两类增援的点击，也未在游戏内逐条检查所有配对。44 px 为增援内部绘字字号。其他 UI 比例仅作离线防裁切检查。
- 正式包只收录 D1。目标与计分、司令部详情、编辑器布局及任务目标达成判定均不在本次验收范围内。

## 复现

使用 Windows Steam Build 25892462、Python 3.14 和 FontTools 4.69.1。在本目录运行[双包复验脚本](verify_d1_pair.py)。`$base` 指向主线 `UoC2-ZH/release/v1.5.3`，`$enhanced` 指向本分支 `UoC2-ZH/release/enhanced-v1.0.0`，`$wheel` 指向 FontTools 轮包。主线须保留 v1.5.2 和 v1.5.3-rc.1 两份历史 ZIP，增强分支须保留 v1.5.1、D1 Alpha 7、增强 v1.0.0-rc.1 及其归档证据。

```powershell
python -B -X utf8 verify_d1_pair.py --base $base --enhanced $enhanced --wheel $wheel
```

脚本先核对基础清单所记的来源候选，再逐字节核对正式 ZIP，回放三种画布及独立撤回。把 `$enhanced` 改为同级 `enhanced-v1.0.0-rc.1` 可单独复验来源候选。
