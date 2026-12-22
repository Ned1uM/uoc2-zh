《统一指挥 II》部队标题增强 · D1 Alpha 1
Windows Steam Build 25892462  |  简体中文精校 v1.5.1 的可选附加包

这是首个试装版，已在隔离目录离线验证，尚未启动游戏实测。
只在简体中文环境试用。切换语言、升级游戏或调整其他界面 Mod 前请先退出游戏并移出本包。
它不能自动判断语言。启用期间切换为其他语言也会套用试验字体。

安装前
1. 确认游戏已使用简体中文，基础汉化 v1.5.1 可以单独正常运行。完全退出游戏。
2. 按 Win + R，粘贴 %LOCALAPPDATA%\.uoc2\_packages 后回车。
   应能看到 UoC2_ZH_Proofread 文件夹。若没有，请先核实基础汉化与当前 Windows 用户。
3. 若已存在同名试验包，先移到 _packages 之外。不要合并文件夹。
   暂停其他修改部队面板样式的 Mod，尤其是包含 unit.yml 或 unit.patch.yml 的包。

试装
将压缩包内完整的 UoC2-ZH-D1-Alpha1 文件夹放到上面的 _packages 目录。
它与 UoC2_ZH_Proofread 平级。正确放置后能直接看到以下两个文件。
  UoC2-ZH-D1-Alpha1\config\ui\sheets\unit.patch.yml
  UoC2-ZH-D1-Alpha1\assets\fonts\UoC2D1Alpha-Bold.ttf
请不要套两层同名目录、改动游戏安装目录、覆盖基础包或将字体安装到 Windows。

观察重点
・先查看普通部队，再查看长名称。可在瓦迪阿卡利特找第101“的里雅斯特”摩托化步兵师。
・对照 100% 和 150% UI 缩放，查看标题与人物、上边沿及副标题之间的空隙。
・留意密集汉字是否清楚、括号及番号是否完整，检查数字、其他界面和增援提示。
・上轮剩余的 54 个长标题中，39 个使用显示简称，15 个只调字距。基础译文保持原样。
  例如，第3装甲师（战斗群）（主力）显示为第3装甲师战斗群（主力）。
・本包覆盖得意黑源字体的 9,440 个码位，哈特内克战斗群单独使用略窄的字形。
・按完整字符串匹配。玩家自定义名、其他 Mod、新增标题、拆段绘制和其他缩放未获适配保证。
・若遇启动异常、方框、错字、重叠，或其他面板意外变化，请先撤回本包。
  反馈请附场景、部队名称、分辨率、UI 缩放、其他界面 Mod 和截图。

撤回
完全退出游戏，只把 UoC2-ZH-D1-Alpha1 整个文件夹移至 _packages 之外，再启动游戏。
保留 UoC2_ZH_Proofread。仅重命名或挪入 _packages 的另一个子目录可能仍被扫描。
撤回后应恢复基础汉化的字体与位置。若未恢复，请检查重复目录和其他界面 Mod。

字体来源
UoC2D1Alpha Bold 基于 atelierAnchor 的得意黑 Smiley Sans v2.0.1 修改。
原字体与修改后的字体均按 SIL Open Font License 1.1 提供，版权及完整条款见 OFL.txt。
https://github.com/atelier-anchor/smiley-sans/tree/v2.0.1
修改包括字形、进宽、名称、字符映射和完整标题的 OpenType 规则。这款字体针对本包排版设计。
项目 https://github.com/Ned1uM/uoc2-zh/tree/research/enhanced-dynamic-font
