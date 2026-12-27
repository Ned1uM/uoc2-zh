《统一指挥 II》简体中文界面增强 v1.1.0-rc.1
候选版 · Windows Steam Build 25892462 · 简体中文（chi）

配套使用《统一指挥 II》简体中文精校 v1.5.3。已装该基础包可直接保留。
基础包文件 UoC2_ZH_Proofread-v1.5.3.zip
词典 SHA-256  01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e

本包包含两项改进

D1  部队卡保留完整部队名称。过长时调整字号、字距和位置，部分称号按语义分两行。
D2  优化目标页及分数页中的战役名、地名、额外目标、说明和回合期限，给分值留出空间。地图图例的边距和高亮区域随计分页调整。
本包不含词典，不改变任务规则、分值、战斗数据或存档格式。游戏自动拼接的 Destroy 和 Keep … Alive 仍会显示。

安装和升级

1. 完全退出游戏。检查本地及创意工坊中是否有其他中文包或修改单位、目标、计分面板的补丁。
2. 在 %LOCALAPPDATA%\.uoc2\_packages 之外备份旧版。把已有 UoC2-ZH-Enhanced 或更早的 D1 试装目录整个移出加载目录。只在原处改名仍可能被游戏加载。
3. 将本 ZIP 解压至 _packages，确保两包目录并列。D1 和 D2 共用一个增强目录，请勿与其他增强版本混装或覆盖解压。可检查以下路径。

   UoC2_ZH_Proofread\localization\chi\strings.yml
   UoC2-ZH-Enhanced\config\ui\sheets\unit.patch.yml
   UoC2-ZH-Enhanced\config\ui\sheets\objective.patch.yml
   UoC2-ZH-Enhanced\config\ui\sheets\score.patch.yml
   UoC2-ZH-Enhanced\assets\fonts\（五份字体）

4. 启动游戏，选择简体中文。建议开启“忽略系统 UI 缩放”，UI 设为 150%。在关卡里查看部队卡，使用左上角菜单切换“追踪目标”和“追踪分数”。

撤回和反馈

退出游戏，将 UoC2-ZH-Enhanced 整个移出 _packages 可同时撤回 D1 和 D2。保留基础包可继续使用精校译文。若只想使用 D1，移出新版后装回 v1.0.0。移出两包可恢复游戏自带中文。
本包不会随语言自动停用。切换语言、更新游戏或启用其他同类面板补丁前请先撤回。自定义剧本中的极长名称可能仍会越框。
反馈时请附关卡、对应名称、游戏 Build、UI 设置、窗口尺寸和已隐藏个人信息的截图。

字体和许可

五份字体源自 Noto Serif CJK SC Bold 和 Regular，保留原有版权声明。
https://github.com/notofonts/noto-cjk/tree/32a5844539f2e348ed36b44e990f9b06d7fb89fe
D1  UoC2D1Serif7 Bold
D2  UoC2D2Obj4 Bold、UoC2D2Bonus4 Bold、UoC2D2Info4 Regular、UoC2D2Score4 Bold
派生字体使用独立名称，修改涉及字形、整名缩放、标点、分行、字距、位置和 OpenType 上下文规则。保留实测资源的内部版本号。文件采用游戏查找所需的 .ttf 后缀，内部格式为 OpenType CID CFF。
字体及派生版适用 SIL Open Font License 1.1。分发时请保留版权声明和许可，字体禁止单独出售。完整条款见 OFL.txt。
