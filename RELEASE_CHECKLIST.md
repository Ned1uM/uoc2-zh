# 简体中文界面增强验收与 GitHub 同步

本页用于研究分支。基础汉化的词典、构建和转正沿用 [main 发布清单](https://github.com/Ned1uM/uoc2-zh/blob/main/RELEASE_CHECKLIST.md)。[旧清单](https://github.com/Ned1uM/uoc2-zh/blob/5a6694178f09c8bde4a1e46b8b70709c0faa995b/RELEASE_CHECKLIST.md)只用于追溯。仅维护文档时核对差异、链接和分支，不构建或打标签。

## 构建前

- [ ] 核实授权、增强版本、Build、语言、已纳入的专项，以及配套基础包版本和词典 SHA-256。试装标签 `enhanced-d1-alpha7` 配 v1.5.3-rc.1。独立回读入口见[验收与复现](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a7-report.md)。首个统一候选另行授权。配套记录更新到[主线 README](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)。同一时间只启用一份增强制品或历史试装包。
- [ ] 用受测词典核对完整标题、兵种配对和长短名。碰到新译名，先查整名规则及前导空格。配套依据见[两代词典的对照](UoC2-ZH/reports/dynamic-font-feasibility/stage2/d1-a6-report.md#两代复核稿的配套检查)。

## 包与验收

- [ ] 按[离线流程](UoC2-ZH/reports/dynamic-font-feasibility/stage2/README.md#复现)检查。按已纳入的专项核对 ZIP 目录、清单、字体、面板 YAML、中文 CSS、说明、版权与许可。确认不含词典、不覆盖原始资源，加载与撤回不改变基础包或无关控件。
- [ ] 按[统一基准](ROADMAP.md#界面适配与实测)开启“忽略系统 UI 缩放”，在 UI 150% 下核对极长名、字号、位置、分行、徽章、模型和副标题。保留其他比例的自动防裁切检查。微小取整差异不单独阻止交付，新包说明不再要求玩家切档复测。
- [ ] 实机另需授权。按[关卡清单](UoC2-ZH/reports/dynamic-font-feasibility/stage2/TESTS.md#实机复测清单)在同一场景对照基础包单装、配套联装和只移除增强包后的实机画面。增援窗单独看最终缩放、裁切与点击区。仅有 44 px 内部画布或进入视图的日志时，最终显示标为未测。
- [ ] 记录版本组合、加载顺序、实际窗口、UI 设置与观察范围。区分离线验证、实机初验、完整验收。缺字、名称裁切、关键信息被挡、无关控件变化或撤回失败须定位。基础包转正和增强包转正分别验收。D1 可作为首版内容，D2、D3 按后续版本验收。
- [ ] 基础包正文更新若未影响增强项，经复核后在[主线兼容表](https://github.com/Ned1uM/uoc2-zh/blob/main/README.md)记录可沿用的增强版本。紧急译文修复可单独发布。
- [ ] 统一增强包先发布候选。首个正式版须完成 D1 全部验收并单独取得正式发布授权。R1 的可行性研究独立记录。

## Git 交付

- [ ] 核对本地 `research/enhanced-dynamic-font` 跟踪远端 `D1/enhanced-dynamic-font`。只暂存授权文件，检查空白、编码、链接和隐私信息，保留原有工作树改动。
- [ ] 同步到指定 GitHub 研究分支，回读远端提交。获准交付统一增强包时核对 `enhanced-v1.0.0-rc.1` 等实际标签及制品指纹，给出证据及未测项。不得移动旧标签或强推。研究内容保持在授权分支。安装、启动游戏和正式发布分别取得授权。
