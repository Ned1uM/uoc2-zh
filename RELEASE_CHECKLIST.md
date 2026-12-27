# 简体中文界面增强验收与 GitHub 同步

本页用于研究分支。基础汉化的词典、构建和转正沿用 [main 发布清单](https://github.com/Ned1uM/uoc2-zh/blob/main/RELEASE_CHECKLIST.md)。[旧清单](https://github.com/Ned1uM/uoc2-zh/blob/5a6694178f09c8bde4a1e46b8b70709c0faa995b/RELEASE_CHECKLIST.md)只用于追溯。仅维护文档时核对差异、链接和分支，不构建或打标签。

## 构建前

- [ ] 按[主线版本规则](https://github.com/Ned1uM/uoc2-zh/blob/main/VERSION.md#版本规则)核实授权、两包版本、Build、语言、专项和指纹。两包独立编号并配套发布。新清单互记配套版本与指纹，新组合追加到[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)。已有清单保持原样。
- [ ] 用受测词典核对完整标题、兵种配对和长短名。改部队名称须复验 D1。先查整名规则、前导空格及连字。D1 单项增强 v1.0.0见[验收与复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md#复现)。

## 按专项复核

- [ ] D1、D2 已完成基本目标。按[开发规范](DEVELOPMENT.md#回归与验收)复查部队标题、兵种、增援、目标、图例和计分。保留正式版与候选版各自的验收状态。
- [ ] 若纳入 D3，按 [Alpha 2 离线验收](UoC2-ZH/reports/dynamic-font-feasibility/d3/a2/README.md)及 [Alpha 3 试装包验收](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/README.md)复验实际组合。核对 [D2 字体复用](DEVELOPMENT.md#d3-字体复用)的来源、派生字形、许可和实际引用。检查额外目标普通、划线和补空格字模，复查 35 个整名、253 个原样标题、占位符、切换和前后缀。原型离线证据不能替代实际交付 ZIP 的验收。
- [ ] 按 [UI 150% 实机清单](UoC2-ZH/reports/dynamic-font-feasibility/d3/a3/TESTS.md)对照将领、指挥点、分隔线及阴影。单列选择器与两类增援的最终显示、边缘裁切和点击。单独撤回 D3 要恢复原始共享字体，另查整个增强包撤回。增强 v1.1.0 不含 D3。

## 包与验收

- [ ] 按[D1 与 D2 合包复验](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#复现)或[v1.0.0 流程](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md#复现)核对两个 ZIP 的目录、文件、清单与指纹，检查增强资源、说明、版权和许可。分别确认加载和撤回，核对基础词典及无关控件。同一时间只启用一份增强制品。
- [ ] 按[统一基准](ROADMAP.md#界面适配与实测)开启“忽略系统 UI 缩放”，在 UI 150% 下核对极长名、字号、位置、分行、徽章、模型和副标题。保留其他比例的自动防裁切检查。微小取整差异不单独阻止交付，新包说明不再要求玩家切档复测。
- [ ] 实机另需授权。按[正式合包验收](UoC2-ZH/reports/dynamic-font-feasibility/v110/README.md#联装实测)或[v1.0.0 清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#增强正式版实机验收)在同一场景对照基础包单装、配套联装和只移除增强包后的实机画面。按具体制品记录增援窗最终显示、裁切与点击区。44 px 内部画布只采用离线结论。
- [ ] 记录版本组合、加载顺序、实际窗口、UI 设置与观察范围。区分离线验证、实机初验、完整验收。缺字、名称裁切、关键信息被挡、无关控件变化或撤回失败须定位。基础包转正和增强包转正分别验收。增强 v1.1.0 已完成整包实机对照。后续新包需独立验收，保留原型与整包各自的实测范围。
- [ ] 基础包正文更新若未影响增强项，复核后在新版清单与[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md#版本兼容表)记录可沿用的增强版本。紧急译文修复可单独发布。
- [ ] [首个正式版](UoC2-ZH/reports/dynamic-font-feasibility/stage2/enhanced-v1.0.0.md)只收录 D1。转正需单独取得授权，核对来源候选、实测证据与 ZIP 指纹，建立独立的正式清单和附注标签。R1 的可行性研究独立记录。

## Git 交付

- [ ] 核对本地 `research/enhanced-dynamic-font` 跟踪远端 `D1/enhanced-dynamic-font`。只暂存授权文件，检查空白、编码、链接和隐私信息，保留原有工作树改动。
- [ ] 同步到指定 GitHub 研究分支，回读远端提交。交付时核对两份主页、两个实际标签和制品指纹，给出证据与未测项。已有标签保持原样。安装、启动游戏和正式发布分别取得授权。
