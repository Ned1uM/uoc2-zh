"""Bind dynamic UI text to the display control in Build 25892462.

Game bytecode is inspected with dis only. A tooltip source names the hover
trigger, while its control ID names the window that actually paints the text.
"""
from collections import Counter, defaultdict
import dis
from pathlib import Path
import re

import dynamic_refs
import probe


UI = "base/config/ui/"
TIP = "base/config/tooltips.yml"
ENGINE_TIPS = "lib/engine/ui/tooltips.pyc"
SHEET_TIPS = "lib/uoc2/common/tooltips.pyc"
MAIN = "lib/uoc2/main_screen/ctrl.pyc"
WORLD = "lib/uoc2/game_world/ctrl.pyc"
HQ = "lib/uoc2/game_world/hq_ctrl.pyc"
CAMPAIGN = "lib/uoc2/main_screen/campaign_ctrl.pyc"
MILESTONE = "lib/uoc2/main_screen/tooltips.pyc"
CONST = "lib/uoc2/state/constants.pyc"
STATES = ("tooltip", "super", "footer")
ATTACH_NAMES = {"tooltip": "tooltip_text", "super": "super_text", "footer": "footer_text"}
REDIRECTS = {
    ("campaign_bar", "theater_map"): f"{CAMPAIGN}:1105 · view_*",
    ("campaign_bar", "end_campaign"): f"{CAMPAIGN}:1110 · end_segment",
    ("campaign_bar", "campaign_completed"): f"{CAMPAIGN}:1112 · end_segment",
    ("campaign_sidebar_strategic", "approve_plan"): f"{CAMPAIGN}:2308 · approve_*",
    ("gamebar", "mode_label_deployment"): f"{WORLD}:530 · mode_label",
}
EXCLUDED = ("id_unit_name_", "id_hq_name_", "id_objective_name_", "id_cities_label_", "id_spec_",
            "id_general_", "id_hq_army_text_", "id_campaign_name_", "id_scenario_name_",
            "id_dispatch_", "id_situation_", "id_strategic_situation_", "id_t_", "id_card_")


def _fields(node):
    return dynamic_refs._fields(node)


def _line(node):
    return node.start_mark.line + 1


def _literal_series(code, name):
    ops = list(dis.get_instructions(code))
    i, = (i for i, op in enumerate(ops) if i and op.opname == "STORE_NAME" and op.argval == name)
    for opcode in ("CALL", "LIST_EXTEND"):
        if ops[i-1].opname == opcode:
            i -= 1
    item = ops[i-1]
    if item.opname != "LOAD_CONST" or not isinstance(item.argval, tuple):
        raise ValueError(f"Unexpected literal inventory for {name}")
    return item.argval


def _numbered(keys, prefix):
    """Native bullet loops stop at the first missing numbered string."""
    for i in range(1, len(keys) + 1):
        key = f"{prefix}{i}"
        if key not in keys:
            break
        yield key


def _assignments(code):
    """Recognize an explicit control followed by a literal value or locale.get.

    Expressions with a branch, a computed destination, or a value read through
    an earlier temporary variable need their own source-specific rule.
    """
    ops = list(dis.get_instructions(code))
    for i, load in enumerate(ops):
        if load.opname != "LOAD_ATTR" or load.argval != "set_widget_value":
            continue
        args = ops[i+1:i+13]
        if len(args) < 3 or args[0].opname != "LOAD_CONST" or not isinstance(args[0].argval, str):
            continue
        value = args[1]
        if (args[1].argval == "app" and [op.argval for op in args[2:4]] == ["locale", "get"] and len(args) >= 6
                and args[2].opname == args[3].opname == "LOAD_ATTR"):
            value = args[4]
        elif args[2].opname != "CALL" or args[2].arg != 2:
            continue
        if value.opname == "LOAD_CONST" and isinstance(value.argval, str) and value.argval.startswith(("id_", "idp_")):
            yield args[0].argval, value.argval, value.line_number or code.co_firstlineno


def _yaml_assignments(code):
    """Track named node.text writes in a method that edits one window YML."""
    windows = {s.removesuffix(".yml") for s in code.co_consts if isinstance(s, str) and s.endswith(".yml")}
    if "YAMLEdit" not in code.co_names or len(windows) != 1:
        return
    stem, = windows
    if stem.startswith(("briefing", "tutorial", "card_")):
        return
    subjects = {}
    ops = list(dis.get_instructions(code))
    for i, op in enumerate(ops):
        if op.opname == "STORE_FAST":
            subjects.pop(op.argval, None)
            if i >= 4 and ops[i-1].opname == "CALL_KW" and ops[i-2].argval in (("type_", "name"), ("name",)):
                arg = ops[i-3]
                attr = ops[i-4 if ops[i-2].argval == ("name",) else i-5]
                if attr.argval == "find" and attr.opname == "LOAD_ATTR" and arg.opname == "LOAD_CONST":
                    subjects[op.argval] = arg.argval
        elif op.opname == "STORE_ATTR" and op.argval == "text" and i:
            previous = ops[i-1]
            name = subjects.get(previous.argval) if previous.opname in ("LOAD_FAST", "LOAD_FAST_BORROW") else None
            if not name:
                continue
            # A simple store may translate one literal, or contain a nested
            # locale lookup that becomes an argument of the same display run.
            inputs = []
            for item in reversed(ops[:i-1]):
                if item.line_number != op.line_number or item.is_jump_target or item.opname.startswith("STORE_"):
                    break
                if item.opname == "LOAD_CONST" and isinstance(item.argval, str):
                    inputs.append(item.argval)
            values = [key for key in inputs if key.startswith(("id_", "idp_"))]
            if len(values) == 1:
                yield f"{stem}#{name}", values[0], op.line_number or code.co_firstlineno


class _Audit:
    def __init__(self, game, keys, controls):
        self.game = game
        self.packages = game / "_packages"
        self.controls = controls
        self.extra = {}
        self.by_root = defaultdict(list)
        for key in sorted(keys):
            self.by_root[key.split("/", 1)[0]].append(key)
        self.keys = self.by_root.keys()
        self.rows = set()
        self.routes = Counter()
        self.cache = {}
        self.roots = defaultdict(set)
        for source in sorted((self.packages / (UI+"yml")).glob("*.yml")):
            root = _fields(dynamic_refs._read(source)).get("name")
            if root:
                self.roots[root[1].value].add(source.stem)

    def physical(self, window, widget):
        for stem in sorted(self.roots[window] | {window}):
            ident = f"{stem}#{widget}"
            if ident in self.controls:
                yield ident
            yield from (key for key in self.controls if key.startswith(ident+"@") and "/" not in key)

    def codes(self, module):
        if module not in self.cache:
            self.cache[module] = tuple(probe.codes(probe.read_code((self.game / module).read_bytes())))
        return self.cache[module]

    def add(self, key, widget, source, condition, *, candidate=False):
        if not widget or widget not in self.controls and widget not in self.extra:
            return
        for branch in self.by_root.get(key, ()):
            row = (branch, widget, source, condition)
            if candidate:
                row += ("candidate",)
            self.rows.add(row)

    def generated(self, stem, name, selector, *, wrap=False, note=""):
        """Read the fixed CSS rule for a known code-created text widget."""
        ident = f"{stem}#{name}"
        if ident in self.controls or ident in self.extra:
            return ident
        source = UI + "css/" + stem + ".css"
        css = (self.packages / source).read_text("utf8")
        match = re.search(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^{}]*)\}", css)
        if match is None:
            raise ValueError(f"Missing CSS rule for generated widget {source} {selector}")
        fields = dict(re.findall(r"([a-z-]+)\s*:\s*([^;]+);", match[1]))
        size = int(fields["font-size"].removesuffix("px"))
        width = int(fields["width"].removesuffix("px")) * 150 // 100 if "width" in fields else None
        at = css.count("\n", 0, match.start(1)) + 1
        self.extra[ident] = dict(family="LiberationSerif", weight=fields.get("font-weight", "normal"),
                                 size=size, px=size*150//100, width=width, wrap=wrap,
                                 source=f"{source}:{at} · {selector}; {UI}css/shared.css:2",
                                 note=note or "运行时生成，条目宽度由容器与同排元素决定。")
        return ident

    def bind_family(self, prefix, stem, trigger, *, bullet=None, details=("details", "post"), candidate=False):
        self.add("id_tooltip_" + prefix, stem + "#tooltip_text", f"{SHEET_TIPS}:182; {trigger}",
                 "悬停详细提示的首行。", candidate=candidate)
        self.add("id_super_tooltip_" + prefix, stem + "#super_text", f"{SHEET_TIPS}:186; {trigger}",
                 "悬停详细提示正文。", candidate=candidate)
        for field in details:
            self.add(f"id_super_tooltip_{prefix}_{field}", f"{stem}#{field}_text",
                     f"{SHEET_TIPS}:223; {trigger}", "词典存在该扩展键时显示。", candidate=candidate)
        for slot, target in bullet or ():
            for key in _numbered(self.keys, f"id_super_tooltip_{prefix}_bullet_{slot}"):
                anchor = 149 if stem == "tooltip_legend" else 196
                self.add(key, target, f"{SHEET_TIPS}:{anchor}; {trigger}",
                         "编号从 1 开始，遇缺号停止。", candidate=candidate)


def _configured(audit, sheet_items):
    doc = _fields(dynamic_refs._read(audit.packages / TIP))
    windows = _fields(doc["widget_tooltips"][1])
    achievement_names = set()
    actions = set(_literal_series(audit.codes(CONST)[0], "hq_actions"))
    action_flags = dict(_literal_series(audit.codes("lib/uoc2/common/action_flags.pyc")[0], "ACTION_FLAGS"))
    upgrade_widgets = {action+"_label" for action in actions | set(action_flags.values()) | {"cp_upgrade", "prestige"}}
    upgrade_widgets.update(kind+"_buy" for kind in ("cp_upgrade", "prestige", "paid_specialization", "free_specialization"))
    for window, (_, nodes) in windows.items():
        if window.startswith(("deck_", "card_")):
            continue
        for widget, (_, entry) in _fields(nodes).items():
            fields = {k: v for k, (_, v) in _fields(entry).items()}
            trigger = ", ".join(audit.physical(window, widget))
            achievement = window == "main_screen_selector" and any(
                fields.get(field) is not None and fields[field].value.startswith("id_ach_") for field in STATES)
            if achievement and "tooltip" in fields:
                achievement_names.add(fields["tooltip"].value)
            # Widget names that are redirected by native handlers are synthetic
            # lookup targets. Each scoped transform below follows its trigger.
            hq_redirect = window == "hq_sheet" and re.fullmatch(r"(cp_total_[012]|hq_icon_[012]|hq_icon_parent)", widget)
            milestone = window == "main_screen_selector" and widget == "campaign_milestone"
            reminder = window == "reminder" and widget in {"enroute", "pp_assets", "trucks", "theater_assets", "end_conference"}
            runtime = REDIRECTS.get((window, widget))
            if window == "victory" and widget.startswith("loss_"):
                runtime = f"{WORLD}:3203 · _insert_losses_nationality"
            if window == "victory" and widget.startswith(("star_img_", "star_text_")):
                runtime = f"{WORLD}:3127 · 胜利等级生成名称后缀"
            if window == "game_hq_upgrade" and widget in upgrade_widgets:
                runtime = f"{WORLD}:4483 · _cr_hq_upgrade_dialog 按升级项生成"
            known = (trigger or achievement or hq_redirect or milestone or reminder or runtime
                     or window == "sheet_items" and widget in sheet_items)
            if not known:
                audit.routes["configured_trigger_candidates"] += 1
            has_super = "super" in fields and fields["super"].tag != "tag:yaml.org,2002:null"
            has_hotkey = "hotkey" in fields and fields["hotkey"].tag != "tag:yaml.org,2002:null"
            for field in STATES:
                node = fields.get(field)
                if node is None or node.tag == "tag:yaml.org,2002:null":
                    continue
                key = node.value
                if key == "auto":
                    key = "id_footer_auto" if field == "footer" else f"id_{'super_' if field == 'super' else ''}tooltip_{window}_{widget}"
                src = f"{TIP}:{_line(node)} · {window}.{widget}; {ENGINE_TIPS}:209"
                label = f"触发 {window}.{widget}。"
                if trigger:
                    label += f"实际触发器 {trigger}。"
                if runtime:
                    src += "; " + runtime
                    label += "按对应分支生成或改写触发名。"
                if reminder:
                    src += f"; {CAMPAIGN}:615" if widget == "end_conference" else f"; {WORLD}:5478"
                if hq_redirect:
                    src += f"; {HQ}:1070"
                    label += "详情控制器按补给或当前选中对象改写提示名。"
                if achievement:
                    src += f"; {MAIN}:1182"
                if milestone:
                    src += f"; {MAIN}:2434"
                if field == "tooltip":
                    audit.add(key, "tooltip#tooltip_text", src, label + "未显示详细提示。", candidate=not known)
                if has_super:
                    form = "tooltip_super_hotkey" if has_hotkey else "tooltip_super"
                    anchor = 112 if has_hotkey else 149
                    audit.add(key, form + "#" + ATTACH_NAMES[field], f"{src}; {ENGINE_TIPS}:{anchor}",
                              label + "启用详细提示且继续走通用显示分支。", candidate=not known)
    return achievement_names


def _sheet_tips(audit):
    module = audit.codes(SHEET_TIPS)[0]
    unit = set(_literal_series(module, "UNIT_SHEET_ITEMS"))
    combat = set(_literal_series(module, "COMBAT_SHEET_ITEMS"))
    legend = set(_literal_series(module, "LEGEND_SHEET_ITEMS"))
    derived = {"exp_green", "exp_regular", "exp_veteran", "exp_elite", "supply_2", "supply_1", "supply_0",
               "oversupply", "supply_dump", "shift_terrain"}
    sheet_bullet = audit.generated("tooltip_sheet", "bullet", "multiline.bullet", wrap=True)
    legend_bullet = audit.generated("tooltip_legend", "bullet", "multiline.bullet", wrap=True)
    for item in sorted(unit | combat | derived):
        anchor = 89 if item in unit or item in derived - {"shift_terrain"} else 118
        audit.bind_family("sheet_items_" + item, "tooltip_sheet", f"{SHEET_TIPS}:{anchor} · {item}; {WORLD}:2901",
                          bullet=(("", sheet_bullet),))
    for item in sorted(legend):
        src = f"{SHEET_TIPS}:121 · {item}; {WORLD}:2929"
        for key, widget, anchor in (("id_tooltip_", "tooltip_text", 131), ("id_super_tooltip_", "super_text", 136)):
            audit.add(key+"sheet_items_"+item, f"tooltip_legend#{widget}", f"{SHEET_TIPS}:{anchor}; {src}",
                      "地图图例项的详细提示。")
        for field in ("details_1", "details_2", "details_3", "post"):
            audit.add(f"id_super_tooltip_sheet_items_{item}_{field}", f"tooltip_legend#{field}_text",
                      f"{SHEET_TIPS}:141; {src}", "存在对应扩展键才显示。")
        for number in range(1, 4):
            for key in _numbered(audit.keys, f"id_super_tooltip_sheet_items_{item}_bullet_{number}_"):
                audit.add(key, legend_bullet, f"{SHEET_TIPS}:149; {src}", "详情段的连续编号项目。")
    for key, field, line in (
        ("id_footer_unit_sheet_movement", "footer", 65), ("id_super_tooltip_motor_pool_move", "disabled", 68),
        ("id_footer_unit_sheet_current_recon", "footer", 70), ("id_super_tooltip_current_losses_ignored", "disabled", 72),
        ("id_super_tooltip_motor_pool", "disabled", 75), ("id_footer_unit_sheet_hold", "footer", 80),
        ("id_footer_combat_sheet_shift_negative", "footer", 104), ("id_footer_combat_sheet_shift_positive", "footer", 108),
        ("id_footer_combat_sheet_shift_neutral", "footer", 111), ("id_super_tooltip_sheet_items_odds_disabled", "disabled", 114),
        ("id_footer_combat_sheet_odds", "footer", 115), ("id_footer_auto", "footer", 217),
    ):
        audit.add(key, f"tooltip_sheet#{field}_text", f"{SHEET_TIPS}:{line}", "悬停相应面板绘制区域，按状态与快捷键计算。")
    audit.add("id_footer_auto", "tooltip_legend#footer_text", f"{SHEET_TIPS}:170", "图例无特定页脚时。")
    return unit | combat | legend | derived


def _milestones_and_difficulty(audit, achievement_names):
    for campaign in sorted(audit.packages.glob("*/data/campaigns/*.usc")):
        file = campaign / "main.yml"
        root = _fields(dynamic_refs._read(file))
        for ident, (mark, value) in _fields(root["milestones"][1]).items():
            source = f"{file.relative_to(audit.packages).as_posix()}:{_line(mark)} · {ident}"
            key = f"id_super_tooltip_milestone_{campaign.stem}_{ident}"
            audit.add(key, "tooltip_milestone#super_text", f"{source}; {MILESTONE}:29", "悬停里程碑的图标或名称并启用详细提示。")
            audit.add(key+"_details", "tooltip_milestone#details_text", f"{source}; {MILESTONE}:72", "该里程碑另有详情键。")
            name = _fields(value).get("name_brief")
            if name:
                item = audit.generated("main_screen_selector", "milestone_name", "label.milestone_text_label")
                audit.add(name[1].value, item, f"{source}; {MAIN}:1206", "里程碑列表项的名称。")
    for key, widget, line in (("id_tooltip_campaign_milestone", "tooltip_text", 22),
                              ("id_super_tooltip_milestone_first_time", "first_time_text", 51),
                              ("id_footer_milestone_first_time", "footer_text", 59),
                              ("id_footer_auto", "footer_text", 61)):
        audit.add(key, f"tooltip_milestone#{widget}", f"{MILESTONE}:{line}", "由首次达成状态选择正文或页脚。")
    achievement = audit.generated("main_screen_selector", "achievement_name", "label.achievement_text_label")
    for key in sorted(achievement_names):
        audit.add(key, achievement, f"{MAIN}:1194; {TIP}:1017", "Steam 返回成就编号后生成列表名。")
    for name in ("easy", "normal", "classic", "hard"):
        for prefix, widget, line in (("id_tooltip_", "tooltip_text", 2358),
                                     ("id_super_tooltip_", "super_text", 2362)):
            audit.add(prefix+"difficulty_"+name, f"tooltip_difficulty#{widget}", f"{MAIN}:{line}",
                      "新开局对话框或战役难度图标触发。")
    audit.add("id_super_tooltip_difficulty_compared_to_classic", "tooltip_difficulty#super_compared",
              f"{MAIN}:2379", "简单与普通难度展示和经典的比较。")
    audit.add("id_footer_auto", "tooltip_difficulty#footer_text", f"{MAIN}:2366", "难度提示页脚。")
    bullet = audit.generated("tooltip_difficulty", "bullet", "multiline.bullet", wrap=True)
    for item in ("deck_size", "free_cards", "extra_prestige", "turns_objectives", "turns_scenario", "hq_range"):
        audit.add("id_super_tooltip_difficulty_bullet_"+item, bullet, f"{MAIN}:2383; {MAIN}:2417",
                  "四档难度传入牌组容量。" if item=="deck_size" else "仅简单和普通难度，传入对应配置值。")


def _hq_tips(audit):
    actions = set(_literal_series(audit.codes(CONST)[0], "hq_actions"))
    flags_path = "lib/uoc2/common/action_flags.pyc"
    flags = dict(_literal_series(audit.codes(flags_path)[0], "ACTION_FLAGS"))
    bullet = audit.generated("tooltip_hq_action", "bullet", "multiline.bullet", wrap=True)
    for action in sorted(actions | set(flags.values())):
        for base, widget, anchor in (("id_tooltip_hq_bar_", "tooltip_text", 1097),
                                     ("id_super_tooltip_hq_bar_", "super_text", 1101)):
            audit.add(base+action, f"tooltip_hq_action#{widget}", f"{HQ}:{anchor}; {CONST}:49; {flags_path}:5",
                      "悬停司令部行动或战役升级，满足行动标志时替换查词后缀。")
        for field in ("details", "details_2"):
            audit.add(f"id_super_tooltip_hq_bar_{field}_{action}", f"tooltip_hq_action#{field}_text",
                      f"{HQ}:1160", "存在扩展键且未因部署阶段隐藏该段。")
        for key in _numbered(audit.keys, f"id_super_tooltip_hq_bar_{action}_bullet_"):
            audit.add(key, bullet, f"{HQ}:1122", "行动的连续编号详细条目。")
    for key, widget, anchor in (("id_super_tooltip_disabled_in_deployment", "disabled", 1106),
                                 ("id_super_tooltip_not_enough_cps", "disabled", 1140),
                                 ("id_footer_hq_attack", "footer", 1148), ("id_footer_auto", "footer", 1150)):
        audit.add(key, f"tooltip_hq_action#{widget}_text", f"{HQ}:{anchor}", "按部署阶段、资格和剩余指挥点选择。")
    for suffix in ("truck_fixed_movement", "truck_fixed_range"):
        audit.bind_family("campaign_hq_upgrade_"+suffix, "tooltip_sheet", f"{CAMPAIGN}:2341")
    for key, widget, anchor in (("id_tooltip_infantry_step", "tooltip_text", 248),
                                ("id_tooltip_mechanized_step", "tooltip_text", 250),
                                ("id_tooltip_armor_step", "tooltip_text", 251),
                                ("id_tooltip_step_infantry", "infantry_text", 263),
                                ("id_tooltip_step_armor", "armor_text", 276),
                                ("id_tooltip_step_composition", "text_2", 280)):
        audit.add(key, f"tooltip_hq_menu_step#{widget}", f"{SHEET_TIPS}:{anchor}",
                  "有装备才显示此行，取上级国籍或本国。" if widget=="armor_text" else "兵力点组成详细提示，随装备和国别传参。")
    for key, widget, anchor in (("id_command_points_turn", "text_cp", 4212), ("id_range_trucks", "text_range", 4216)):
        audit.add(key, f"tooltip_enroute_hq#{widget}", f"{WORLD}:{anchor}", "增援司令部悬停，传入指挥点、范围或车辆数。")
    for equipment, anchors in (("infantry", (1188, 1194, 1197)), ("armor", (1207, 1213, 1216))):
        stem = f"tooltip_hq_menu_eq_{equipment}"
        for key, name, line in zip((f"id_{equipment}_component", f"id_tooltip_eq_{equipment}_1", f"id_tooltip_eq_{equipment}_2"),
                                   ("tooltip_text", "text_1", "text_2"), anchors, strict=True):
            audit.add(key, f"{stem}#{name}", f"{HQ}:{line}", "悬停兵力池装备条目，类型决定提示布局。")
    for name in ("tooltip_text", "super_text", "details_text", "disabled_text"):
        key = {"tooltip_text": "id_tooltip_hq_bar_levels_force_pool_stragglers_free_reorg",
               "super_text": "id_super_tooltip_hq_bar_levels_force_pool_stragglers_free_reorg",
               "details_text": "id_super_tooltip_hq_bar_levels_force_pool_stragglers_free_reorg_details",
               "disabled_text": "id_super_tooltip_hq_bar_levels_force_pool_stragglers_free_reorg_disabled"}[name]
        audit.add(key, "tooltip_sheet#"+name, f"{HQ}:1057; {HQ}:1063", "启用详细提示，兵力池等级旗标匹配时。")


def _theater_and_reminders(audit):
    path = "lib/uoc2/game_world/theater_ctrl.pyc"
    assets = {}
    # Discover actual asset IDs from scenario entries, not from similar-looking
    # tooltip key names such as the separate plus and count indicators.
    for file in sorted(audit.packages.glob("*/data/*/*.usc/scenarios/**/main.yml")):
        values = _fields(dynamic_refs._read(file)).get("theater_assets")
        if not values:
            continue
        for group in dynamic_refs._items(values[1]):
            for entry in dynamic_refs._items(group):
                field = _fields(entry).get("asset")
                if field:
                    assets.setdefault(field[1].value, f"{file.relative_to(audit.packages).as_posix()}:{_line(field[0])}")
    # TheaterCtrl opens tooltip_theater.yml with tooltip_hq_action.css.
    meta = audit.generated("tooltip_hq_action", "bullet", "multiline.bullet", wrap=True)
    bullet = "tooltip_theater#bullet"
    audit.extra[bullet] = audit.extra[meta].copy() if meta in audit.extra else audit.controls[meta].copy()
    for asset, trigger in sorted(assets.items()):
        for key, widget, anchor in ((f"id_tooltip_theater_{asset}", "tooltip_text", 191),
                                    (f"id_super_tooltip_theater_{asset}", "super_text", 195),
                                    (f"id_super_tooltip_theater_details_{asset}", "details_text", 249)):
            audit.add(key, f"tooltip_theater#{widget}", f"{path}:{anchor}; {trigger}", "悬停已加载的战区资产。")
        for key in _numbered(audit.keys, f"id_super_tooltip_theater_{asset}_bullet_"):
            audit.add(key, bullet, f"{path}:216; {trigger}", "战区资产详细提示的连续编号项目。")
    for key, widget, anchor in (("id_super_tooltip_disabled_in_deployment", "disabled_text", 200),
                                 ("id_super_tooltip_theater_no_uses_ever", "disabled_text", 227),
                                 ("id_super_tooltip_theater_no_uses", "disabled_text", 229),
                                 ("id_footer_theater_card", "footer_text", 237), ("id_footer_auto", "footer_text", 239),
                                 ("idp_super_tooltip_theater_uses_turn", "details_2_text", 263),
                                 ("idp_super_tooltip_theater_uses_total", "details_2_text", 267)):
        audit.add(key, f"tooltip_theater#{widget}", f"{path}:{anchor}", "由部署阶段、每回合次数及总次数选择。")

    subject = audit.generated("reminder", "item_title", "label.label_subgroup")
    body = audit.generated("reminder", "item_notification", "multiline", wrap=True)
    tick = "reminder#item_checkbox"
    audit.extra[tick] = dict(family="LiberationSerif", weight="normal", size=14, px=21,
                             width=None, wrap=False, source=f"{UI}css/shared.css:114; {UI}css/reminder.css:51",
                             note="复选框的文字子节点，左侧留图标及间隙。")
    for item in ("enroute", "pp_assets", "trucks", "theater_assets", "hq_engineering_level_3"):
        for field, view, anchor in (("title", subject, 5470), ("notification", body, 5475), ("checkbox", tick, 5479)):
            audit.add(f"id_{item}_{field}", view, f"{WORLD}:{anchor}", "仅在结束回合或会议时触发对应未完成检查。")
    audit.add("id_reminder_dialog_campaign_title", "reminder#scenario_name", f"{CAMPAIGN}:611", "战役会议提示的窗口标题。")
    audit.add("id_reminder_dialog_campaign_end_conference", "reminder#end_turn", f"{CAMPAIGN}:615",
              "会议分支复用原按钮，运行时改名为 end_conference。")


def _menu_calls(code):
    # The method-load contributes a callable and receiver. Track the argument
    # expression until its CALL leaves only one result, including nested calls.
    ops = list(dis.get_instructions(code))
    for i, load in enumerate(ops):
        if load.opname != "LOAD_ATTR" or load.argval not in ("add_menu_item", "add_label"):
            continue
        args = ops[i+1:i+55]
        if (len(args) >= 4 and args[0].opname == args[1].opname == "LOAD_CONST"
                and isinstance(args[1].argval, str) and args[1].argval.startswith(("id_", "idp_"))):
            for previous, op in zip(args, args[1:]):
                if op.opname in ("POP_TOP", "RETURN_VALUE") or op.opname == "LOAD_ATTR" and op.argval == load.argval:
                    break
                if (op.opname == "CALL_KW" and previous.opname == "LOAD_CONST" and isinstance(previous.argval, tuple)
                        and previous.argval[:1] == ("text",) and op.arg - len(previous.argval) == 1):
                    yield load.argval, args[1].argval, args[1].line_number or code.co_firstlineno
                    break
        stack = 2
        literals = []
        for op in ops[i+1:i+45]:
            if "JUMP" in op.opname or op.is_jump_target and literals:
                break
            if op.opname == "LOAD_CONST" and isinstance(op.argval, str) and op.argval.startswith(("id_", "idp_")):
                literals.append(op)
            stack += dis.stack_effect(op.opcode, op.arg)
            if stack <= 1:
                if op.opname == "CALL_KW" and len(literals) == 1 and previous.argval == ("text",):
                    yield load.argval, literals[0].argval, literals[0].line_number or code.co_firstlineno
                elif op.opname == "CALL_KW" and len(literals) == 1 and isinstance(previous.argval, tuple):
                    # The item templates can take these non-text positional
                    # payloads, none of which are localization IDs in these menus.
                    fields = set(previous.argval)
                    if "text" in fields and fields <= {"text", "img", "enabled", "shortcut", "signal", "value", "states"}:
                        yield load.argval, literals[0].argval, literals[0].line_number or code.co_firstlineno
                break
            previous = op


def _code_assignments_and_menus(audit):
    for tree in ("engine", "uoc2", "tools"):
        for path in sorted((audit.game / "lib" / tree).rglob("*.pyc")):
            if set(path.relative_to(audit.game / "lib").parts) & {"tests", "prep"}:
                continue
            raw = path.read_bytes()
            if not any(api in raw for api in (b"set_widget_value", b"add_menu_item", b"YAMLEdit")):
                continue
            source = path.relative_to(audit.game).as_posix()
            for code in probe.codes(probe.read_code(raw)):
                for name, key, line in _assignments(code):
                    if name.count(".") == 1 and not key.startswith(EXCLUDED):
                        for widget in audit.physical(*name.split(".")):
                            audit.add(key, widget, f"{source}:{line} · {code.co_qualname}",
                                      "程序赋值，目标窗口该节点存在时生效。保留格式参数。")
                for widget, key, line in _yaml_assignments(code):
                    if not key.startswith(EXCLUDED):
                        audit.add(key, widget, f"{source}:{line} · {code.co_qualname}",
                                  "窗口创建前对已命名节点的文字赋值。")
                if "add_menu_item" not in code.co_names:
                    continue
                css = {item for item in code.co_consts if item in ("game_main_menu.css", "options_menu.css")}
                if len(css) != 1:
                    continue
                stem, = css
                stem = stem.removesuffix(".css")
                ident = audit.generated(stem, "menu_item", "menu_item", note="含图标与快捷键栏，宽度由菜单布局分配。")
                for method, key, line in _menu_calls(code):
                    if method == "add_menu_item" and not key.startswith(EXCLUDED):
                        audit.add(key, ident, f"{source}:{line} · {code.co_qualname}", "按游戏状态和菜单选项生成。")
    ident = audit.generated("hq_menu", "force_pool_item", "menu_item",
                            note="装备名称和数量共占主标签，可能另带图标及价格栏。")
    for key, anchor in (("id_n_steps_infantry", 823), ("id_n_steps_mechanized", 825),
                        ("id_n_steps_armor", 826), ("id_equipment_infantry", 840), ("id_equipment_armor", 840)):
        audit.add(key, ident, f"{HQ}:{anchor}; {HQ}:852", "兵力池装备类别分支，传入装备类型和数量。")
    note = "结算通知把装备类别、数量、国籍与回合串合并后绘制。"
    for key, anchor in (("id_equipment_type_infantry", 1910), ("id_equipment_type_armor", 1910),
                        ("idp_n_turns_caps", 1912), ("id_transient_message_reorg", 1918)):
        audit.add(key, "transient_message#text_content", f"{WORLD}:{anchor}; lib/uoc2/main_screen/transient_ctrl.pyc:123", note)
    label = audit.generated("game_enroute_menu", "arrival_caption", "label")
    for key, anchor in (("id_deploy_now", 4085), ("id_turn_cap", 4089), ("id_deploys_on_next_turn", 4133)):
        audit.add(key, label, f"{WORLD}:{anchor}", "在途菜单按抵达回合分组，回合号带延迟。")
    group = audit.generated("main_screen_selector", "group_caption", "label.label_subgroup")
    for key, anchor in (("id_subgroup_achievements", 1245), ("id_subgroup_campaign_scenario", 1365),
                        ("id_subgroup_standalone_scenario", 1383), ("id_subgroup_test_play", 1420)):
        audit.add(key, group, f"{MAIN}:{anchor}; {MAIN}:1175", "创建列表分组，试玩组标题带当前战役名。")
    for faction in ("allies", "axis", "soviet"):
        audit.add(f"id_{faction}_victory", "victory#title", f"{WORLD}:3111", "胜利按玩家阵营拼键。")
        audit.add(f"id_{faction}_defeat_subgroup", "defeat#title", f"{WORLD}:3195", "失败按玩家阵营拼键。")
    for key in ("id_victory", "id_decisive_victory", "id_brilliant_victory"):
        audit.add(key, "victory#victory_text", f"{WORLD}:3116-3127", "独立场景显示胜利等级，战役用另一星级标签。")


def collect(game: Path, keys: set[str], controls: dict) -> tuple[dict, list[tuple], dict]:
    """Return generated controls, exact/candidate bindings and coverage metrics."""
    game = Path(game).resolve(strict=True)
    acf = (game.parents[1] / "appmanifest_809230.acf").read_text("utf8")
    if not re.search(r'"buildid"\s+"25892462"', acf):
        raise ValueError("E1 dynamic bindings require Build 25892462")
    audit = _Audit(game, keys, controls)
    sheet_items = _sheet_tips(audit)
    achievement_names = _configured(audit, sheet_items)
    _milestones_and_difficulty(audit, achievement_names)
    _hq_tips(audit)
    _theater_and_reminders(audit)
    _code_assignments_and_menus(audit)
    rows = sorted(audit.rows)
    exact = {row[0] for row in rows if len(row) == 4}
    candidates = {row[0] for row in rows if len(row) == 5}
    tooltip_keys = {key for key in keys if key.startswith(("id_tooltip_", "id_super_tooltip_", "idp_super_tooltip_", "id_footer_"))}
    used = {row[1] for row in rows}
    extra = {key: value for key, value in audit.extra.items() if key in used}
    stats = dict(branches_confirmed=len(exact), branches_candidate_only=len(candidates-exact),
                 confirmed_bindings=sum(len(row) == 4 for row in rows), candidate_bindings=sum(len(row) == 5 for row in rows),
                 tooltip_branch_count=len(tooltip_keys), tooltip_branches_confirmed=len(tooltip_keys&exact),
                 tooltip_branches_without_confirmed=sorted(tooltip_keys-exact), generated_controls=len(extra),
                 **audit.routes)
    return extra, rows, stats
