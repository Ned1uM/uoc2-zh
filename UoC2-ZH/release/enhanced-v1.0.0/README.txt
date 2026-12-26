《统一指挥 II》简体中文界面增强 v1.0.0-rc.1 · 候选版

适用于 Windows Steam Build 25892462，游戏语言为简体中文（chi）。
配套下载《统一指挥 II》简体中文精校 v1.5.3。本包收录 D1，调整单位面板的部队标题字号、分行和位置。名称和兵种译文由基础包提供。
基础包 ZIP  UoC2_ZH_Proofread-v1.5.3.zip
词典 SHA-256  01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e

安装与升级

1. 完全退出游戏。检查本地与工坊中是否还有其他中文包或单位面板补丁。
2. 打开 %LOCALAPPDATA%\.uoc2\_packages，将旧版界面增强（含 D1 Alpha 系列）及需要替换的基础包移出该目录。只改目录名仍可能加载。
3. 将配套的两个 ZIP 分别解压到 _packages。确认下列文件直接位于对应目录中，避免重复嵌套。

   UoC2_ZH_Proofread\localization\chi\strings.yml
   UoC2-ZH-Enhanced\assets\fonts\UoC2D1Serif7-Bold.ttf
   UoC2-ZH-Enhanced\config\ui\sheets\unit.patch.yml

4. 只启用一份增强包。启动游戏并查看部队面板。建议开启“忽略系统 UI 缩放”，UI 设为 150%。

使用范围

本版沿用 D1 Alpha 7 的字体和单位面板补丁。仅改动部队标题。目标栏、计分栏、司令部详情与编辑器布局均不在本版范围内。
当前资源会影响其他语言。更换语言、升级游戏或改用其他单位面板补丁前，请先撤回本包。
如需反馈，请附关卡、完整部队名称、游戏 Build、窗口尺寸、UI 设置和脱敏截图。

撤回

退出游戏，将 UoC2-ZH-Enhanced 整个目录移出 _packages 即可单独撤回界面增强。保留 UoC2_ZH_Proofread 可继续使用精校译文。
若要恢复游戏自带中文，将两个目录都移出 _packages 后重启。

字体来源

UoC2D1Serif7 Bold 基于 Noto Serif CJK SC Bold 1.001。
https://github.com/notofonts/noto-cjk/tree/32a5844539f2e348ed36b44e990f9b06d7fb89fe
派生字体保留原版权，独立命名。修改涉及字形子集、整名等比缩放、分行、标点、位置和 OpenType 上下文规则。
UoC2D1Serif7-Bold.ttf 使用游戏查找所需的后缀，文件内部为 OpenType CID CFF。
字体及其派生版适用 SIL Open Font License 1.1。分发须保留版权和许可，字体禁止单独出售。完整条款见 OFL.txt。
