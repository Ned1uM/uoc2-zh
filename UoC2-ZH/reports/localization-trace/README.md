# 汉化词条与界面调用索引

[下载单文件索引](https://github.com/Ned1uM/uoc2-zh/raw/refs/heads/main/UoC2-ZH/reports/localization-trace/汉化词条索引.html) 后在浏览器离线打开。查序号、键名、中文预览、关卡路径或函数名。可先试 `5947`、`7895`、`9984`。GitHub 的代码预览无法运行检索。要从页面打开[技术笔记](汉化逆向笔记.md)、[计分表](计分面板英文拼接.csv)和[证据](离线证据.json)，请将它们保存在 HTML 旁边。

本目录根据项目作者提供的汉化逆向笔记、离线证据、计分表、索引、模板和两份脚本整理。依据 Steam Build 25892462 和仓库 [v1.5.2 正式包](../../release/v1.5.2/)重建。最初交接的三份生成文件在对应环境中可逐字节复现。仓库版增加动态引用、修订对照和来源校验，沿用原有 84 项离线断言及计分表。仅收录与汉化有关的定位信息和样例，不分发游戏程序或字节码。

## 怎么读

- v1.5.2 正式词典有 16,786 个顶层键、16,841 个带序号的叶值。保留正式版预览和行号。对照 v1.5.3-rc.1 的[118 条初稿](../recheck-152/changes.csv)、[179 条专项](../v1.5.3-military.csv)和[10 条补缺](../recheck-152/supplements.csv)，显示候选改译全文和候选行号。补缺不占旧序号。
- 16,796 个索引键中，资源、代码常量和教程可定位 14,845 个。沿三类拼键规则再定位 798 个，共 15,643 个。其余 1,153 个仍需查调用链，不能据此删词。候选 297 条中，258 条由第一组定位，34 条由拼键补齐，另 5 条有人工调用说明。
- 引用说明哪个文件或函数可能使用该键。判断玩家实际看到什么，还要核查条件、传参、后续覆盖、共用位置和显示控件。详见[调查笔记](汉化逆向笔记.md)与[反馈台账](../../../FEEDBACK.md)。

## 离线复验

在 `UoC2-ZH` 下执行。使用 Windows x64、CPython 3.14 和本仓库 `UoC2-phase1/vendor` 内的 PyYAML。单元测试可脱离游戏运行。其余命令需要可信的对应 Steam 安装和 DLC，保留 `steamapps/appmanifest_809230.acf` 与原有目录层级。默认安装目录为 `E:\Steam\steamapps\common\Unity of Command 2`，其他位置可在当前终端设置 `$env:UOC2_GAME`。

```powershell
python -I -B -X utf8 -m unittest discover -s reports/localization-trace -p "test_*.py"
python -I -B -X utf8 reports/localization-trace/probe.py
python -I -B -X utf8 reports/localization-trace/trace.py --verify
```

[probe.py](probe.py) 校验 Build 和选定模块的指纹，在内存替身上调用已审阅函数。断言覆盖包加载 6 项、查词 21 项、界面 5 项、折行 8 项、简报近似试排 7 项、地图标签 5 项、编辑器赋值 1 项、教程 3 项、计分 28 项。未导入游戏入口，不启动游戏。仅对可信文件使用。

[trace.py](trace.py) 默认在内存重建 HTML、CSV、JSON 并逐字节比对。两版词典分别从正式和候选 ZIP 提取，重建前逐键比对合并对照和冻结修订。日常复验无需安装 Mod。仅在复现旧组合 v1.5.2 与 Alpha 6 时加 `--installed`，额外只读核对基础词典和 D1 Alpha 6 的四个文件。脚本不查询存档或修改安装。

## 何时更新

1. 游戏更新时先按[官方更新流程](../../../MAINTENANCE.md#官方更新)比对原词典，复查 Build、Python 字节码版本、函数分支、资源路径和界面配置。对照 JSON 的 `pinned_modules` 与 `source`。`trace.py` 对 `source` 中 33 个补充模块、12 个配置文件和其余来源信息整体核对，即使 Build 未变也会拦截指纹变化。先查明差异并重审相关函数，禁止只替换哈希放行。
2. 词典、复核稿或拼键方式变化时，核对正式包清单、序号、分支、修订旧值和补缺的双语缺键条件。新基线另行确认。候选的全量变动与编辑器双名离线重放见 `tools/check_release_153.py`。保留历史正式包与旧版验收结论。
3. 调整[动态定位规则](dynamic_refs.py)或[页面模板](index.template.html)后，先验证样例。确认基线与变更范围后才执行 `python -I -B -X utf8 reports/localization-trace/trace.py --write`，只更新同目录中有变化的三份生成文件。复跑以上检查，抽查页面、增减引用和人工说明。不要直接编辑生成文件。
4. 影响画面的调整按[统一实测基准](../../../ROADMAP.md#界面适配与实测)另验。离线重放、字体测量和实机观察分开记录。
