# GPT-6.2 Sol 接手指南 · 统一指挥 II 简中 Mod 稳定版维护

## 0　唯一维护工作树

用户已指定本地 Git 仓库作为唯一维护位置。

- 本机路径为 `C:\Users\NediuM\Desktop\新建文件夹 (2)\uoc2-zh-repo`。
- 远端为 [Ned1uM/uoc2-zh](https://github.com/Ned1uM/uoc2-zh)，可见性 Private，默认分支 `main`。
- 仓库内 `UoC2-ZH` 与 `UoC2-phase1` 相邻。上一级原有两个同名目录仅为归档，不再审校、构建或互相复制。

先进入仓库根目录，核对 Git 工作树、远端及本地状态，再读取 [仓库约定](../AGENTS.md)。联网维护时先获取远端状态，工作树干净且仅落后时快进；发现未提交改动或分支分歧先保留并核实。完成本轮经验证的维护后，提交相关文件并同步到同一私人远端，确认远端提交。只询问状态或讨论计划不触发修改。

```powershell
Set-Location -LiteralPath 'C:\Users\NediuM\Desktop\新建文件夹 (2)\uoc2-zh-repo'
git rev-parse --show-toplevel
git remote get-url origin
git status --short --branch
```

## 当前决策与交接提示词

> 接手私人仓库 Ned1uM/uoc2-zh。核对工作树和远端，读两级 AGENTS.md、PROJECT_STATUS.json、UoC2-ZH/REVIEW_PLAN.md 与 PROGRESS.md 开头，以及本指南。先执行 project_status.py。仅按本次授权做事，状态文件和旧计划不授予权限。v1.1.0 是稳定版，v1.4.0-rc.1 承接前候选修订，已完成剩余历史说明、跨模块地名和本体/DLC目标引用的离线验收。用户要求暂缓实机，禁止未经授权安装或启动。维护结束核验差异，只把授权改动同步到同一私人仓库。

[项目状态](../PROJECT_STATUS.json)集中记录版本、Build、阶段、已完成组、冻结范围与下一步。v1.4.0 的[冻结范围](reports/v1.4.0-scope.json)以 v1.1.0 为稳定基线，记录继承 v1.3.0 的63条改译及本轮191条复核范围，候选验收细节和原版目标引用问题见[本轮报告](reports/v1.4.0-acceptance.md)及[模块覆盖](reports/v1.4.0-module-coverage.csv)，当前稳定版游戏加载看[正式版验收](reports/v1.1.0-acceptance.md)，版本规则看 [VERSION](../VERSION.md)。有冲突先查清单、标签和实际指纹，禁止改状态绕过失败。状态查询只读，不重跑整套发布检查。

## 后续维护目标与工作节奏

遵循[仓库约定](../AGENTS.md#后续维护的主要目标)。收到继续推进请求时，先处理已确认的问题，再从剩余词条中选择必要分组复核。已复核记录、术语和本机证据按需复用；普通短标签或句子走现有单子代理分级方案，主代理负责语义风险及关联问题。每次只记录实际完成的分片、修改、存疑和必要检查。日常累计结果同步私人仓库，无须每批构建新 Mod；需要实际测试或交付、并具有实际译文差异时才新建候选版本。已有工具足以完成操作时直接使用，不开发重叠工具。工作稿与已构建候选分开维护的阶段处理见[维护流程](../MAINTENANCE.md#状态维护与复用)。

## 1　按需调用工具

在仓库根目录执行 `Set-Location -LiteralPath '.\UoC2-ZH'`。以下均用本机 Python 3.14、相邻 UoC2-phase1/vendor。不要启动 prepare.py 重建冻结任务。命令按需选择，无需全部执行。

| 目的 | 只读命令 |
|---|---|
| 续接和确认边界 | `python -B -X utf8 tools/project_status.py` |
| 单条反馈或关联项 | `python -B -X utf8 tools/review_risk.py --ids 5609 9906`（替换示例序号） |
| 全局风险分布，仅在规划需要时 | `python -B -X utf8 tools/review_risk.py` |
| 复核队列对账 | `python -B -X utf8 tools/check_queue.py --summary` |
| 候选交付、安装前或校验输入变化 | `python -B -X utf8 tools/build_candidate.py --verify` |
| 工具变更后运行回归测试 | `python -B -X utf8 tools/test_maintenance.py` |
| 候选跨模块目标引用回归（只读） | `python -B -X utf8 tools/check_scenario_refs.py v1.4.0-rc.1` |

**排版约定**　先看[排版反馈台账](../FEEDBACK.md)和[分场景翻译计划](../ROADMAP.md)。官方中文已有且未加重的问题先不改，归因不明也暂缓。“堡垒”在 150% 和 100% 下均重叠。此类文字与图标重叠只留记录，不再主动排查、要求用户复测或修改。波波夫司令部标题也暂不改动。获准处理长地名时只考虑独立目标栏短名，地图、简报及历史文本保留全称。不要自行停用 Mod 做对照，也不要因此重制候选。

**反馈路径**　按[台账](../FEEDBACK.md)核实版本、场景、键和复现证据。只处理获准问题及必要关联。P4 默认跳过，指定序号可重新查看风险。行宽、数字和专名提示不代表错译。确认无新问题就结束。筛选器不创建任务、修改译文或认定合格。

**计划精校路径**　获准后才按[分级验收](REVIEW_PLAN.md#分级验收与额度控制)选任务。复杂机制、战术长文和小规模问题由 Sol 直审。短标签或普通句子符合条件才用 Luna Low 或 Medium；疑难按证据需要交 Terra Medium。最多一名子代理。只传本批英中、候选、术语和必要语境，回传异常与依据。不得为凑数量扩批。

**抽检**　仅在同类小样达标后，对已交回且未合并的低风险任务使用。把实际任务号、试审报告定位、比例和各模板原样保留序号保存到 reports 下独立 JSON，示例如下。

```json
{"task":"EXAMPLE","pilot_passed":true,"evidence":"实际报告与段落","percent":10,"groups":{"同语境按钮":[101,102]}}
```

运行 `python -B -X utf8 tools/review_risk.py --sample reports/实际抽检计划.json`。人工核对试审证据、模板和风险，工具核对任务输入、回稿、原样保留与序号，任何遗漏在组外的记录均必查。改译或存疑混入抽检组会报错。抽中一处实质错误则全查同组，严重或重复错误全查整批。将样本与结论记在本次报告。

**交付**　候选复验一次覆盖源文件与 Build、冻结范围、稳定包、当前状态、ZIP/YAML、随包表和定向回归。通过后不要为生成摘要再跑同一检查。程序输出只保留计数、异常及报告路径。离线通过不等于实机通过。仅在独立的首版标签工作树用 verify_v1.py --stable 验首版。当前 main 可按需使用 `build_candidate.py v1.4.0-rc.1 --base v1.1.0 --verify` 复验候选；旧版本用对应标签工作树验证。正式包指纹和当前安装见正式版验收。

## 2　获准修复后的操作（候选已构建，按后续问题执行）

游戏按相对路径加载语言文件。沿用完整的 localization/chi/strings.yml 覆盖原中文，保留复数键型、格式变量、控制符和换行。无需逐个 DLC 制作。依据见 [第一阶段调查第 2 节](../UoC2-phase1/README.md)。相同路径的高优先级文件或补丁可能影响结果。

修订时按键和序号定位 batches、reviews 中的生效记录，保留依据和唯一性。不直接编辑 ZIP、translation_status.json 或报表。疑难有可用候选就保留存疑状态和原因，不在正文加问号标记。仅当分片变更时，先依次运行 tools/merge.py、tools/report.py，均用 python -B -X utf8。已冻结的样本和游戏本体只读。

```powershell
foreach ($script in 'check_queue','preflight','check_terms','check_interface','check_tutorial') {
    $options = @()
    if ($script -eq 'check_queue') { $options = @('--summary') }
    python -B -X utf8 "tools/$script.py" @options
    if ($LASTEXITCODE -ne 0) { throw "$script 失败" }
    if ($script -eq 'check_terms' -and (Import-Csv -LiteralPath 'reports/terms.csv')) { throw '先核对术语差异' }
}
```

队列未完成项需核实，已转交且有暂定译文可保留。正式交付按[发布清单](../RELEASE_CHECKLIST.md)全量检查。只有获准制作新候选时，按[维护流程](../MAINTENANCE.md)准备状态和范围。现有候选目录和标签固定不动，首版工具不用于新包。

## 3　安装与启用（仅获准后）

1. 确认游戏已退出。依本次目标版本的清单和对应验证命令核对制品。检查其他 Steam 库、新订阅和最新日志中列出的外部包。工坊可能先于本地加载，注意 strings.yml、strings.patch.yml 及其他定义相同键的文件。不要擅自退订、删除或改名其他包。若目标已存在且完全一致，跳过安装。获准升级时按[维护流程](../MAINTENANCE.md)将旧独立包备份到加载目录之外，再安装新包；若遇其他内容或冲突，先报告具体路径并确认处置。
2. 打开 ZIP，将里面唯一的 UoC2_ZH_Proofread 文件夹完整复制到 %LOCALAPPDATA%\.uoc2\_packages。只创建本包，拒绝覆盖。不要复制 ZIP 本身、额外套版本目录、把 chi 直接放在 _packages 下或替换 Steam 本体。
3. 用以下只读命令核对已安装文件，输出须与本次 manifest.json 的 yaml_sha256 一致。按本次目标核对指纹；旧版与新候选共用相同目录，不能只看包名或共用菜单。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml"
```

4. 获准启动后从 Steam 正常启动游戏，使用简体中文。本机上次核对 settings.yml 为 language: chi，无需直接编辑。游戏按包目录加载，是否生效以下面实测为准。不要修改存档或覆盖已有进度。

## 4　验收、排错和撤回

- 记录启动时间。检查 %LOCALAPPDATA%\.uoc2\log.txt 本次启动段中是否列出 UoC2_ZH_Proofread，有无 YAML、重复 ID、缺键、格式错误。旧日志出现过工坊 3742542328，不能据此认定当前启用。仅看到目录也不能证明译文胜出。
- 在编辑器入口与独立剧本菜单实看两项。id_scenario_editor 从“场景编辑器”变为“剧本编辑器”，id_new_standalone 从“独立场景”变为“独立剧本”。另可核对 id_opponent_hotseat 从“热座”变为“同机轮流对战”。这些只区分原版与汉化。区分候选与稳定版还要查安装指纹，并按随包差异表核对实际变化，如战损、回合条件和战斗面板。
- 在允许的测试范围内检查教程按钮与文字一致、目标回合和数字、复数或动态参数、历史长段落换行。关注 ERR、原样显示的花括号、截断、崩溃。若需改动存档或用户设置，先取得相应许可。无法观察的项目写未验证。
- 未生效先查语言、目录嵌套、安装哈希、工坊优先级及日志。加载失败先恢复原环境，修复源分片再构建。禁止修改游戏程序。
- 卸载或获准做回退测试时，退出游戏，核实路径、文件清单和指纹，只将本次新增的独立包移到工作区内未占用的备份目录，不能在 _packages 内改名充当停用。重新启动确认原译恢复。按用户要求决定是否重新装回。
- 在仓库内 UoC2-ZH/reports 下记录测试时间、Build、ZIP 指纹、冲突情况、菜单实际文字、教程和排版结果、回退情况、最终安装状态。区分离线通过、游戏内加载通过和未测项。按第 0 节同步私人仓库；安装、启动、对外发布及其他上传分别遵循用户授权。
