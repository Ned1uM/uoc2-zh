# 执行端提示词 · D1

[D1-A 至 D1-C 离线验证](d1-isolation-report.md)已完成。以下为后续研究建议，等待授权。

~~~text
仓库 https://github.com/Ned1uM/uoc2-zh
分支 research/enhanced-dynamic-font
目录 UoC2-ZH/reports/dynamic-font-feasibility/stage2/

阅读 d1-isolation-report.md、TESTS.md 和 d1_isolation.py。复用已有三阶段对照。只调查受支持的资源配置能否将标题字体选择限定到简中，记录实际消费该设置的函数、语言切换和包优先级。不要假定字体能自行识别游戏语言。

若有可验证入口，比较 chi、eng、jpn、kor、rus 的基线、启用与撤回结果。简中标题以外的字体选择应保持原状。区分重建配置、保留旧样式及重启后冷缓存，明确哪些结果来自离线模拟。如果没有找到资源层入口，记录限制并停止，不能悄悄放宽隔离要求。

参照 G7-review.md 的 T01、T08 离线判据，G5-review.md 仅供选型。暂不制作完整字库，不安装、不启动游戏、不改共享字体、游戏核心、基础包或 main，不发布。
~~~
