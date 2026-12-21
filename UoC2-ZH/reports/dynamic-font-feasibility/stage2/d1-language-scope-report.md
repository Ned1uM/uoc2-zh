# D1 · 部队标题字体的语言隔离

**常驻资源包的自动语言隔离失败。启动前按语言选择是否暴露增强包，在受控离线实验中通过。** 只有外部预先确认本次游戏将使用 `chi`、并在包枚举前暴露增强包时，简中标题才选用自定义字体。英语、日语、韩语、俄语和德语保持各自的基线字体路径和指纹。实机启动、切换和部署仍未验证。 [复现脚本](d1_language_scope.py) · [脱敏证据](d1-language-scope-result.json) · [G7 判据](G7-review.md)

## 原生条件入口

- Build 25892462 的 `uoc2/main.pyc:54–61` 在模块初始化时调用 `paths.init_packages`。之后才在 `main:172–173` 加载设置和常量。`uoc2/paths.pyc:270–282,296–316,496–522,561–573` 的包列表、YAML 合并来源和文件查找都依据包目录及顺序，无语言参数或分支。启动参数 `--no-steam-mods` 控制整个 Steam 工坊包来源，不能按语言筛选本地增强包。
- `uoc2/constants.pyc:951–953` 从 `config/ui/sheets/unit.yml` 读取同一份样式。`tools/localization.pyc:98–110` 的语言子目录用于加载字符串。将唯一字体族补丁从 `config/ui/sheets` 移到 `localization/chi/config/ui/sheets` 后，原生样式解析在简中和英语都忽略它，两者的字体保持基线。
- `Scratch._ttf_font_filename` 在解析已合并样式时执行内建语言映射。已验证的唯一命名字体族不在映射表内，常驻增强包在六种语言中均打开同一个自定义文件。检查范围内未找到能让该样式补丁原生按语言生效的资源入口。 [D1 字体加载报告](d1-isolation-report.md)

## G7-T01／T08 离线对照

本机基础包 `base/localization` 下有 `chi/eng/ger/rus` 四个目录。另将字体映射表中的 `jpn/kor` 作为模拟语言代码，测试字体选择逻辑。六个输入不代表游戏实际提供六种界面语言。

探针将临时增强包在隔离的用户扫描目录与旁边的暂存目录之间切换，使用游戏原生枚举、路径解析、补丁合并和 SDL_ttf 打开函数。每个预启动场景重新构建 Paths、样式和 Scratch。所有对照均与**同一语言**的基础包对比。

| 场景 | `unit_font` 实际打开的文件 | 判定 |
|---|---|---|
| 常驻增强包，`chi/eng/jpn/kor/rus/ger` | 六种语言均为隔离增强包的 `UoC2D1Isolation-Bold.ttf` | 自动隔离失败 |
| 预启动选 `chi` | 独立的 `UoC2D1Isolation-Bold.ttf`，按指纹匹配几何探针 | 标题唯一变化，其余 30 个样式保持基线 |
| 预启动选 `jpn/kor` | 游戏基础包的 `NotoSerifCJKsc-Bold.otf` | 31 个样式的路径与指纹保持各自基线 |
| 预启动选 `eng/rus/ger` | 游戏基础包的 `LiberationSerif-Bold.ttf` | 31 个样式的路径与指纹保持各自基线 |
| `chi` 撤回后重建，或启动语言未知、未确认、确认值与请求不符 | 当前场景的原字体 | 增强包不进入包列表，相关样式保持基线 |

预启动序列为英→简中→英→日→韩→俄→德→简中。每次使用同一游戏 Build。JSON 记录 YAML 选择、标题解析路径、文件 SHA-256、实际打开路径，以及其余样式的解析记录摘要。每次都另经 SDL_ttf 核对标题、副标题和独立数值字体的打开路径。结论基于资源路径和实际打开文件，未比较实机画面。24 项历史基线指纹与 4 项额外读取文件前后一致，基础语言 YAML 单独可选。

## 切换边界

在离线模拟中仅切换语言并复用同一份已加载配置，`chi→eng` 仍会打开增强字体，即使新建字体缓存；`eng→chi` 仍会使用原字体。外部策略需要在包列表与样式读入前完成选择，实机采用这一策略仍须另验证冷启动与撤回。调试代码中的 `reload_css` 能重读语言设置并清表面缓存，检查到的函数没有重新枚举包或重读常量，不能据此把预启动策略当作热切换。

实际语言不能由简单读取启动参数推定。`uoc2/settings.pyc:223–252` 优先读取有效 `settings.yml`，没有有效设置时由 Steam UI 语言取默认值，其中 `schinese` 与 `tchinese` 都映射为 `chi`。探针仅接受场景给定的请求和确认语言，不读取实际设置。若无法在启动前确认有效游戏语言，保持增强包在扫描范围外。该证据支持有条件部署，不满足自动跨语言隔离的交付条件。

## 复现

在 `reports/dynamic-font-feasibility` 下使用 Windows Python 3.14、Build 25892462、与清单匹配的已安装 v1.5.1 和 FontTools 4.69.1。游戏路径不同可传 `--game` 和 `--installed`。实验资源在研究目录内临时创建，运行后清除。

```powershell
python -I -B -X utf8 stage2/d1_language_scope.py --wheel "<本地 FontTools wheel>" --output stage2/d1-language-scope-result.json
```
