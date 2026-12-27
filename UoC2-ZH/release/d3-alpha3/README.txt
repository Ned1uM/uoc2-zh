《统一指挥 II》简体中文界面增强 · D3 Alpha 3
小范围试装版　Windows Steam Build 25892462　简体中文（chi）
配套《统一指挥 II》简体中文精校 v1.5.3
基础 ZIP　UoC2_ZH_Proofread-v1.5.3.zip
词典 SHA-256　01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e

本次试装

保留增强 v1.1.0 的 D1 部队卡与 D2 目标、计分排版。在司令部详情中，D3 使用中文专用样式和 D2 额外目标粗体，按完整名称适配 35 种长标题。253 种常规标题沿用原样。只调整显示，不含基础词典、游戏程序、数值或存档。此版本待实机验收，不是正式版。
将领姓名下沿和极长姓名仍可能被遮住。司令部选择器与增援提示没有改动。自定义名称不保证命中。
只有 D3 的详情样式限定简中，D1 和 D2 的面板补丁不会随语言自动停用。切换语言、更新游戏或启用其他同类补丁前请先撤回整包。

安装前后

1. 完全退出游戏。先核实基础包 v1.5.3。检查本地和创意工坊中是否还有修改同一面板、字体或司令部样式的包。
2. 将现有 UoC2-ZH-Enhanced 整个目录备份到 %LOCALAPPDATA%\.uoc2\_packages 之外，同时移出旧版 D1 试装包。不要覆盖解压或仅在原位置改名。一次只启用一个增强版本。
3. 将本 ZIP 中完整的 UoC2-ZH-Enhanced 放在 _packages 下，与 UoC2_ZH_Proofread 并列。增强目录下直接可见 assets、config、README.txt 和 OFL.txt。核对下列文件，避免多套一层目录。

   UoC2-ZH-Enhanced\assets\fonts\UoC2D2Bonus4-Bold.ttf
   UoC2-ZH-Enhanced\config\ui\css\hq_sheet_chi.css
   UoC2-ZH-Enhanced\config\ui\sheets\unit.patch.yml
   UoC2-ZH-Enhanced\config\ui\sheets\objective.patch.yml
   UoC2-ZH-Enhanced\config\ui\sheets\score.patch.yml

4. 试装验收采用简体中文、开启“忽略系统 UI 缩放”、UI 150%。从新关卡的试玩入口开始，勿使用个人战役进度。先看波罗的海沿岸第2方面军和南斯拉夫人民解放军第1集团军，再核对将领、指挥点、部队名称与目标页。反馈请附关卡、回合、窗口尺寸和已脱敏的原尺寸截图。

撤回

只撤回 D3 时，退出游戏，把试装目录整体移出 _packages，恢复完整的正式增强 v1.1.0。必须恢复原来的共享粗体，不要只移走 CSS，也不要删除 D2 字体。
整体撤回时，退出游戏，把整个增强目录移出 _packages，保留精校 v1.5.3 即可。

字体与许可

五份字体源自 Noto Serif CJK SC Bold 和 Regular，保留原有版权声明。
https://github.com/notofonts/noto-cjk/tree/32a5844539f2e348ed36b44e990f9b06d7fb89fe
D1　UoC2D1Serif7 Bold
D2　UoC2D2Obj4 Bold、UoC2D2Bonus4 Bold、UoC2D2Info4 Regular、UoC2D2Score4 Bold
D3　复用 UoC2D2Bonus4 Bold，追加整名替换与按字形比例调整的轮廓。
派生字体保留独立族名和内部版本号。修改涉及字形、整名缩放、标点、分行、字距、位置及 OpenType 上下文规则。文件使用游戏查找所需的 .ttf 后缀，内部为 OpenType CID CFF。
字体及派生版适用 SIL Open Font License 1.1。分发时保留版权声明和许可，字体禁止单独出售。完整条款见 OFL.txt。
