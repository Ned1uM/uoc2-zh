# Sol 接手指南

> 接手 Ned1uM/uoc2-zh。按两级 AGENTS.md 核对工作树，读本指南、REVIEW_PLAN.md 和 PROGRESS.md 开头。先看项目状态，只做用户本次要求的事。日常工作积累到工作稿，不自动发版、安装或启动游戏。

[仓库约定](../AGENTS.md)规定唯一目录、远端与权限。在仓库根目录运行：

```powershell
Set-Location -LiteralPath '.\UoC2-ZH'
python -B -X utf8 tools/project_status.py
```

[状态文件](../PROJECT_STATUS.json)给出稳定版、候选、阶段、暂停项、证据与下一步。只问状态时到此为止。候选累计范围不等于本轮新增复核数。历史报告与旧标签只按需查阅，不能触发任务。

## 按请求选择一条流程

**日常复核**　收到继续维护请求后，优先看已确认反馈，再运行 `python -B -X utf8 tools/review_risk.py --remaining`。按实时分布选一个有价值的同类组，结合 translation_status.json 和队列排除已派及已审。只读取必要上下文，按[审校与抽检规则](REVIEW_PLAN.md)执行。无需凑批次。未合并前不把回稿计为完成。

**实际问题**　登记[反馈](../FEEDBACK.md)，用 `python -B -X utf8 tools/review_risk.py --ids 5609 9906` 查询实际序号（替换示例）。对照原版、已安装版本和工作稿。只修确认的问题与必要联动。按[排版约定](../ROADMAP.md)暂缓原版遗留、图标重叠等事项。没有需要修改的内容就结束。

**版本交付**　只有存在实际译文差异并需要测试或交付时，按[维护流程](../MAINTENANCE.md)冻结范围并执行[发布检查](../RELEASE_CHECKLIST.md)。旧包用对应标签复验，不用新工作稿重制。实机和发布遵守用户授权。

## 日常收尾

1. 动笔前核实工作稿所依据的候选。首次合并未打包成果前，将状态的 stage 设为 planning，记录下一步。旧候选、完成组、范围、验收证据和指纹保持不变。它们描述已构建版本，不记录日常分片。
2. 仅分片变化时，在 UoC2-ZH 下用 `python -B -X utf8` 依次运行 `tools/merge.py` 和 `tools/check_queue.py --summary`。检查未完成项、预期改动范围及 reports/format.csv，涉及术语、界面、教程时追加[对应检查](README.md)。需要刷新离线对照页时运行 `tools/report.py`。异常即停，核实后再继续。不要运行 prepare.py、手改派生报表或用旧候选校验工作稿。
3. 复核结果看[进度](PROGRESS.md)和分片。报告必查、抽检、实际改译、存疑及证据，省略历史输出。验证后仅同步相关文件到私人 main，核对远端提交。日常不创建 ZIP 或标签，工具与文档维护不改阶段。
