# 版本验收与GitHub 同步

仅在交付版本时使用。记录通过、失败、未测或不适用及依据。普通工作稿、工具或文档维护不打包、不打标签。

## 构建前

- [ ] 确认用户授权、范围、目标版本与适配游戏 Build。检查远端、工作树、旧标签及备份。目标版本不得已存在。
- [ ] 对照上个稳定版与目标清单，解释所有新增、删除、迁移和暂定译文。兼容性变化按[维护流程](MAINTENANCE.md)处理。

## 包与验收

在 UoC2-ZH 依次执行，某步失败先查因。复用同一输入和工具版本已通过的结果；发布验收覆盖全部项目。工具变更另跑 `python -B -X utf8 tools/test_maintenance.py`。

```powershell
foreach ($script in 'check_queue','preflight','check_terms','check_interface','check_tutorial') {
    $options = @()
    if ($script -eq 'check_queue') { $options = @('--summary') }
    python -B -X utf8 "tools/$script.py" @options
    if ($LASTEXITCODE -ne 0) { throw "$script 失败" }
    if ($script -eq 'check_terms' -and (Import-Csv -LiteralPath 'reports/terms.csv')) { throw '先核对术语差异' }
}
```

[状态](PROJECT_STATUS.json)为 building 且确需新包时执行 `python -B -X utf8 tools/build_candidate.py <候选号> --base <稳定版>`，先替换尖括号参数。已验证暂存内容再改名，不重复构建。随后 `python -B -X utf8 tools/check_scenario_refs.py <候选号>` 只读核查跨模块引用。仅需生成新验收报告时才用 --report，注意同版本不同候选共用报告名，勿覆盖历史证据。

- [ ] 核对已批准范围、指纹、序号到键的映射及累计差异，检查跨模块目标名称和参数。工具变更先跑 test_maintenance.py。保留原制品和工作数据指纹。

- [ ] 核对源指纹、分片唯一性、未完成任务、术语、控制符、变量、复数键型、换行及教程引用。全量回读 ZIP 内的 YAML，核对每个键与定稿。空缺、加载失败和已知关键操作误导阻止发布。
- [ ] 保证 ZIP 只有 UoC2_ZH_Proofread/localization/chi/strings.yml。独立保存 ZIP、SHA-256、来源、待校对表、统计和测试记录。确认旧制品未变化。
- [ ] 仅交付到指定的公开 GitHub 仓库，提交前核查截图、日志及路径是否已脱敏，不另存本地副本、不安装、不启动游戏。无实测证据时保留候选状态并标记未测。仅用户另行授权本机测试时检查实际加载、菜单对照、改动场景、动态数值、排版与回退。记录未测部分。若直接沿用已测包，比较 ZIP 和 YAML 指纹，关联原证据，不重复安装。
- [ ] 同步 PROJECT_STATUS.json 和相关验收报告。更新 VERSION 及 CHANGELOG 中对应版本索引；稳定版发布时才更新主页下载入口，路线图或操作变化时才改相应指南。核对反馈状态、相对链接和中文编码。

## Git 交付

- [ ] 只暂存相关文件，检查差异、空白及意外包含的本机资料。提交后对该提交创建附注标签。同步指定 origin 的 main 和该标签，禁止强推或移动已有标签。另行创建 GitHub Release、对外发布或上传至其他渠道须单独授权。
- [ ] 用 git ls-remote 比较远端 main 和附注标签解引用后的提交，检查工作树干净。提供对应版本包、验收证据和提交的 GitHub 链接，列出未验证事项后结束。出现分歧时停止覆盖，先核实差异。
