"""Stock window declarations and direct YAML text on Build 25892462."""

from collections import Counter
from hashlib import sha256
from importlib.util import MAGIC_NUMBER
from io import BytesIO
import marshal
import os
from pathlib import Path
from types import CodeType, SimpleNamespace as NS


HERE = Path(__file__).resolve().parent
CONFIG = "_packages/base/config/"
CSS = CONFIG + "ui/css/"
YML = CONFIG + "ui/yml/"
RESEARCH = Path(os.environ.get("UOC2_RESEARCH", HERE.parents[3] / "uoc2-zh-dynamic-font-feasibility")).resolve()
ADAPTER = RESEARCH / "UoC2-ZH/reports/dynamic-font-feasibility/d3/d3_css.py"
ADAPTER_SHA = "16e1bc219ff9de778647c3ba38bc5dbcee45f35b3f5f9605efe68a3bfade9116"
SCALES = (100, 150, 200)
LANGUAGES = ("chi", "eng", "ger", "rus")
BOX = ("width", "min-width", "max-width", "height", "min-height", "max-height",
       "padding-left", "padding-right", "padding-top", "padding-bottom",
       "text-align", "white-space")
FONT = ("font-family", "font-weight", "font-size", "font-style")


# Route exceptions established at the caller. Same-stem files are otherwise
# inventory candidates unless a concrete call site confirms the pairing.
_GROUPS = (
    ("gamebar", "gamebar gamebar_deployment gamebar_history gamebar_nonphasing",
     "uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_gamebar:3455–3468"),
    ("options", "options_audio options_bg options_controls1 options_controls2 options_controls3 options_gameplay options_general options_reminders options_video",
     "uoc2/main_screen/opt_ctrl.pyc:OptCtrl._show_bg/_show_content"),
    ("campaign_bar", "campaign_bar_segment campaign_bar_conference", "uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_campaign_bar"),
    ("hq_menu", "hq_menu hq_menu_brass hq_menu_titled_allies hq_menu_titled_axis hq_menu_titled_brass hq_menu_titled_neutral hq_menu_titled_soviet",
     "uoc2/game_world/hq_ctrl.pyc:HQCtrl._create_menu_ctrl:443–447,509–792; lib/engine/ui/menu.pyc:Menu.add_menu_window:65–92"),
    ("edit_entity", "ai_hints edit_campaign edit_env edit_hq edit_lci edit_objective edit_para_plane edit_scenario edit_supply_source edit_theater_assets edit_unit",
     "uoc2/scenario_editor/edit_ctrl.pyc:EditCtrl._init_window/_init_ai_hints_window/_init_edit_theater_assets_window"),
    ("edit_entity", "edit_cities_name", "uoc2/map_editor/ctrl.pyc:MapEditorCtrl._show_edit_cities_name"),
    ("env", "env_fog env_post env_sun env_water", "uoc2/common/env_ctrl.pyc:EnvCtrl._create_window"),
    ("tooltip_hq_action", "tooltip_theater", "uoc2/game_world/theater_ctrl.pyc:TheaterCtrl._theater_tooltip"),
    ("dialog", "warning_dialog", "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_warning_dialog"),
    ("save_changes", "exit_game", "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_debug_end_game_dialog"),
)
_ROUTES = {stem: [(css, "", "lib/" + ref)] for css, names, ref in _GROUPS for stem in names.split()}
_CALLS = {
    "defeat": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_end_game_dialog:3191–3197",
    "dialog": "uoc2/scenario_editor/edit_ctrl.pyc:EditCtrl._cr_confirm_dialog:1494–1500",
    "exit_game_campaign": "uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._cr_debug_end_game_dialog:2673–2690",
    "game_hq_upgrade": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_hq_upgrade_dialog:4477,4536",
    "hotseat_turn_dialog": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_end_turn:376–380",
    "main_bg": "uoc2/main_screen/ctrl.pyc:MainScreenCtrl._show_main:308–309",
    "main_dialog_new_scenario": "uoc2/main_screen/ctrl.pyc:MainScreenCtrl._show_main_dialog_new_scenario:578–579",
    "main_screen": "uoc2/main_screen/ctrl.pyc:MainScreenCtrl._show_main:319–327",
    "message": "uoc2/common/msg_ctrl.pyc:MessageCtrl._drop_message:295,306–307",
    "reminder": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_show_reminder_dialog:5427–5434; lib/uoc2/main_screen/campaign_ctrl.pyc:607–630",
    "save_changes": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_save_changes_dialog:2705",
    "scbar": "uoc2/scenario_editor/ctrl.pyc:ScenarioEditorCtrl.on_enter__active:152–153,slot_window_resized:696–697",
    "scenario_editor_toolbox": "uoc2/scenario_editor/ctrl.pyc:ScenarioEditorCtrl.on_enter__active:144–145,slot_window_resized:687–688",
    "tooltip_enroute_hq": "uoc2/game_world/ctrl.pyc:GameWorldCtrl.slot_enroute_menu_tooltip:4200,4228–4229",
    "tooltip_enroute_unit": "uoc2/game_world/ctrl.pyc:GameWorldCtrl.slot_enroute_menu_tooltip:4189,4194–4195",
    "tooltip_hq_menu_eq_armor": "uoc2/game_world/hq_ctrl.pyc:HQCtrl.slot_tooltip_hq_menu:1202,1224–1225",
    "tooltip_hq_menu_eq_infantry": "uoc2/game_world/hq_ctrl.pyc:HQCtrl.slot_tooltip_hq_menu:1181,1199–1200",
    "transient_message": "uoc2/main_screen/transient_ctrl.pyc:TransientCtrl.message:123,128–130",
    "victory": "uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_end_game_dialog:3107,3164",
}
_ROUTES.update({stem: [(stem, "", "lib/" + ref)] for stem, ref in _CALLS.items()})
_ROUTES.update({
    "tutorial_bg": [("tutorial", "", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_tutorial_bg"),
                    ("tutorial_campaign", "campaign", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_tutorial_bg")],
    "tutorial_scripted": [("tutorial_scripted", "", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_scripted_tutorial_content"),
                          ("tutorial_scripted_campaign", "campaign", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_scripted_tutorial_content")],
    "dialog_confirm": [("dialog_confirm", "", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_surrender"),
                       ("dialog_one_more_turn", "observer", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_observer_ai")],
    "banner": [(f"banner_{kind}_view", kind if kind != "info" else "",
                "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._show_banner") for kind in ("info", "action")],
    "transient_ding": [(f"transient_ding_{kind}", kind if kind != "neutral" else "",
                        "lib/uoc2/main_screen/transient_ctrl.pyc:TransientCtrl.ding")
                       for kind in ("neutral", "positive", "negative")],
    "briefing": [("briefing", "", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._cr_show_briefing")],
    "campaign_sidebar_game": [("campaign_sidebar_game", "", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_campaign_sidebar_game")],
    "campaign_sidebar_strategic": [("campaign_sidebar_strategic", "", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_campaign_sidebar_strategic")],
    "campaign_sidebar_front": [("campaign_sidebar_front", "", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._show_campaign_sidebar_front")],
    "campaign_hqs": [("campaign_hqs", "", "lib/uoc2/main_screen/campaign_ctrl.pyc:CampaignCtrl._create_campaign_hqs")],
    "hq_sheet": [("hq_sheet", "", "lib/uoc2/game_world/hq_ctrl.pyc:HQCtrl._create_sheet")],
    "game_enroute_menu": [("game_enroute_menu", "", "lib/uoc2/game_world/ctrl.pyc:GameWorldCtrl._create_enroute_menu_ctrl")],
    "add_menu": [("add_menu", "", "lib/uoc2/scenario_editor/ctrl.pyc:976–1004 + lib/engine/ui/menu.pyc:42–46,149–159")],
    "tooltip_card": [("tooltip_card", "", "lib/uoc2/common/deck_ctrl.pyc:DeckCtrl._set_tooltip")],
})


def _native(game):
    # Share the audited bytecode sandbox with D3. Load only an exact adapter
    # revision, with its own __file__, independent of import order/sys.path.
    raw = ADAPTER.read_bytes()
    if sha256(raw).hexdigest() != ADAPTER_SHA:
        raise ValueError("E1 requires the pinned D3 native CSS adapter")
    adapter = NS(__name__="e1_pinned_d3_css", __file__=str(ADAPTER))
    exec(compile(raw, str(ADAPTER), "exec"), vars(adapter))
    data = {}
    for path, sha in adapter._INPUTS.items():
        if path.startswith("lib/") or path.endswith(("shared.css", "ui_scaling.yml", "stub_defaults.yml", "stub_shorthands.yml")):
            content = (game / path).read_bytes()
            if sha256(content).hexdigest() != sha or path.endswith(".pyc") and content[:4] != MAGIC_NUMBER:
                raise ValueError(f"Unexpected Build 25892462/Python input {path}")
            data[path] = content
    mod, _ = adapter._css_modules(data)
    yaml = adapter.yaml
    mod.set_default_css(BytesIO(data[CSS + "shared.css"]))
    conf = yaml.safe_load(data[CONFIG + "ui_scaling.yml"])
    mod.UI_SCALING_CONF = NS(enabled=frozenset(conf["enabled"]))
    code = marshal.loads(data["lib/engine/ui/builder.pyc"][16:])
    builder = next(c for c in code.co_consts if isinstance(c, CodeType) and c.co_name == "Builder")
    shorthands = yaml.safe_load(data[YML + "stub_shorthands.yml"])
    defaults = yaml.safe_load(data[YML + "stub_defaults.yml"])
    stubs = NS(
        _widgets={d["type"] for d in shorthands}, _kwargs={},
        _stub_defaults={(d["type"], None): {k: v for k, v in d.items() if k != "type"} for d in defaults},
        _stub_shorthands={(d["type"], None): [NS(**({"stub_property": None} | s)) for s in d["shorthands"]]
                          for d in shorthands},
    )
    substitute = adapter._method(builder, "_substitute", SimpleNamespace=NS)
    files = {p.name: (p.relative_to(game).as_posix(), p.read_bytes()) for p in sorted((game / CSS).glob("*.css"))}

    def lookup(name):
        if name in files:
            path, raw = files[name]
            stream = BytesIO(raw)
            stream.name = path
            return stream
        return None

    load = adapter._method(builder, "_load_css", ui=NS(paths=NS(ui_css_dir_abs=lookup)),
                           CSS=mod.CSS, get_ui_scaling_conf=mod.get_ui_scaling_conf)
    return NS(node=mod.CssNode, yaml=yaml, stubs=stubs, substitute=substitute, load=load, files=files)


def _fields(node):
    return {key.value: value for key, value in node.value}


def _record(yaml, source, mark, address=()):
    fields = _fields(mark)
    raw = dict(source)
    children = raw.pop("children", None) or []
    values = {k: fields[k] for k in fields if k != "children" and isinstance(fields[k], yaml.ScalarNode)}
    if "kwargs" in fields and isinstance(fields["kwargs"], yaml.MappingNode):
        values.update({k: v for k, v in _fields(fields["kwargs"]).items() if isinstance(v, yaml.ScalarNode)})
    entries = [(k, v.value, v.start_mark.line + 1) for k, v in values.items()
               if v.tag == "tag:yaml.org,2002:str"]
    records = [_record(yaml, value, child, address + (i,))
               for i, (value, child) in enumerate(zip(children, fields["children"].value if children else (), strict=True))]
    return NS(raw=raw, address=address, line=mark.start_mark.line + 1, entries=entries, children=records, synthetic=None)


def _walk(record):
    yield record
    for child in record.children:
        yield from _walk(child)


def _literal_pairs(game, stems, css_files):
    """Find single YML/CSS pairs used in functions with UI constructor calls."""
    wanted = {stem + ".yml": stem for stem in stems}

    def codes(code):
        yield code
        for child in code.co_consts:
            if isinstance(child, CodeType):
                yield from codes(child)

    result = {}
    for pkg in ("lib/uoc2", "lib/engine/ui"):
        for file in sorted((game / pkg).rglob("*.pyc")):
            raw = file.read_bytes()
            if raw[:4] != MAGIC_NUMBER:
                continue
            for fn in codes(marshal.loads(raw[16:])):
                if not {"create_window", "TooltipInfo", "Menu"}.intersection(fn.co_names):
                    continue
                names = {value for value in fn.co_consts if isinstance(value, str)}
                source, styles = names & wanted.keys(), names & css_files.keys()
                if len(source) == len(styles) == 1:
                    yml, = source
                    css, = styles
                    stem = wanted[yml]
                    if css == stem + ".css":
                        result.setdefault(stem, f"{file.relative_to(game).as_posix()}:{fn.co_qualname}:{fn.co_firstlineno}")
    return result


def _synthetic(record, stem, evidence):
    hq_title = stem.startswith("hq_menu_titled_")
    hotkey = stem in ("options_controls1","options_controls2","options_controls3")
    campaign_bar = stem in ("campaign_bar_segment","campaign_bar_conference")
    if not (hq_title or hotkey or campaign_bar) and stem not in {
                                    "campaign_hq_upgrade", "tutorial_scripted", "game_enroute_menu", "add_menu", "campaign_hqs",
                                    "campaign_sidebar_game", "campaign_sidebar_strategic", "campaign_sidebar_front"}:
        return

    def named(name):
        return next(r for r in _walk(record) if r.raw.get("name") == name)

    def append(parent, raw):
        child = NS(raw=raw, address=parent.address + (len(parent.children),), line=parent.line,
                   entries=[], children=[], synthetic=evidence)
        parent.children.append(child)
        return child

    if hotkey:
        row = append(named("left_div"), {"type":"div","classes":"hotkey_row"})
        append(row, {"type":"hotkey_entry","name":"binding_input","text":"        "})
        return
    if campaign_bar:
        for name in ("view_front", "main_map"):
            append(named("all_fronts_div"), {"type":"button","classes":"map_button","name":name,"img":"","text":""})
        return
    if stem == "campaign_hq_upgrade":
        # CampaignCtrl._create_hq_upgrade, two mutually exclusive fixed-range variants.
        for key in ("range_heading_label_fixed", "range_heading_label_sub"):
            append(named("range_heading"), {"type":"label", "name":key, "text":"",
                                            "classes": key if key.endswith("_sub") else None})
        return
    if hq_title:
        title, content = named("titlebar"), named("content")
        for parent, name in ((title, "titlebar_label_1"), (title, "titlebar_label_2"), (content, "label_subgroup")):
            append(parent, {"type": "label", "name": name, "text": "",
                            "classes": "brass" if stem == "hq_menu_titled_brass" else None})
        return
    if stem.startswith("campaign_sidebar_"):
        if stem == "campaign_sidebar_game":
            append(named("hq_names_div_1"), {"type": "label", "name": "hq_name_label",
                                              "classes": "hq_name_label", "text": ""})
        candidates = [r for r in _walk(record) if "objective_list" in (r.raw.get("classes") or "").split()]
        for i, parent in enumerate(candidates):
            name = "objective_desc" if i == 0 else f"objective_desc_{parent.raw.get('name', i)}"
            row = append(parent, {"type": "div", "classes": "objective_row"})
            token = {"type": "label", "classes": "objective_token", "img": ""}
            append(row, token if stem != "campaign_sidebar_strategic" else {"type": "label", "img": ""})
            append(row, {"type": "label", "name": name, "classes": "objective_desc", "text": ""})
        return
    content = named("content")
    if stem == "campaign_hqs":
        front = append(content, {"type": "div", "classes": "front_div"})
        append(front, {"type": "label", "name": "label_subgroup", "classes": "label_subgroup", "text": ""})
        append(front, {"type": "separator"})
        rows = append(front, {"type": "div"})
        append(rows, {"type": "tool_button", "name": "hq_button", "text": "", "img": ""})
    elif stem == "game_enroute_menu":
        append(content, {"type": "menu_item", "name": "enroute_item", "text": ""})
    elif stem == "add_menu":
        append(content, {"type": "menu_item", "name": "unit_types_item", "text": ""})
    else:
        append(content, {"type": "multiline", "name": "main_text", "classes": "main_text"})
        for name in ("orders", "tips"):
            group = append(content, {"type": "div", "name": name + "_div", "classes": "subgroup_div"})
            append(group, {"type": "label", "name": name + "_heading", "classes": "subgroup " + name, "text": ""})
            append(group, {"type": "multiline", "name": name + "_text", "classes": name})


def _control_keys(record, stem, suffix):
    names = Counter(r.raw.get("name") for r in _walk(record) if r.address)
    ids = {}
    for r in _walk(record):
        name = r.raw.get("name")
        at = ".".join(map(str, r.address))
        label = name if names[name] == 1 else f"{name}@{at}"
        if not name:
            label = "@" + at
        if not r.address:
            label = "@root"
        ids[r.address] = f"{stem}#{label}" + (f"@{suffix}" if suffix else "")
    return ids


def _tree(rt, record, stem, suffix):
    ids = _control_keys(record, stem, suffix)
    nodes = {}

    def create(r):
        props = r.raw.copy()
        if not props.get("name"):
            props["name"] = "e1_node_" + "_".join(map(str, r.address))
        key = ids[r.address]
        item = NS(**({"classes": None, "children": None, "kwargs": None} | props))
        initial = [NS(**({"name": None} | child.raw)) for child in r.children]
        item.children = initial.copy() or None
        rt.substitute(rt.stubs, item)
        node = rt.node(item.type, item.name, item.type, item.classes)
        entry = NS(node=node, text=node, record=r, stub=False, conditional=False)
        nodes[key] = entry
        for child in r.children:
            node.add_child(create(child))
        added = item.children[len(initial):] if item.children else []
        if item.type in rt.stubs._widgets and not any(c.type == "text" and c.name == "text" for c in added + initial):
            # Locale-bearing labels are often populated in YAMLEdit before
            # construction. Expose a conditional template for these stubs.
            if any(s.name == "text" for s in rt.stubs._stub_shorthands[item.type, None]):
                added.append(NS(type="text", name="text", classes=None, optional=True))
                entry.conditional = True
        for child in added:
            stub = rt.node(child.type, child.name, child.type, child.classes)
            node.add_child(stub)
            nodes[key + "/" + child.name] = NS(node=stub, text=stub, record=r, stub=True,
                                               conditional=getattr(child, "optional", False))
            if child.type == "text" and child.name == "text":
                entry.text = stub
        for original, css_node in zip(initial, node.children):
            if original.type == "text" and getattr(original, "name", None) == "text":
                entry.text = css_node
        return node

    return create(record), nodes


def _values(entry, state):
    node, text = entry.node, entry.text
    family, weight, size, style = (text.get_property(prop, state) for prop in FONT)
    fields = {prop.replace("-", "_"): node.get_property(prop, state, use_fallback=False) for prop in BOX}
    if text is not node:
        fields["text_width"] = text.get_property("width", state, use_fallback=False)
        fields["text_padding"] = [text.get_property(prop, state, default=0) for prop in BOX[6:10]]
    if node.element_type == "multiline":
        wrap = "native_multiline"
    elif text.element_type == "text" or node.element_type == "decimal_label":
        wrap = "single_line"
    else:
        wrap = None
    return {"family": family, "weight": weight, "px": size, "font_style": style, "wrap": wrap,
            "natural_wrap_width": fields["width"] if wrap == "native_multiline" else None,
            "available_width": None, **fields}


def _cascade(rt, record, stem, suffix, css, language, scale):
    styles, actual_scale = rt.load(css + ".css", scale, language)
    if styles.errors:
        raise ValueError(f"Native CSS returned parse errors in {css}: {styles.errors}")
    root, nodes = _tree(rt, record, stem, suffix)
    root._ui_scale = actual_scale or 100
    styles.apply_style(root)
    result = {}
    for key, entry in nodes.items():
        base = _values(entry, None)
        states = {}
        for state in sorted(entry.node._css_states.keys() | entry.text._css_states.keys()):
            changed = {k: v for k, v in _values(entry, state).items() if base[k] != v}
            if changed:
                states[state] = changed
        result[key] = base | {"states": states, "scale_applied": root._ui_scale}
    return nodes, result, [f.name for f in styles.filenames if f is not None]


def _route(rt, record, stem, suffix, css, evidence, yml, keys):
    filename = css + ".css"
    scales, language_routes = {}, {}
    for scale in SCALES:
        nodes, result, selected = _cascade(rt, record, stem, suffix, css, "chi", scale)
        scales[str(scale)] = result
    language_routes["chi"] = selected
    by_language = {}
    for lang in LANGUAGES[1:]:
        base = [rt.files[filename][0]] if filename in rt.files else []
        overlay = css + f"_{lang}.css"
        language_routes[lang] = base + ([rt.files[overlay][0]] if overlay in rt.files else [])
        if language_routes[lang] != selected:
            _, by_language[lang], observed = _cascade(rt, record, stem, suffix, css, lang, 150)
            if observed != language_routes[lang]:
                raise ValueError(f"Unexpected selected CSS for {css}/{lang}")
    controls, binds = {}, []
    ids = _control_keys(record, stem, suffix)
    for key, entry in nodes.items():
        r = entry.record
        sizes = {scale: by_key[key] for scale, by_key in scales.items()}
        values = sizes["150"]
        kwargs = r.raw.get("kwargs") or {}
        notes = ["仅静态级联。原生布局、替换文本和运行状态可改变可用宽度。"]
        if evidence is None:
            notes.append("同名 CSS 静态配对，无调用点证明。")
        if r.synthetic:
            notes.append("按控制器创建的类型和类复建。运行时名称、条件与宽度另核。")
        elif entry.conditional:
            notes.append("YML 未设置此文字 stub。参数适用于创建后的模板。")
        controls[key] = values | {
            "size": sizes["100"]["px"], "scales": sizes,
            "parent": ids[r.address] if entry.stub else ids.get(r.address[:-1]) if r.address else None,
            "source": f"{yml}:{r.line}" + (f" + {r.synthetic}" if r.synthetic else ""),
            "note": " ".join(notes), "type": entry.node.element_type,
            "name": r.raw.get("name"), "classes": entry.node.classes,
            "line_limit": r.raw.get("lines", kwargs.get("lines")) if values["wrap"] == "native_multiline" else None,
            "css_files": [CSS + "shared.css", *selected],
            "css_route_source": evidence, "language_override_chi": css + "_chi.css" in rt.files,
            "languages_150": {lang: {k: v for k, v in alternatives[key].items() if values[k] != v}
                              for lang, alternatives in by_language.items()},
        }
        if r.synthetic or entry.stub:
            continue
        shorthand = {s.name for s in rt.stubs._stub_shorthands.get((entry.node.element_type, None), ())
                     if s.type == "text"}
        if entry.node.element_type in {"text", "multiline"}:
            shorthand.add("text")
        for field, value, line in r.entries:
            if value in keys and field in shorthand:
                target = key + "/" + field if field != "text" and key + "/" + field in nodes else key
                condition = f"YAML {field} 初值，运行时可覆盖" + (f"。CSS 路由 {suffix}" if suffix else "")
                binds.append((value, target, f"{yml}:{line}", condition))
    return controls, binds, language_routes


def _missing(record, stem, suffix, yml, keys, reason):
    """Still enumerate exact declarations when the CSS route lacks evidence."""
    ids = _control_keys(record, stem, suffix)
    controls, binds = {}, []
    for r in _walk(record):
        name = r.raw.get("name")
        key = ids[r.address]
        controls[key] = dict(family=None, weight=None, size=None, px=None, width=None, wrap=None,
                             type=r.raw["type"], name=name, source=f"{yml}:{r.line}", note=reason)
        for field, value, line in r.entries:
            if value in keys and field == "text" and r.raw["type"] in {
                "text", "multiline", "label", "message_label", "button", "tool_button", "menu_item",
                "menu_button", "checkbox", "radio", "entry", "hotkey_entry",
            }:
                binds.append((value, key, f"{yml}:{line}", "YAML text 初值，CSS 未证实"))
    return controls, binds


def collect(game: Path, keys: set[str]) -> tuple[dict, list, dict]:
    """Return stock controls, direct literal bindings and reproducible counts."""
    game = Path(game).resolve(strict=True)
    rt = _native(game)
    yaml = rt.yaml
    controls, binds, routes, gaps = {}, [], {}, {}
    inventory = [file for file in sorted((game / YML).glob("*.yml"))
                 if file.stem not in {"stub_shorthands", "stub_defaults"}]
    pairs = _literal_pairs(game, [f.stem for f in inventory], rt.files)
    fingerprints = {path: sha256(raw).hexdigest() for path, raw in rt.files.values()}
    for file in inventory:
        raw = file.read_bytes()
        yml = file.relative_to(game).as_posix()
        fingerprints[yml] = sha256(raw).hexdigest()
        document = yaml.safe_load(raw)
        if not isinstance(document, dict) or document.get("type") != "window":
            gaps[yml] = "不属于可独立构造的窗口模板"
            continue
        selected = _ROUTES.get(file.stem, [(file.stem, "", pairs.get(file.stem))]
                               if file.stem + ".css" in rt.files else [])
        if not selected:
            gaps[yml] = "未确定 CSS 文件或无 CSS 的调用路径"
            selected = [(None, "", None)]
        for css, suffix, evidence in selected:
            record = _record(yaml, document, yaml.compose(raw))
            if evidence:
                _synthetic(record, file.stem, evidence)
            if css is None:
                found, rows = _missing(record, file.stem, suffix, yml, keys, gaps[yml])
            else:
                try:
                    found, rows, languages = _route(rt, record, file.stem, suffix, css, evidence, yml, keys)
                except ValueError as exc:
                    issue = f"原生 CSS 回放未完成。{exc}"
                    gaps[yml + (f"@{suffix}" if suffix else "")] = issue
                    found, rows = _missing(record, file.stem, suffix, yml, keys, issue)
                else:
                    routes[file.stem + (f"@{suffix}" if suffix else "")] = {
                        "source": evidence, "languages": languages,
                        "confidence": ("reviewed_code" if file.stem in _ROUTES else
                                       "literal_code_pair" if evidence else "same_stem_candidate"),
                    }
            if not controls.keys().isdisjoint(found):
                raise ValueError("Duplicate E1 UI control IDs")
            controls.update(found)
            binds.extend(rows)
    return controls, sorted(set(binds)), {
        "adapter_sha256": ADAPTER_SHA, "stock_css": len(rt.files), "stock_window_yml": len(inventory),
        "routes": routes, "gaps": gaps, "input_sha256": dict(sorted(fingerprints.items())),
        "controls": len(controls), "static_bindings": len(set(binds)), "bound_keys": len({row[0] for row in binds}),
        "language": "chi", "reference_ui_scale": 150, "live_game_tested": False,
    }
