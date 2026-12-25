《统一指挥 II》简体中文界面增强 · D1 Alpha 7
Windows Steam Build 25892462  |  配套《统一指挥 II》简体中文精校 v1.5.3-rc.1

本包适用于简体中文。它调整部队标题的字体和位置。部队名称和兵种译文由基础包提供，基础包可独立安装和使用。
本版完成离线配套验收，实机显示、增援最终点击区和实机撤回待验。
各版 D1 互斥。增强包启用时也会影响其他语言。切换语言、升级游戏或启用其他部队面板 Mod 前，请退出游戏并移出本包。

安装

1. 确认基础汉化 v1.5.3-rc.1 可以单独使用。完全退出游戏。
2. 按 Win + R，输入 %LOCALAPPDATA%\.uoc2\_packages 并回车。保留 UoC2_ZH_Proofread。
3. 将其他版本 D1 或修改部队面板的 Mod 移到 _packages 之外，尤其留意含 unit.yml 或 unit.patch.yml 的包。
4. 将 ZIP 内完整的 UoC2-ZH-D1-Alpha7 文件夹放入 _packages，与 UoC2_ZH_Proofread 平级。
   打开增强包目录即可看到 config 和 assets。字体直接从此目录加载。

实机观察

开启“忽略系统 UI 缩放”，将 UI 设为 150%。各档共用同一排版，常规实机验收以 150% 为准。
由短名切到长名再切回，核对单行高度、双行间距、括号与人名完整性、徽章和副标题。
关注模型面部、武器和关键信息是否清楚。增援悬停窗单独检查最终裁切和点击区。
反馈时请附游戏 Build、关卡、完整部队名称、分辨率、UI 设置及脱敏截图。

撤回

完全退出游戏，将 UoC2-ZH-D1-Alpha7 整个文件夹移出 _packages，保留 UoC2_ZH_Proofread，再启动游戏。
仅在 _packages 内重命名或移动，该目录仍可能被游戏扫描。

字体来源

UoC2D1Serif7 Bold 基于 Noto Serif CJK SC Bold 1.001。
https://github.com/notofonts/noto-cjk/tree/32a5844539f2e348ed36b44e990f9b06d7fb89fe
派生字体保留原版权，独立命名。修改涉及字形子集、整名等比缩放、分行、标点、位置和 OpenType 上下文规则。
UoC2D1Serif7-Bold.ttf 使用游戏查找所需的后缀，文件内部为 OpenType CID CFF。
字体及其派生版适用 SIL Open Font License 1.1。分发须保留版权和许可，字体禁止单独出售。完整条款见 OFL.txt。
