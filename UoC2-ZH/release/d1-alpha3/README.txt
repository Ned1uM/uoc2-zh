《统一指挥 II》部队标题增强 · D1 Alpha 3
Windows Steam Build 25892462  |  简中精校 v1.5.1 的可选附加包

本包只供简体中文环境试装。当前验收覆盖离线绘字、资源加载与隔离撤回，实机显示和撤回仍待确认。
增强包常驻时也会影响其他语言，派生字体删减了部分日语、韩语专用异体。切换语言、升级游戏或启用其他部队面板 Mod 前，请退出游戏并移出增强包。

安装

1. 确认游戏使用简体中文，基础汉化 v1.5.1 可以单独运行。完全退出游戏。
2. 按 Win + R，输入 %LOCALAPPDATA%\.uoc2\_packages 并回车。保留 UoC2_ZH_Proofread。
3. 若有 Alpha 1、Alpha 2、旧 Alpha 3 或其他修改部队面板的 Mod，先把对应目录移至 _packages 之外。
   各版 D1 互斥。部队面板 Mod 尤其要留意 unit.yml 和 unit.patch.yml。
4. 将 ZIP 内完整的 UoC2-ZH-D1-Alpha3 文件夹放入 _packages，与 UoC2_ZH_Proofread 平级。
   打开增强包目录即可看到 config 和 assets。游戏通过包目录加载字体，游戏文件、基础汉化与 Windows 字体均保留原样。

观察

部队标题沿用同源宋体。登记的长名优先整名等比缩小，极长名可分两行显示。
查看字迹、番号和“缺编”等兵力状态能否辨认，同时检查文字是否出框、模型边缘遮挡和副标题。
从短名切换到长名再切回来，查看数字、司令部、目标栏和点击区是否正常。
动态名称、诊断输出、玩家改名和其他 Mod 新增名称可能超框。请在 100% 和 150% 分别检查部队面板和增援悬停窗，留意双行的行距、阴影和底部。
如遇异常请先撤回。反馈请附游戏 Build、剧本、部队名称、分辨率、UI 缩放和脱敏截图。

撤回

完全退出游戏，把 UoC2-ZH-D1-Alpha3 整个文件夹移至 _packages 之外，保留基础包，再启动游戏。
仅在 _packages 内重命名或移动，仍可能被游戏扫描。撤回后应恢复基础汉化的标题字体和位置。

字体来源

UoC2D1Serif3 Bold 基于 Noto Serif CJK SC Bold 1.001。
https://github.com/notofonts/noto-cjk/tree/32a5844539f2e348ed36b44e990f9b06d7fb89fe
派生版保留原版权，独立命名。修改涉及字形子集、部分标题的等比缩放、分行与标点排印、OpenType 整串规则。
文件使用游戏查找所需的 UoC2D1Serif3-Bold.ttf 名称，内部为 OpenType CID CFF。
字体及其派生版适用 SIL Open Font License 1.1。分发须保留版权和许可，字体禁止单独出售。完整条款见 OFL.txt。
