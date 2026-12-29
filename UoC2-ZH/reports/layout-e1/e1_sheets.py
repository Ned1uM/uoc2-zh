"""E1 直接绘制的面板、图例与地图标签。输入指纹由 e1_inputs 核对。

只整理配置值、已核验的几何和取值关系。不按译文字数判断是否超宽，
不将资源存在、条件分支、离线坐标解释为玩家在某一局看到了该文本。
"""
from collections import defaultdict
import json
from pathlib import Path

from e1_inputs import RESEARCH_PINS, STUDY, pinned, require, sha, yaml
import e1_sheets_data as data
import e1_sheets_combat as combat


SHEETS = "config/ui/sheets/"
FORM = "lib/uoc2/common/sheets/"
SCALES = (100, 150, 200)


def _yaml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def _snapshot(name):
    return json.loads(pinned(STUDY / name, RESEARCH_PINS[name]))


def _read(game, enhanced):
    root = game / "_packages/base"
    d1, d2 = _snapshot("stage2/d1-a7.json"), _snapshot("d2/a4/a4.json")
    # 仅在核对正式版与历史几何所用面板、字体逐份相同后沿用测得的锚点和外窗。
    checks = d1["package"]["files_sha256"] | d2["isolation"]["added_sha256"]
    actual = {k: sha(v) for k, v in enhanced.items() if k.startswith(("config/", "assets/"))}
    require(actual == {k: v for k, v in checks.items() if k.startswith(("config/", "assets/"))},
            "增强版与 D1、D2 已核验资源不符")
    enabled = _yaml(root / "config/ui_scaling.yml")["enabled"]
    require({"sheet", "tooltip_enroute_unit"} <= set(enabled), "面板缩放路径变化")
    tables, merged = {}, {}
    for name in ("common", "unit", "combat", "objective", "score"):
        sheet = tables[name] = _yaml(root / SHEETS / (name + ".yml"))
        patch = yaml.safe_load(enhanced.get(SHEETS+name+".patch.yml", b"{}"))
        merged[name] = sheet | {k: (sheet[k] | v if isinstance(v, dict) else v) for k, v in patch.items()}
    return tables, merged, d1["tooltip"]["cases"], d2["geometry"]["scales"]


def _params(sheet, role, tables, scale, geometry):
    """分量各自截断；坐标相对扣除阴影后的原点。共享列宽另记净宽未知。"""
    base = "unit" if sheet == "enroute_unit" else "score" if sheet == "legend" else sheet
    config = tables[base]
    field = {
        "condition": "info_font", "terrain_column": "objective_font", "result": "objective_font",
        "deadline": "subtitle_font", "campaign_total": "objective_font_turns",
    }.get(role, role)
    font = config[field]
    internal = 200 if sheet == "enroute_unit" else scale

    def px(n):
        return n*internal//100

    common = tables["common"]
    w = px(common["width"]) - 2*px(common["border"])
    result = dict(family=font["font_family"], weight=font.get("font_weight", "normal"),
                  px=px(font["font_size"]), width=None, available_width=None, wrap="single_line",
                  font_style=font.get("font_style", "normal"), field=field, scale_applied=internal)
    if "text_shadow" in font:
        result["shadow_design"] = font["text_shadow"]
    if "text_decoration_line" in font:
        result["decoration"] = font["text_decoration_line"]
    if base == "unit":
        waist = px(config["waist"])
        if role in ("unit_font", "unit_type_font"):
            y = px(config["unit_h" if role == "unit_font" else "unit_type_h"])
            result.update(anchor=[w-waist, y], align="midright", titlebar=px(common["titlebar"]))
        elif role in ("exp_font", "movement_value_font"):
            result.update(width=w-2*waist, row_height=px(config["exp_row_h"]),
                          pitch=px(config["exp_row_spacing"]))
        if sheet == "enroute_unit":
            # 内部先画 640×980，再缩放整张图。外窗仅列已回放的档位。
            result.update(canvas=[640, 980], image=[px(320)*scale//200, px(490)*scale//200],
                          outer_window=[320*scale//100, 455*scale//100])
        else:
            result["canvas"] = geometry[str(scale)]["window"]
    elif base == "combat":
        if field == "info_font":
            x, y = map(px, config["info_pos"])
            result.update(anchor=[x, y], width=w-2*x, pitch=px(config["info_spacing"]),
                          align="center", line_limit=config["info_lines"])
            if role != "condition":
                result["available_width"] = w-2*x
        elif field == "title_font":
            result.update(anchor=list(map(px, config["title_pos"])), align="midcenter")
        else:
            result.update(anchor=list(map(px, config["retreat_text_pos"])),
                          overrun_dx=px(config["overrun_offset"]), align="topleft")
    elif field in ("title_font", "subtitle_font") and role != "deadline":
        x, y = map(px, config["title_pos" if role == "title_font" else "subtitle_pos"])
        result.update(anchor=[x, y], align="baseleft")
        if role == "title_font":
            result.update(wrap="split_text", small_size=config["small_title_size"],
                          small_px=px(config["small_title_size"]), line_limit=2,
                          small_dy=px(config["small_title_y_offset"]), threshold=w-2*x,
                          width=px(common["width"])-px(common["border"])-x)
    else:
        padding = px(config["side_padding"])
        row = w-2*padding
        result.update(width=row, side_padding=padding, row_height=px(config["row_h"]))
        if base == "objective" and field != "bonus_font":
            bonus = field.startswith("bonus_")
            result.update(width=row-px(config["text_align_campaign"]),
                          pitch=px(config["row_spacing_bonus" if bonus else "row_spacing_primary"]),
                          text_x=padding+px(config["text_align_campaign"]))
            if bonus:
                result.update(available_width=result["width"], inset_y=px(config["bonus_text_padding_y"]),
                              align="topleft" if field == "bonus_name_font" else "baseleft")
        if base == "score":
            result.update(pitch=px(config["row_spacing"]))
            if role == "terrain_column":
                result["width"] = (row-px(4))//2
            if role == "campaign_total":
                result["available_width"] = row
    return result


def _controls(game, enhanced):
    base, active, tooltip, geom = _read(game, enhanced)
    controls = {}

    def add(sheet, role, lines, note):
        file = "unit" if sheet == "enroute_unit" else "score" if sheet == "legend" else sheet
        presenter = "unit" if sheet == "enroute_unit" else sheet
        scales = {}
        for scale in SCALES:
            before = _params(sheet, role, base, scale, geom)
            after = _params(sheet, role, active, scale, geom)
            delta = {k: v for k, v in after.items() if before[k] != v}
            scales[str(scale)] = before | {"enhanced": delta}
        primary = scales["150"]
        key = f"sheet:{sheet}#{role}"
        source = f"base/{SHEETS}{file}.yml · {primary['field']} + {FORM}{presenter}_sheet.pyc:{lines}"
        if sheet == "enroute_unit":
            source += " + lib/uoc2/game_world/ctrl.pyc:4175–4195"
            note += " 此处字号、坐标指 640×980 内部图像。外窗另按 UI 档缩放整图并裁底。"
        if primary["enhanced"]:
            source += f" + v1.1.0/{SHEETS}{file}.patch.yml"
        controls[key] = primary | dict(size=scales["100"]["px"] if sheet != "enroute_unit"
                                       else base[file][primary["field"]]["font_size"],
                                       scales=scales, source=source, type="direct", note=note)

    for sheet in ("unit", "enroute_unit"):
        add(sheet, "unit_font", "96–104", "白字取部队短名，空则 id:编号。模型、徽章影响左侧余量。增强字体内部可排两行，控件未折行。")
        add(sheet, "unit_type_font", "107–113", "蓝字取类型短名，无值留空。与白字共用右锚点，模型占位随类型变。")
        add(sheet, "exp_font", "280–367", "经验、机动类型或补给行，与数字、图标和间隔共用。")
        add(sheet, "movement_value_font", "315–328", "覆盖原移动类型时使用删除线，与图标和标签共行。")
        add(sheet, "current_font", "498–503,581–584", "堑壕、虚弱状态及当前配属分队名各有锚点，不能共用同一净宽。")
        add(sheet, "spec_key_font", "632–636", "配属分队数值区，字段名靠右，列数随编成变化。")
        add(sheet, "spec_flags_font", "642–674", "按最长标志文字计算背景宽度，倒序向上逐行绘制。")
    for sheet, title, subtitle in (("objective", "93–117", "120–122"), ("score", "77–101", "103–105"),
                                   ("legend", "68–92", "94–97")):
        add(sheet, "title_font", title, "宽度为左锚点至内框右沿。达到对称阈值即换小字，按空白分词，超长词不拆字，最多绘制两行。")
        add(sheet, "subtitle_font", subtitle, "副标题独立绘制，不与大标题共用分词逻辑。")
    add("objective", "objective_font", "157–182", "主要目标名与右对齐期限共享文字区。独立绘制的威望数字也用此字体。完成时划线。")
    add("objective", "deadline", "185–192", "主要目标期限，使用副标题字体、独立右对齐。须扣除同排名称。")
    add("objective", "bonus_font", "311–331", "额外目标分组标题。")
    add("objective", "bonus_name_font", "276–301,337–339", "额外目标第一行。完成或失败时划线。")
    add("objective", "bonus_description_font", "276–306,342–400", "额外目标第二行。拼入回合或计数，完成或失败时划线。")
    add("score", "objective_font", "110–158,253–262", "左对齐目标名与期限、右侧分值共享整行。名称完成或失败时划线，附加分数倍率也用此字体。")
    add("score", "objective_font_turns", "137–158", "期限或括号内当前分值、右侧已得分/满分共用。须扣除名称和其他同行字段。")
    add("score", "result", "175–200", "统计项与右侧计数共行，使用计分名称字体。")
    add("score", "campaign_total", "218–228", "战役总计独立右对齐。")
    add("score", "total_font", "232–247", "关卡总分靠右。正倍率时另绘 +百分比，净宽随倍率变化。")
    add("legend", "terrain_column", "108–146", "地形双列，每列含图标或空位和间隔。")
    add("legend", "objective_font", "148–222,248–272", "地形补充、格边、补给、移动、天气图例，与一至两个图标共行。")
    add("combat", "title_font", "545–552", "战斗类型居中，反击覆盖原类型。")
    add("combat", "condition", "555–572,614–626", "条件排在信息之前。宽度含叉号图标和额外间隔，前五条截取后再过滤。")
    add("combat", "info_font", "555–626", "条件与信息合计取前五条，跳过 arty_shift。参数可能是已查词原因，也可能是原文。")
    add("combat", "retreat_text_font", "629–658", "撤退和突破各有锚点。65×45 设计像素是命中框，不当作净宽。")
    city = _yaml(game / "_packages/base/config/scalables.yml")["city"]
    for field, line, note in (("label", 216, "没有目标时取城市 label，跳过 __no_label__。"),
                              ("objective", 214, "目标在同格时优先使用其短名，压过城市名。")):
        controls["map:city#"+field] = dict(
            family=city["font"]["font_family"], size=city["font"]["font_size"],
            weight=city["font"]["font_weight"], px=None, width=None, available_width=None, wrap="single_line",
            type="billboard", source=f"base/config/scalables.yml · city.font + lib/uoc2/common/scalables.pyc:{line},221–236,834–850",
            note=note+" 按镜头与世界坐标像素高度调整，不用 UI 比例乘字号。宽度按文字和图标生成。",
            billboard={k: city[k] for k in ("total_h", "inner_h", "min_total_h", "height_ws")},
            formula="h = max(min_total_h, ceil(height_ws / pixel_h)), px = ceil(size × ceil(inner_h × h / total_h) / inner_h)")
    controls["map:editor#label"] = dict(
        family="LiberationSerif", weight="bold", size=16, px=16, width=None, available_width=None,
        wrap="single_line", type="billboard", source="lib/engine/gl/scratch.pyc:54–64,370–373,724–746",
        note="地图编辑器切换标签时使用默认字体，贴图再按镜头显示。普通地图城市标签另算。")
    for s in SCALES:
        proof = geom[str(s)]
        for panel, section in (("objective", proof), ("score", proof["score"])):
            item = controls[f"sheet:{panel}#objective_font"]["scales"][str(s)]
            require([item["width"], item["enhanced"]["width"]] == [section["old_budget"], section["budget"]],
                    "共享行宽与 D2 历史几何不符")
    outer = next(r for r in tooltip if r["outer"]["requested_scale_percent"] == 150)
    item = controls["sheet:enroute_unit#unit_font"]
    require(item["enhanced"]["anchor"] == outer["internal"]["title_anchor_after_shadow"]
            and item["outer_window"] == outer["outer"]["window_rect"][2:]
            and item["image"] == outer["outer"]["image_rect"][2:], "D1 增援画布与历史几何不符")
    return controls


class Index:
    def __init__(self, game, keys):
        self.game, self.pkgs = game, game / "_packages"
        self.keys = defaultdict(list)
        for k in sorted(keys):
            self.keys[k.partition("/")[0]].append(k)
        self.rows = set()

    def add(self, key, cid, source, condition, candidate=False):
        for branch in self.keys.get(key, ()):
            row = (branch, cid, source, condition)
            self.rows.add(row + ("candidate",) if candidate else row)


def collect(game: Path, keys: set[str], enhanced: dict[str, bytes]):
    """部分绑定引用 e1_css 的窗口控件，主程序合并后校验 ID。"""
    controls = _controls(game, enhanced)
    index = Index(game, keys)
    stats = data.collect(index)
    stats["combat"] = combat.collect(index)
    stats.update(controls=len(controls), bindings=len(index.rows), candidate=sum(len(x)==5 for x in index.rows),
                 linked_keys=len({r[0] for r in index.rows}), layout_probed_in_game=False,
                 samples="相同键同一路径合并，资源路径给出实例。直接绘制位置为控件调用证据，不表示每局可达。")
    return controls, sorted(index.rows), stats
