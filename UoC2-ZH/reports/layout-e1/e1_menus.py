"""Link the menus catalogue to generated labels and selected-value controls."""
from collections import defaultdict
import dis
from pathlib import Path
import re

import e1_inputs
import probe


MAIN = "lib/uoc2/main_screen/ctrl.pyc"
CAMPAIGN = "lib/uoc2/main_screen/campaign_ctrl.pyc"
WORLD = "lib/uoc2/game_world/ctrl.pyc"
OPTIONS = "lib/uoc2/main_screen/opt_ctrl.pyc"
SETTINGS = "lib/uoc2/settings.pyc"
CSS = "base/config/ui/css/"


class _Menus:
    def __init__(self, game, keys, controls):
        self.game = game
        self.keys = keys
        self.controls = controls
        self.extra = {}
        self.bindings = set()
        self.modules = {}

    def code(self, path, name):
        if path not in self.modules:
            self.modules[path] = {c.co_name: c for c in probe.codes(probe.read_code((self.game / path).read_bytes()))}
        return self.modules[path][name]

    def add(self, key, control, source, condition):
        if key in self.keys and (control in self.controls or control in self.extra):
            self.bindings.add((key, control, source, condition))

    def generated(self, ident, css, selector, *, note):
        if ident in self.controls or ident in self.extra:
            return ident
        source = CSS + css + ".css"
        text = (self.game / "_packages" / source).read_text("utf8")
        block = re.search(r"(?m)^\s*" + re.escape(selector) + r"\s*\{([^{}]*)\}", text)
        if not block:
            raise ValueError(f"Missing menu style {source} {selector}")
        fields = dict(re.findall(r"([a-z-]+)\s*:\s*([^;]+);", block[1]))
        inherited = re.fullmatch(r"(\d+)px\s+([\w-]+)", fields.get("font", ""))
        size = int(fields["font-size"].removesuffix("px")) if "font-size" in fields else int(inherited[1])
        family = inherited[2] if inherited else "LiberationSerif"
        width = int(fields["width"].removesuffix("px"))*150//100 if "width" in fields else None
        line = text.count("\n", 0, block.start(1)) + 1
        self.extra[ident] = dict(family=family, weight=fields.get("font-weight", "normal"),
                                 size=size, px=size*150//100, width=width, wrap="single_line",
                                 source=f"{source}:{line} · {selector}; {CSS}shared.css:2", note=note)
        return ident

    def literals(self, path, name, *, first=None, last=None):
        return [(op.argval, op.line_number or first or 1) for op in dis.get_instructions(self.code(path, name))
                if op.opname == "LOAD_CONST" and isinstance(op.argval, str)
                and (first is None or (op.line_number or first) >= first)
                and (last is None or (op.line_number or last) <= last)]


def _const_block(code, name):
    """Find the literal argument group that builds a named compiled constant."""
    ops = list(dis.get_instructions(code))
    index, = (i for i, op in enumerate(ops) if op.opname == "STORE_NAME" and op.argval == name)
    return ops[index-3:index]


def _hotkeys(menus):
    settings = menus.code(SETTINGS, "<module>")
    opts = menus.code(OPTIONS, "OptCtrl")
    limit = _const_block(opts, "HOTKEYS_PER_PANE")[-1].argval
    if type(limit) is not int or limit <= 0:
        raise ValueError("Missing settings hotkey page limit")
    by_line = defaultdict(list)
    for op in dis.get_instructions(settings):
        if op.opname == "LOAD_CONST" and isinstance(op.argval, str):
            by_line[op.line_number].append(op.argval)
    scopes = (("game", 123, 158), ("scenario_editor", 169, 175))
    for scope, start, stop in scopes:
        if by_line[start][:1] != [scope]:
            raise ValueError("Settings hotkey table moved")
        for index, line in enumerate(range(start+1, stop+1)):
            name, = by_line[line]
            if scope == "scenario_editor":
                page, anchor = 3, 530
            else:
                page, anchor = (1, 493) if index < limit else (2, 513)
            ident = menus.generated(f"options_controls{page}#hotkey_action_label", "options", "#content label",
                                     note="双列中的行标签。右侧动作名称和同排热键输入框共享可用宽度。")
            menus.add("id_hotkey_"+name, ident, f"{SETTINGS}:{line}; {OPTIONS}:{anchor}",
                      "原版定义的热键动作顺序。按分页条件生成标签，键帽为另一控件。")


def _settings(menus):
    item = menus.generated("options_menu#setting_item", "options_menu", "menu_item",
                           note="下拉菜单项目文字，宽度随菜单、图标、快捷键栏和文本而定。")

    def option(key, pane, widget, line, context, selected_line=None):
        menus.add(key, item, f"{OPTIONS}:{line}; {OPTIONS}:181", f"打开{context}下拉列表。")
        menus.add(key, f"options_{pane}#{widget}", f"{OPTIONS}:{selected_line or line}", f"{context}选择该值时显示在按钮中。")

    option("id_unlimited", "general", "fps_limit", 219, "帧率上限", 213)
    for lang in sorted({path.parent.name for path in (menus.game / "_packages").glob("*/localization/*/strings.yml")}):
        option("id_"+lang, "general", "language_menu", 228, "界面语言", 224)
    for key in ("off", "protanope", "deuteranope", "tritanope"):
        option("id_"+key, "general", "colorblind_menu", 238, "色觉校正", 234)
    for key, line in menus.literals(OPTIONS, "_init_video", first=678, last=683):
        if key.startswith("id_"):
            option(key, "video", "preset_menu", line, "画质预设", 686)
    for key, line in menus.literals(OPTIONS, "_init_video", first=692, last=696):
        if key.startswith("id_"):
            option(key, "video", "smoothing_menu", line, "抗锯齿", 709)
    quality, = (op.argval for op in _const_block(menus.code(OPTIONS, "OptCtrl"), "QUALITIES") if op.opname == "LOAD_CONST")
    for key in quality[:3]:
        option(key, "video", "texture_quality_menu", 716, "纹理质量", 720)
        option(key, "video", "terrain_quality_menu", 740, "地形质量", 744)
    option("id_off", "video", "shadow_quality_menu", 752, "阴影质量", 758)


def _main_selectors(menus):
    group = menus.generated("main_screen_selector#group_caption", "main_screen_selector", "label.label_subgroup",
                            note="运行时生成的栏目标题。")
    methods = ("_cr_prepare_credits_selectors", "_cr_prepare_new_campaign_game_selectors",
               "_cr_prepare_continue_selectors", "_cr_prepare_tutorial_selectors",
               "_cr_prepare_scenario_editor_selectors", "_cr_prepare_map_editor_selectors")
    for method in methods:
        for key, line in menus.literals(MAIN, method):
            if key.startswith("id_subgroup_"):
                menus.add(key, group, f"{MAIN}:{line}; {MAIN}:1175", "相应选择页有条目时生成栏目标题。")
    role = menus.generated("main_screen_selector#credit_role", "main_screen_selector", "label.credit_label",
                           note="制作人员主栏，角色与姓名分别绘制。")
    contributor = menus.generated("main_screen_selector#contributor_role", "main_screen_selector", "label.contributor_label",
                                  note="角色串与姓名合成同一行，角色位于括号中。")
    module = menus.code(MAIN, "<module>")
    roles, = (op.argval for op in _const_block(module, "CREDITS_MAIN") if isinstance(op.argval, tuple))
    for title in roles:
        menus.add("id_credits_"+title, role, f"{MAIN}:98; {MAIN}:1295; {MAIN}:1212", "制作人员主栏角色。")
    for name, line in (("CREDITS_OTHER", 1303), ("CREDITS_LOC", 1312)):
        rows, = (op.argval for op in _const_block(module, name) if op.opname == "LOAD_CONST")
        for _, title in rows:
            menus.add(title, contributor, f"{MAIN}:{line}; {MAIN}:1217", "支持或本地化名单中的括号角色。")
    button = menus.generated("main_screen_selector#selector_button", "shared", "button",
                             note="列表按钮文字。选择页 CSS 将文字左右外边距缩至 2 个设计像素。")
    for method, names in (("_cr_prepare_tutorial_selectors", ("id_continue_tutorial", "id_start_over", "id_start_tutorial")),
                          ("_cr_prepare_scenario_editor_selectors", ("id_new_standalone", "id_new_in_campaign")),
                          ("_cr_prepare_map_editor_selectors", ("id_new_map", "id_edit_map"))):
        for key, line in menus.literals(MAIN, method):
            if key in names:
                menus.add(key, button, f"{MAIN}:{line}; {MAIN}:1220", "选择页按钮随已有进度和可编辑项目状态生成。")


def _dialogs(menus):
    calls = {MAIN: ("slot_new_map_ok", "slot_ok__main_dialog_new_scenario", "_cr_prepare_continue_selectors",
                    "_cr_new_game", "_cr_setup_campaign"),
             WORLD: ("_cr_save_as",), CAMPAIGN: ("_cr_save_as",),
             OPTIONS: ("slot_ignore_system_ui_scaling", "slot_apply_resolution"),
             "lib/uoc2/scenario_editor/ctrl.pyc": ("_save",)}
    for path, methods in calls.items():
        for name in methods:
            for key, line in menus.literals(path, name):
                if key.startswith("id_wrn_"):
                    menus.add(key, "warning_dialog#label", f"{path}:{line}; {path}:_cr_warning_dialog; {MAIN}:2335",
                              "相应菜单验证失败时显示警告正文，部分分支传入文件名或数值。")
    for key, file, line in (("id_restart_segment", MAIN, 2034), ("id_restart_scenario", MAIN, 2079),
                           ("id_surrender_campaign", WORLD, 4804), ("id_surrender_scenario", WORLD, 4805)):
        menus.add(key, "dialog_confirm#confirmation_text", f"{file}:{line}", "选中相应菜单动作后出现确认正文。")
    variant = "main_dialog_new_game#default_variant_radio"
    menus.extra[variant] = dict(family="LiberationSerif", weight="normal", size=14, px=21,
                                width=None, wrap="single_line", source=f"{CSS}shared.css:124; {MAIN}:892",
                                note="运行时为默认变体增加的单选框，文字和圆形图标并排。")
    menus.add("id_default_variant", variant, f"{MAIN}:892", "选择带变体的战役关卡时插入默认选项。")
    menus.add("id_subtitle_campaign", "main_dialog_new_scenario#subtitle", f"{MAIN}:587", "创建战役内关卡的副标题，传入战役名。")
    for key in ("id_primaries_taken", "id_scenario_completed"):
        menus.add(key, "victory#star_text", f"{WORLD}:3134–3138", "结算结果选择标签并按等级重命名。")
    for faction in ("allies", "axis", "soviet"):
        menus.add("id_faction_turn_"+faction, "hotseat_turn_dialog#turn", f"{WORLD}:375–380",
                  "同机接手时，以实际行动阵营生成交接提示。")

    detail = menus.generated("game_hq_upgrade#upgrade_description", "shared", "window",
                             note="窗口默认字号。说明置于单个 100 设计像素宽的升级栏，文字本身无固定宽。")
    for name in ("cp_upgrade", "prestige", "paid_specialization", "free_specialization"):
        menus.add("id_game_hq_upgrade_desc_"+name, detail,
                  f"{WORLD}:4486; {WORLD}:4503; {WORLD}:4519; {CSS}game_hq_upgrade.css:26",
                  "升级窗口按实际可选升级类型列说明。")
    buy = menus.generated("game_hq_upgrade#upgrade_buy_button", "game_hq_upgrade", "div.upgrade_buy_div button",
                          note="免费和声望价格走同一按钮，图形背景由自定义部件绘制。")
    menus.add("id_game_hq_upgrade_free", buy, f"{WORLD}:4524–4535", "对应升级没有声望费用时。")
    menus.add("id_hq_upgrade_available", "message#text_content", f"{WORLD}:1193; lib/uoc2/common/msg_ctrl.pyc:302",
              "升级可用时投递消息，传入司令部短名。")
    for front in sorted({path.name for path in (menus.game / "_packages").glob("*/data/campaigns/*.usc/fronts/*")
                         if path.is_dir()}):
        menus.add("id_skipped_scenarios_"+front, "warning_dialog#label", f"{CAMPAIGN}:822–826",
                  "战线跳过关卡且存在相应词条时出现，传入声望和分数。")


def collect(game: Path, keys: set[str], controls: dict) -> tuple[dict, list[tuple], dict]:
    """Return menu-only bindings, with physical slots also accepted from E1 dynamic."""
    index, _ = e1_inputs.read_trace()
    keys = {key for key in keys if index["keys"].get(key, {}).get("module") == "menus"}
    menus = _Menus(Path(game), keys, controls)
    _hotkeys(menus)
    _settings(menus)
    _main_selectors(menus)
    _dialogs(menus)
    rows = sorted(menus.bindings)
    bound = {row[0] for row in rows}
    used = {row[1] for row in rows}
    extra = {key: v for key, v in menus.extra.items() if key in used}
    return extra, rows, dict(menu_keys=len(keys), bound_keys=len(bound), bindings=len(rows),
                             generated_controls=len(extra), hotkey_keys=sum(k.startswith("id_hotkey_") for k in bound))
