# 执行端提示词 · D1

将下段交给执行端。[验收细则](TESTS.md)与[证据摘要](README.md)在同一目录。

~~~text
仓库 https://github.com/Ned1uM/uoc2-zh
分支 research/enhanced-dynamic-font
目录 UoC2-ZH/reports/dynamic-font-feasibility/stage2/

请只验证 D1 的首个问题，即独立资源包能否为部队标题单独加载自定义字体。阅读 README.md 和 TESTS.md，先运行 verify_evidence.py 及 g2_fit.py --test-only，核对游戏 Build 和基础包指纹。

上一轮已在 SDL_ttf 离线验证 calt。请优先追踪真实字体族解析与包路径，验证加入前、加入后、撤回时的有效文件及控件范围。不要用固定路径替代游戏实际的资源选择。若必须覆盖共享字体，停在受阻报告。若标题可以独立选中字体，再按 TESTS.md 的顺序验证混排、切换和可读性。需实机许可的步骤未获授权时标为未测。

报告须分清静态缩字、上下文窄字形与按空间动态字号，给出关键证据、失败条件、卸载结果和一个下一步建议。本轮不处理目标栏、方面军、正文或全库，不更改基础包、游戏核心与 main，不发布。
~~~
