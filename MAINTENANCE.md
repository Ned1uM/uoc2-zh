# 技术维护

日常复核或反馈走 [Sol 指南](UoC2-ZH/SOL_HANDOFF.md)。以下命令从 UoC2-ZH 执行，使用 Python 3.14 和同仓库 UoC2-phase1/vendor。

## 状态维护与复用

[发展路线图](ROADMAP.md)用于安排优先顺序。选定方向或登记反馈不改变阶段。稳定版状态下，candidate 字段指向原样晋升的来源候选，不能据此推断下一版已开工。

[PROJECT_STATUS.json](PROJECT_STATUS.json) 记录当前阶段。scope、evidence 相对 UoC2-ZH/reports。安装依据为实测报告与安装指纹，不能仅凭目录或主菜单判断版本。

| 阶段 | 操作 |
|---|---|
| planning | 按[集中合并规则](UoC2-ZH/REVIEW_PLAN.md#集中合并)更新工作稿。常规复核按累计节点合并。全量完成后的授权旧项改译按冻结范围用 `--corrections`，复核计数不变。保留最近候选及其原始基线，历史验收用对应标签复查。 |
| building | 用户要求交付且与上一交付包有实际文字变化后，使用新候选号，冻结相对稳定版的累计范围，核对上个候选未丢失的改译与有意回退。 |
| awaiting_game_test | 离线通过后登记实际完成组和证据，candidate_game_tested 为 false。等待实测不妨碍获准后回到 planning。 |
| game_tested | 实机通过后登记证据并把 candidate_game_tested 设为 true。记录受测 Build、版本组合和未测项目，保留原始制品。 |
| stable | 获准转正时，逐字节沿用已测 ZIP、改动表及待校对表。正式版清单记录来源候选、原稳定基线和实测证据。保留原候选清单、范围和标签。 |

日常验收分片不切换阶段。未合并的复核或旧项修正会阻止新构建。紧急加载故障或关键操作误导若需提前交付，单独报请授权，从干净的已交付标签隔离处理，不夹带积压分片。

新范围按[示例](UoC2-ZH/reports/v1.5.2-rc.1-scope.json)填写 version、base_tag、build 与互斥分组，覆盖累计差异和关联键。仅修正旧项时，另按复核规则冻结 edits_sha256。录入经确认的文件名与小写 SHA-256 至 scope、scope_sha256，不得为绕过失败自动扩围。旧制品固定，非 planning 阶段当前候选只读验证用 `python -B -X utf8 tools/build_candidate.py --verify`。仅 building 阶段按[清单](RELEASE_CHECKLIST.md)执行构建。

## 改译时的长度检查

每次获准改译时，比较新旧译文和官方中文的最长行、断行以及动态参数展开后的长度。优先查看窄栏和共享同一行的图标、奖励、时限或计数。若可能新增或加重遮挡，在本次复核记录中注明键、显示位置和待验证条件。缺少实际布局数据时保留疑点，不凭字数判定溢出。

[全量文本长度排查](ROADMAP.md#全量文本长度排查计划)安排在 v1.6.0。日常检查不触发全库扫描、工具开发或游戏启动。

## 官方更新

完整 strings.yml 可能遮盖新增的官方中文。Build 变化或源哈希不符时暂停沿用兼容性结论。保留旧快照和标签，获准后运行 `python -B -X utf8 tools/delta.py`，核对 reports/delta.jsonl、requeue.jsonl 和扫描错误。

| 差异 | 处理 |
|---|---|
| 键、来源、类型、英中原文均未变 | 迁移对应译文与审核依据 |
| 新增或原文变化 | 补译或复核变化部分，连同变量、复数和相关目标检查 |
| 移除、改名、类型或来源变化 | 人工确认映射，排除废弃键与重复注册，禁止按旧序号直接覆盖 |

同一 Build、键集与键型方可沿用现有验证。官方变化时先迁移冻结资料、数量、映射和定向样例，不能关断言或强套旧序号。历史 build_v1.py、verify_v1.py 仅在匹配首版的标签中使用。

## 升级与回退

仅获准后操作。退出游戏，按[安装说明](README.md)核对目录，检查所有 Steam 库工坊、本地其他中文包及同路径补丁。工坊可能优先。不可删除用户剧本、擅自退订或覆盖未知内容。相同指纹无需重装。升级先将本项目旧包完整备份到加载目录外。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml"
```

比对目标 manifest.json 的 yaml_sha256。获准启动后，查 %LOCALAPPDATA%\.uoc2\log.txt 本次启动段的包顺序和 YAML、缺键、重复 ID 等异常。结合改动表检查新旧版本差异、条件、动态数字、教程与排版。日志证实加载及已进入的场景，具体显示以用户观察或截图为据。原版已知缺键按验收报告区分。

基础包和 D1 增强包分别核对指纹、兼容性和撤回结果。联装实测记录具体组合，单装和另一组合的显示须另查。

撤回时退出游戏，将目标包移出加载目录。仅撤回 D1 时保留基础包；回退基础包时确认 Build 兼容后恢复原备份，否则保留游戏自带中文。记录已验证的安装或撤回范围。
