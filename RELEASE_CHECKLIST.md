# 版本验收与 GitHub 同步

基础包和增强包独立编号、配套发布，分别验收及撤回。用[版本规则](VERSION.md#版本规则)核对标签和配套范围。按实际情况注明通过、失败、未测或不适用。文档及工具维护不打包、不打标签。

## 构建前

- [ ] 确认用户授权、范围、目标版本与适配游戏 Build。检查远端、工作树、旧标签及备份。目标版本不得已存在。
- [ ] 对照上个稳定版与目标清单，解释所有新增、删除、迁移和暂定译文。兼容性变化按[维护流程](MAINTENANCE.md)处理。
- [ ] 对照[使用位置](UoC2-ZH/reports/localization-trace/)确认共用键、动态参数与最后显示的文字。索引输入有变化时按其说明复验。只记录实际测试过的场景。
- [ ] 如含原版补缺，单列许可键、来源、触发位置、双语缺键及撤回条件。按[许可机制](MAINTENANCE.md#按清单加入缺键)检查稳定版、官方双语键和独立清单。补缺不占用旧序号。执行 `tools/check_release_153.py` 核对 v1.5.3-rc.1。

## 基础包构建与验收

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

## 增强包与配套验收

- [ ] 按[兼容性检查](MAINTENANCE.md#两包配套与兼容性)核对基础版本、受测词典 SHA-256、增强包版本和所含专项。部队名、兵种或配对关系有变时必须复验 D1。单独改动正文或增强资源时，说明复用或重建依据。未验组合不得标为兼容。
- [ ] 同批交付的两个新包在清单中互记版本、标签和 ZIP SHA-256。沿用旧包时在新清单中引用它，保留旧清单。主页并列提供两包的固定标签下载入口，明确正式或候选状态、升级旧目录的方法和撤回范围。
- [ ] 从实际 ZIP 读取词典、字体、面板补丁、说明和许可。按所含专项选择[正式 D1 验收](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.0.0/UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)或[D1 与 D2 候选验收](https://github.com/Ned1uM/uoc2-zh/blob/enhanced-v1.1.0-rc.1/UoC2-ZH/reports/dynamic-font-feasibility/rc11/README.md)。新词典、字体或游戏 Build 有变化时重新生成对应证据。
- [ ] 每次增强包发版只交付一个资源包。回读 ZIP 的目录、字体、授权、中文样式、面板补丁及成员指纹，按实有内容检查。不得夹带基础词典、程序、存档或其他专项的未验资源。
- [ ] D1 将字形覆盖、整名触发、字号与实际绘制分开核对。按定稿检查已知名称和兵种配对、普通名称外观、同高度单行、极长名双行、模型和徽章边界。无规则的标题核对默认显示。关注裁切、缺字及副标题遮挡。
- [ ] D2 复查页眉、目标、回合期限、计分、完成划线与地图图例。区分 Alpha 4 原型实测和 v1.1.0-rc.1 实际 ZIP 的离线验收，候选实机仍待恢复。
- [ ] 纳入 D3 或改动共享粗体时，按[共享字体回归表](https://github.com/Ned1uM/uoc2-zh/blob/D1/enhanced-dynamic-font/DEVELOPMENT.md#回归与验收)检查 D2、D3，回归 D1。复核共享文件及回退后的指纹。D3 尚未纳入 v1.1.0-rc.1，单独记录研究结果。

## 实测与转正

- [ ] 仅向指定 GitHub 仓库交付，核查截图、日志与路径已脱敏。安装、启动、回退等本机操作另需授权。已装词典与受测包指纹一致时无需重装。无实测证据时保留候选状态。
- [ ] 记录 Build、加载顺序、版本组合、菜单、改动场景与动态数值。排版按[统一基准](ROADMAP.md#界面适配与实测)检查，记下窗口尺寸、忽略系统 UI 缩放开关与 150% 实测范围。其他比例的离线数据单列，不要求切档补测。
- [ ] 同一场景分别记录基础包单装、联装及只撤回增强包后的实际画面，确认基础译文和原版布局恢复到单装结果。部队与司令部增援分别核对最终显示、边缘裁切、徽章和点击区。未覆盖项目照实列明。
- [ ] 两包分别取得转正授权。获准后保留通过实测的内容及指纹，另建正式清单和验收记录。某一包通过不自动改变另一包的状态。
- [ ] 各自同步状态和验收报告。维护 VERSION、CHANGELOG 及[主页兼容表](README.md#版本兼容表)，明确正式、候选、试装及未测范围。下载入口指向已授权交付的制品，核对反馈状态、链接和中文编码。

## Git 交付

- [ ] 只暂存相关文件，核查差异、空白、脱敏及已有本地修改。基础包在 `main`，增强包在 `D1/enhanced-dynamic-font`。跨分支只同步获准的文档和证据。
- [ ] 获准交付版本时，给对应提交创建独立附注标签。基础包用 `vX.Y.Z`，D1 Alpha 7 试装用 `enhanced-d1-alpha7`，统一增强包用 `enhanced-vX.Y.Z`，候选加 `-rc.N`，保留历史试验标签。同批交付两包时按各自分支创建附注标签，优先一次原子推送两个分支和两个标签，避免只更新一侧。禁止强推或移动旧标签。另建 GitHub Release 或上传到其他渠道需单独授权。
- [ ] 用 `git ls-remote` 核对远端分支提交，发版时再查附注标签解引用结果。核查提交范围和既有本地改动。从标签回读两个安装包，核对清单和主页链接。提供交付链接、验收证据及未测范围。出现分歧时先核实差异。
