# 导演剪辑版 1.1 译文专项合并

**未发布工作稿。** 基于 Windows Steam Build 25892462 的精校 v1.5.3。批准的 233 项已写入[工作主文件](../../working/localization/chi/strings.yml)，**新词典与正式增强 v1.1.0 的 D1 尚有兼容风险**。玩家继续使用精校 v1.5.3 与增强 v1.1.0。未安装、未启动游戏、未制作候选或改动正式资源。

[批准表](approved.csv) · [补缺](supplements.csv) · [冻结范围](../director-integration-scope.json) · [合并核验](acceptance.json) · [D1 回归及范围](d1-report.md) · [原尺寸对照](d1-comparison.png) · [目标和计分](panels.md)

## 合并了什么

逐键对照 241 个改动键与 43 个新键。175 项采纳，58 项采用修订稿。合计 57 项部队名称、60 项装备与配属、51 项战史地名简报及相关标签、64 项界面机制教程、1 项国别补缺。保留 6 项原译，暂不补入 42 项。117、8344、8345 继续补证。完整外部词典和复核底稿不随工作稿交付。

- 232 个共有主键对应 233 行旧分支。9860 和 9861 是同一复数键的单数与默认形式。54 个原有生效分片仅变动这 233 行。另按累计许可补入 `id_portugese_brief`，继承原十键，无覆盖或删除。主键 16,796 → 16,797，叶值 16,851 → 16,852。
- 确认样本 50 条和暂译 22 条保持原样，暂译与本次三个待补证项分别跟踪。复核进度仍为 16,805 / 16,805，新增验收 0。17 项数字串变化及对应理由见批准表和验收记录。按正式版逐叶重读，范围外文本、原键型、占位符、控制标记、换行数量和末尾换行检查通过。
- 以 [v1.5.3 状态快照](https://github.com/Ned1uM/uoc2-zh/blob/v1.5.3/UoC2-ZH/translation_status.json)为基线，工作范围名为 `director-integration`，无新版本号。通过一次受控合并生成[工作快照](../../translation_status.json)，用现行渲染器生成 YAML。预演、合并结果和落盘文件一致。YAML SHA-256 为 `226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696`。

## 文字和游戏调用

- 术语规则命中 139 处，待核 0。复查教程、22 个复数组的 132 个例子、共用标签和动态参数。另用原生查词函数核对 5225 的得分及声望位置、整编消耗的单数及默认形式。
- 337 份目标表共 2,255 次引用，新引入缺键 0。复查 681 组跨模块同名及 133 组目标长短名。原版的五处缺键记录仍单独保留。
- [葡萄牙热座盟军示例](portugal.json)中，737 号单位经司令部 6 重组一步，延迟一回合的提示由“+1 ERR: id_portugese_brief 步兵，可用时间：1 回合”变为“+1 葡萄牙 步兵，可用时间：1 回合”。只回放事件生成、查词与提示。
- [E1 文字回放](text-layout.json)核对三档合计 10,395 条多行与 3,891 条直接绘制条件。UI 150% 两套配置各有 143 条多行结果改变，变化项中原有两处孤立标点消除，14 处行数增加。另有 16 条直接绘制结果变化。三档变化项均未检出新增超宽、截行或孤立标点。未改动的 9341 在途提示仍按原问题跟踪。以上检查不证明整窗、边缘或专名断行全部合格。
- [面板回放与共享字体](panels.md)中，增强组合三档均无目标、计分新增超宽。D2 额外目标 5,130 组字形对照，只有克列缅丘格 6 个状态随改译改变，48 个补空格状态不变。D3 详情名称、UI-09 已知整句输入未变。未合入试验资源。

## D1 兼容风险

![原尺寸离线合成。左列正式组合，中列仅换新词典，右列为内存试验。上两行使用原版模型，下两行假设叠加徽章。](d1-comparison.png)

按开启“忽略系统 UI 缩放”的条件设计，150% 为设计档，100% 和 200% 为辅助检查。图为原尺寸离线绘制，非实机截图。

[正式组合基线及工作稿增量回放](d1-replay.json)每档先复现 5,412 种标题与 10,631 组标题兵种配对。6,399 个短名键中 57 个改名，去重后工作稿为 5,401 种标题、10,628 组标题兵种配对。再按实际兵种、兵表和增援来源每档补测 61 对变化与 1 对额外条件，未把旧组合的通过结论直接沿用到新词典。

| 内部画布比例 | 新增风险配对 | 涉及译名 |
|---|---:|---|
| 100% | 7 | 波兰第21、第22山地步兵师及匈牙利第18、第19、第23步兵师 |
| 150% | 2 | 波兰第21、第22山地步兵师 |
| 200% | 4 | 波兰第21、第22山地步兵师及匈牙利第18、第23步兵师 |

《波兰平原》95、99 号部队的新标题未命中旧整名规则。150% 时标题与模型墨迹相交 611 / 9,557 像素，约占模型的 6.39%，超过项目 4% 检查线。兵种文字未相撞。徽章边界是保守测试，两支部队属于盟军，而该战役玩家为轴心国，不能把图中假设的未来战役徽章计为实际遮挡。增援先用 200% 内部画布绘制，再缩放到目标视口，表中三档不等于三种实际可见的悬停状态。

[五个整名的内存副本](d1-repair.json)仅用于定位问题。七对三档定向检查无超限，波兰两名 150% 模型重叠降至 300 / 9,557（3.14%）。未输出字体、未执行该副本的正式发行全量验收。[后续流程](../../../ROADMAP.md#先复核译文再集中适配字体)先按相关词条完成复核、冻结完整字符串和指纹，届时集中适配并回归。此次证据只适用于本次工作稿。

## 只读复验

从 `UoC2-ZH` 运行。使用项目原有 Windows CPython 3.14、Build 25892462 和本地配套研究树，主树须有 v1.5.3 标签。FontTools wheel 仅最后一条内存试验需要。所有命令均不启动游戏。脚本仅在显式指定 `--record` 时更新专项证据。

```powershell
python -B -X utf8 tools/project_status.py
python -B -X utf8 tools/check_queue.py --complete --summary
python -B -X utf8 -m unittest discover -s tools -p "test_*.py"
python -B -X utf8 reports/director-integration/verify.py
python -B -X utf8 reports/director-integration/portugal.py --dictionary working/localization/chi/strings.yml
python -B -X utf8 reports/director-integration/text_layout.py
python -B -X utf8 reports/director-integration/panels.py --dictionary working/localization/chi/strings.yml
python -B -X utf8 reports/director-integration/d1_replay.py --dictionary working/localization/chi/strings.yml
python -B -X utf8 reports/director-integration/d1_repair.py --dictionary working/localization/chi/strings.yml --wheel ../../g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl
```
