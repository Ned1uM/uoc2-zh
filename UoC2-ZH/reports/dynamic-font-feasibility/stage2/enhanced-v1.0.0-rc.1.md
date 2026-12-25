# 界面增强 v1.0.0-rc.1 配套验收

适用于 Windows Steam Build 25892462 的简体中文。基础精校 v1.5.3 与界面增强 v1.0.0-rc.1 配套发布，各自编号、安装和撤回。增强候选收录 D1，调整部队标题字号、分行和位置。

| 制品 | 标签与清单 | ZIP SHA-256 |
|---|---|---|
| [精校主页](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md) · [精校 v1.5.3 ZIP](https://github.com/Ned1uM/uoc2-zh/raw/refs/tags/v1.5.3/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip) | [v1.5.3 清单](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/release/v1.5.3/manifest.json) | `11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217` |
| [界面增强主页](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/README.md) · [增强 v1.0.0-rc.1 ZIP](../../../release/enhanced-v1.0.0-rc.1/UoC2-ZH-Enhanced-v1.0.0-rc.1.zip) | [enhanced-v1.0.0-rc.1 清单](../../../release/enhanced-v1.0.0-rc.1/manifest.json) | `7504ab7c696c3785bd21696c77ca5804c1f34fd2c0f0b501df37a5074c0a4f19` |

精校词典 SHA-256 为 `01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e`。正式版词典及 ZIP 与受测的 v1.5.3-rc.1 逐字节相同。两份新清单互记配套版本、ZIP 指纹和适配范围。

## 新制品离线验收

增强候选采用安装根目录 `UoC2-ZH-Enhanced`，随包说明已更新。其字体、面板补丁和 OFL 与 [D1 Alpha 7](d1-a7-report.md) 逐字节相同。以下结果从两个新制品分别重新加载后得到，各档共用原排版。

| 离线画布 | 标题 | 标题与兵种配对 | 边框最小余量 | 徽章最小净距 | 蓝字最小净距 | 双行最小行距 |
|---|---:|---:|---:|---:|---:|---:|
| 100% 部队面板 | 5,412 | 10,631 | 2 px | 2 px | 2 px | 2 px |
| 150% 部队面板 | 5,412 | 10,631 | 4 px | 3 px | 5 px | 3 px |
| 增援内部画布，44 px 绘字 | 5,412 | 10,631 | 5 px | 4 px | 6 px | 4 px |

隔离加载核对标题字体、面板位置、基础词典和其他样式。只移出增强包后，标题字体和位置恢复，基础词典保持相同指纹。增援视口覆盖标题区。历史 [150% 原尺寸对照](d1-a7-150.png)和[增援内部画布对照](d1-a7-reinforcement.png)沿用同一套字体与译名，记录的是 Alpha 7 的离线样本。

## 实机证据与待验

实机运行的是精校 v1.5.3-rc.1 与 D1 Alpha 7。Windows Steam Build 25892462、简体中文、开启“忽略系统 UI 缩放”、UI 150%。核对了部队与司令部名称、部队和司令部增援列表左右边缘的点击与部署，以及卡牌翻面、回收和声望结算。北风行动已有联装画面。 [主线实机记录](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/reports/v1.5.3-game-test.md)

待在《北风行动》同一存档核对基础包单装、增强候选新目录联装及单独撤回后的画面。任务目标判定和编辑器布局已延期。D1 随增强候选交付，正式版另行验收。 [现行实机清单](TESTS.md#增强候选实机待验)

## 复现

使用 Windows Steam Build 25892462、Python 3.14 和 FontTools 4.69.1。从本目录运行 [配套验收脚本](verify_d1_pair.py)。令 `$base` 指向主线的 `UoC2-ZH/release/v1.5.3` 目录，`$enhanced` 指向本分支的 `UoC2-ZH/release/enhanced-v1.0.0-rc.1` 目录，`$wheel` 指向 FontTools 轮包。主线同级发行目录保留 v1.5.2 和 v1.5.3-rc.1 两个 ZIP，本分支保留 v1.5.1、Alpha 7 及其归档证据。

```powershell
python -B -X utf8 verify_d1_pair.py --base $base --enhanced $enhanced --wheel $wheel
```

脚本校验两包的实际归档和清单，重放新目录的加载、三种画布及独立撤回。版本、互记指纹和后续兼容管理遵循[主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)。
