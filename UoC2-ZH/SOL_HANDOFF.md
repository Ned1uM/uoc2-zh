# GPT-6.2 Sol 接手指南 · 统一指挥 II 简中 Mod 首版

## 可复制到新对话

> 接手 UoC2-ZH。读工作区和项目 AGENTS.md、REVIEW_PLAN.md 开头、PROGRESS.md 汇总及本指南。先运行 tools/verify_v1.py 核对现有候选。以游戏内可用为首版目标，疑难译文随包暂用，清单留待以后。暂停四批、D04 和全面精校。按本次明确授权决定能否安装、启动、测试和撤回，文档本身不授予权限。只报告实际验证结果。

## 1　先定位当前候选

在工作区根目录打开 PowerShell，执行以下命令，后文均在 UoC2-ZH 运行。使用本机 Python 3.14 和相邻 UoC2-phase1/vendor，不运行 prepare.py 重建任务。

```powershell
Set-Location -LiteralPath '.\UoC2-ZH'
python -B -X utf8 tools/verify_v1.py
```

工具只读。它检查 Steam Build 25892462、冻结英中文件、状态指纹、清单、压缩包路径及校验值，逐条回读 YAML。另列本机用户包和当前 Steam 库工坊的潜在冲突，需人工看输出。当前候选见 [README](README.md)。16,805 条英文对应译文，36 条中文独有形式，6,258 条与原译不同，474 条暂定已计入。复核率不是完成条件。

- 通过且没有新修订，直接进第 3 节。仅要求说明或准备时，到离线核验为止。
- 找不到当前指纹的包，先确认是否有尚未合并的修订，再按第 2 节构建。包哈希不符先保留异常副本查因，不要安装。
- 游戏源或 Build 变化，停止使用旧包。运行 tools/delta.py，按 [README](README.md) 的增量流程核对路径、键、键型及原文，更新基线和构建工具中的版本与数量断言后再验证。不得直接关闭断言、套用旧序号或仅改版本号。

## 2　如何制作与修复

游戏按相对路径加载语言文件。沿用完整的 localization/chi/strings.yml 覆盖原中文，保留复数键型、格式变量、控制符和换行。无需逐个 DLC 制作。依据见 [第一阶段调查第 2 节](../UoC2-phase1/README.md)。相同路径的高优先级文件或补丁可能影响结果。

修订时按键和序号定位 batches、reviews 中的生效记录，保留依据和唯一性。不直接编辑 ZIP、translation_status.json 或报表。疑难有可用候选就保留存疑状态和原因，不在正文加问号标记。仅当分片变更时，先依次运行 tools/merge.py、tools/report.py，均用 python -B -X utf8。已冻结的样本和游戏本体只读。

```powershell
foreach ($script in 'check_queue','preflight','check_terms','check_interface','check_tutorial','build_v1','verify_v1') {
    $options = @()
    if ($script -eq 'check_queue') { $options = @('--summary') }
    python -B -X utf8 "tools/$script.py" @options
    if ($LASTEXITCODE -ne 0) { throw "$script 失败" }
    if ($script -eq 'check_terms' -and (Import-Csv -LiteralPath 'reports/terms.csv')) { throw '先核对术语差异' }
}
```

队列若有未完成项先核实是否影响包，已转交且有暂定译文可随包。preflight 仅试写内存，package_created 为 false 属正常。build_v1.py 将完整 YAML 压缩至 release/v1-rc-状态哈希前10位，旁放 manifest.json 与后续版本待校对.csv。相同状态重建会覆盖该目录同名产物，已有合格包不要重复构建。新候选更新 README 链接。只把 ZIP 作为安装文件。

## 3　安装与启用（仅获准后）

1. 确认游戏已退出。重跑 verify_v1.py。检查其他 Steam 库、新订阅和最新日志中列出的外部包。工坊可能先于本地加载，注意 strings.yml、strings.patch.yml 及其他定义相同键的文件。不要擅自退订、删除或改名其他包。若目标已存在且完全一致，跳过安装。若有其他内容或冲突，先报告具体路径并确认处置。
2. 打开 ZIP，将里面唯一的 UoC2_ZH_Proofread 文件夹完整复制到 %LOCALAPPDATA%\.uoc2\_packages。只创建本包，拒绝覆盖。不要复制 ZIP 本身、额外套版本目录、把 chi 直接放在 _packages 下或替换 Steam 本体。
3. 用以下只读命令核对已安装文件，输出须与本次 manifest.json 的 yaml_sha256 一致。再跑 verify_v1.py 应显示“本包”。

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath "$env:LOCALAPPDATA\.uoc2\_packages\UoC2_ZH_Proofread\localization\chi\strings.yml"
```

4. 获准启动后从 Steam 正常启动游戏，使用简体中文。本机上次核对 settings.yml 为 language: chi，无需直接编辑。游戏按包目录加载，是否生效以下面实测为准。不要修改存档或覆盖已有进度。

## 4　验收、排错和撤回

- 记录启动时间。检查 %LOCALAPPDATA%\.uoc2\log.txt 本次启动段中是否列出 UoC2_ZH_Proofread，有无 YAML、重复 ID、缺键、格式错误。旧日志出现过工坊 3742542328，不能据此认定当前启用。仅看到目录也不能证明译文胜出。
- 在编辑器入口与独立剧本菜单实看两项。id_scenario_editor 从“场景编辑器”变为“剧本编辑器”，id_new_standalone 从“独立场景”变为“独立剧本”。另可核对 id_opponent_hotseat 从“热座”变为“同机轮流对战”。若基线更新，先用当前状态重新选对照。
- 在允许的测试范围内检查教程按钮与文字一致、目标回合和数字、复数或动态参数、历史长段落换行。关注 ERR、原样显示的花括号、截断、崩溃。若需改动存档或用户设置，先取得相应许可。无法观察的项目写未验证。
- 未生效先查语言、目录嵌套、安装哈希、工坊优先级及日志。加载失败先恢复原环境，修复源分片再构建。禁止修改游戏程序。
- 卸载或获准做回退测试时，退出游戏，核实路径、文件清单和指纹，只将本次新增的独立包移到工作区内未占用的备份目录，不能在 _packages 内改名充当停用。重新启动确认原译恢复。按用户要求决定是否重新装回。
- 在工作区 reports 下记录测试时间、Build、ZIP 指纹、冲突情况、菜单实际文字、教程和排版结果、回退情况、最终安装状态。区分离线通过、游戏内加载通过和未测项。安装、启动、对外发布分别遵循用户授权，不上传源文件。
