# 版本验收与 GitHub 同步

适用于基础汉化版本交付。D1 增强包按其独立验收记录交付。记录通过、失败、未测或不适用及依据。工作稿、工具或文档维护不打包、不打标签。

## 构建前

- [ ] 确认用户授权、范围、目标版本与适配游戏 Build。检查远端、工作树、旧标签及备份。目标版本不得已存在。
- [ ] 对照上个稳定版与目标清单，解释所有新增、删除、迁移和暂定译文。兼容性变化按[维护流程](MAINTENANCE.md)处理。
- [ ] 对照[使用位置](UoC2-ZH/reports/localization-trace/)确认共用键、动态参数与最后显示的文字。索引输入有变化时按其说明复验。只记录实际测试过的场景。
- [ ] 如含原版补缺，单列许可键、来源、触发位置、双语缺键及撤回条件。当前 `merge.py --corrections` 只处理旧序号，`build_candidate.py` 要求键集一致。发布补缺前须先支持并测试明确的新增清单，拒绝清单外增删，保留历史版本验证。

## 包与验收

在 UoC2-ZH 执行。check_queue.py 只读，下列其余检查会写报表。需要更新验收证据时再运行写入项，可复用相同输入和工具版本的既有证据。某步失败先查因。工具变更另跑 `python -B -X utf8 tools/test_maintenance.py`。

```powershell
foreach ($script in 'check_queue','preflight','check_terms','check_interface','check_tutorial') {
    $options = @()
    if ($script -eq 'check_queue') { $options = @('--complete', '--summary') }
    python -B -X utf8 "tools/$script.py" @options
    if ($LASTEXITCODE -ne 0) { throw "$script 失败" }
    if ($script -eq 'check_terms' -and (Import-Csv -LiteralPath 'reports/terms.csv')) { throw '先核对术语差异' }
}
```

[状态](PROJECT_STATUS.json)为 building 且确需新包时执行 `python -B -X utf8 tools/build_candidate.py <候选号> --base <稳定版>`，先替换尖括号参数。暂存内容验证通过后由构建器改名。已有候选用 `python -B -X utf8 tools/build_candidate.py --verify`。随后 `python -B -X utf8 tools/check_scenario_refs.py <候选号>` 只读核查本体及 DLC 关卡目标和跨模块引用。`check_tutorial.py` 核查教程。`--report` 会写报告，同版本不同候选共用报告名，生成前检查是否会覆盖旧证据。

- [ ] 核对已批准范围、指纹、序号到键的映射及累计差异，检查跨模块目标名称和参数。保留原制品和工作数据指纹。
- [ ] 核对源指纹、分片唯一性、未完成任务、术语、控制符、变量、复数键型、换行及教程引用。全量回读 ZIP 内的 YAML，核对每个键与定稿。空缺、加载失败和已知关键操作误导阻止发布。
- [ ] 确认 ZIP 只有 UoC2_ZH_Proofread/localization/chi/strings.yml。记录 ZIP、词典、改动表和待校对表的指纹，以及来源和测试证据。获准转正时将已测候选的 ZIP 与两份 CSV 原样纳入正式版目录，核对各自指纹，另建正式清单与验收记录。保留原候选清单、范围和标签。
- [ ] 仅向指定 GitHub 仓库交付，核查截图、日志与路径已脱敏。安装、启动、回退等本机操作另需授权。已装词典与受测包指纹一致时无需重装。无实测证据时保留候选状态。
- [ ] 记录 Build、加载顺序、版本组合、菜单、改动场景与动态数值。排版按[统一基准](ROADMAP.md#界面适配与实测)检查，记下窗口尺寸、忽略系统 UI 缩放开关与 150% 实测范围。其他比例的离线数据单列，不要求切档补测。
- [ ] 区分基础包单装、D1 联装与撤回证据。涉及增援时，单列最终画面、裁切与点击区的观察结果。未覆盖的项目如实标注。
- [ ] 同步 PROJECT_STATUS.json 和相关验收报告。更新 VERSION 及 CHANGELOG 中对应版本索引；稳定版发布时才更新主页下载入口，路线图或操作变化时才改相应指南。核对反馈状态、相对链接和中文编码。

## Git 交付

- [ ] 只暂存相关文件，检查差异、空白及意外包含的本机资料。提交后对该提交创建附注标签。同步指定 origin 的 main 和该标签，禁止强推或移动已有标签。另行创建 GitHub Release、对外发布或上传至其他渠道须单独授权。
- [ ] 用 git ls-remote 比较远端 main 和附注标签解引用后的提交，核对本次提交范围及既有本地改动是否原样保留。提供对应版本包、验收证据和提交的 GitHub 链接，列出未验证事项后结束。出现分歧时停止覆盖，先核实差异。
