"""追踪非控件初值的文本。按字段、使用场景和实际调用分流，同名译文不能互相代替。"""
from collections import Counter
import json
from pathlib import Path
import sys

from e1_inputs import BASE, STUDY, require, yaml

WORLD = "lib/uoc2/game_world/ctrl.pyc:"
CAM = "lib/uoc2/main_screen/campaign_ctrl.pyc:"
MAIN = "lib/uoc2/main_screen/ctrl.pyc:"
EDIT = "lib/uoc2/scenario_editor/edit_ctrl.pyc:"
MAP = "lib/uoc2/common/scalables.pyc:"
TIPS = "lib/uoc2/common/tooltips.pyc:"
DECK = "lib/uoc2/common/deck_ctrl.pyc:"
CUSTOM = "lib/engine/ui/custom/"


def load(file):
    return yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader) or {}


def drawing(font, source, note, wrap="single_line", zoom=False, **details):
    size = font["font_size"]
    scales = {} if zoom else {str(s): {"px": size*s//100} for s in (100, 150, 200)}
    return dict(type="direct", family=font["font_family"], weight=font.get("font_weight", "normal"),
                font_style=font.get("font_style", "normal"), size=size, px=None if zoom else scales["150"]["px"],
                width=None, available_width=None, wrap=wrap, source=source, note=note, scales=scales,
                shadow=font.get("text_shadow"), **details)


class Context:
    def __init__(self, game, keys, controls):
        self.root = game / "_packages"
        self.keys = keys
        self.known = controls
        self.custom = self.root / "base/config/ui/custom"
        self.extra = {}
        self.routes = set()
        self.stats = {}

    def bind(self, key, control, source, when, candidate=False):
        if key in self.keys:
            require(control in self.known or control in self.extra, "缺节点 " + control)
            self.routes.add((key, control, source, when) + (("candidate",) if candidate else ()))

    def tables(self, pattern):
        for f in sorted(self.root.glob("*/data/"+pattern)):
            yield f.relative_to(self.root).as_posix(), load(f)

    def documents(self, index, evidence):
        put = self.bind
        for key, path, line, turn, page, token in evidence["tutorial_bindings"]:
            campaign = Path(path).stem.startswith("campaign_")
            node = "tutorial_scripted#" + token.split("_")[0] + "_text"
            put(key, node + ("@campaign" if campaign else ""), CAM+"2439-2487" if campaign else WORLD+"5244-5292",
                f"{path}:{line} · {turn}/{page}/{token}")
        for key in self.keys:
            if key.startswith("id_hq_army_text_"):
                slot = key.split("_")[-1]
                hit = any(h[-1] == "dynamic" for h in index["keys"][key]["hits"])
                put(key, "army_text#notes_"+slot, CAM+"2262-2272", "按战役和司令部编号拼键，沿革第 "+slot+" 段", not hit)
            elif key.startswith("id_scenario_status_"):
                slot = "scenario_status_blurb" if "_blurb_" in key else "scenario_status_title"
                put(key, "campaign_sidebar_game#"+slot, CAM+"1835-1839,1914-1915", "随场景进度和会议状态取文")
            elif key.startswith(("idp_goodie_", "id_adjustment_goodie")):
                put(key, "briefing#goodies", WORLD+"3040-3043,3076-3087", "难度调整，拼接增益及数量")
            elif key.startswith("id_") and key.endswith("_dispatch"):
                put(key, "briefing#dispatch_desc", WORLD+"2998-3001", "非教程，按发报机构拼键")
                for slot in ("adjustment","kia"):
                    put(key.removesuffix("_dispatch"), "briefing#"+slot, WORLD+"3022-3035,3066-3071",
                        "按指挥机构拼键，作为前缀实参，后接多个单位短名")
        for name,slot in (("landings","adjustment"),("kia","kia")):
            put("id_adjustment_"+name,"briefing#"+slot,WORLD+"3022-3035,3066-3071","强制调整，将指挥机构和单位列表合成一段")
        for mode in ("conference","segment"):
            put("id_strategic_map","campaign_bar_"+mode+"#main_map",CAM+"1398-1424","战役栏主地图按钮")
        put("id_strategic_map","game_main_menu#menu_item",CAM+"1172-1187,1211-1214","战役菜单切换战略地图")
        for node, loc in (("briefing", WORLD+"2982-2991"), ("main_dialog_new_game", MAIN+"781-786"),
                          ("campaign_sidebar_game", CAM+"1876-1894")):
            put("idp_n_turns", node+"#scenario_len", loc, "按回合数选分支，区分难度附加回合")
        for path, d in self.tables("*/*.usc/**/locale.yml"):
            if "scenario_name" in d:
                camp = "/campaigns/" in path
                for f, widget, loc in (("scenario_name", "scenario_name", "732-734"), ("situation", "situation", "738-740"),
                                       ("date", "subtitle", "777-780")):
                    put(d.get(f), "main_dialog_new_game#"+widget, MAIN+loc, "在独立关卡列表可选时 · "+path)
                put(d["scenario_name"], "briefing#scenario_name", WORLD+"2978-2980", path)
                put(d.get("dispatch"), "briefing#dispatch", WORLD+"2998-3006", "非教程 · "+path)
                for f, loc in (("date", "2982-2985"), ("situation", "2986-2996")):
                    put(d.get(f), "briefing#"+f, WORLD+loc, "仅独立关卡模式，战役简报移除此区 · "+path)
                if camp:
                    for f, widget, loc in (("scenario_name", "scenario_name", "1876"), ("date", "subtitle", "1878"),
                                           ("situation", "situation", "1795-1797")):
                        put(d.get(f), "campaign_sidebar_game#"+widget, CAM+loc, "战役侧栏 · "+path)
                continue
            for f, widget in (("campaign_name", "campaign_name"), ("date", "subtitle"), ("situation", "situation")):
                put(d.get(f), "main_dialog_new_campaign#"+widget, MAIN+"882-900", path)
            for f, widget in (("campaign_name", "strategic_name"), ("date", "subtitle"), ("strategic_situation", "situation")):
                put(d.get(f), "campaign_sidebar_strategic#"+widget, CAM+"1553-1563", path)
            campaign = Path(path).parent.stem.removeprefix("wip_")
            if campaign == "france":
                campaign = "west"
            for front, val in d.get("front_situations", {}).items():
                put(val, "campaign_sidebar_front#situation", CAM+"1670-1672", path)
                for suffix, node, loc in (("name_full", "campaign_sidebar_front#front_name", "1722"),
                                          ("command_authority", "campaign_sidebar_front#subtitle", "1724"),
                                          ("name_full_caps", "campaign_hqs#label_subgroup", "1957-1980")):
                    key = f"id_front_{campaign}_{front}_{suffix}"
                    key = key if key in self.keys else f"id_front_{front}_{suffix}"
                    put(key, node, CAM+loc+",1726-1739", f"{campaign}/{front}，优先战役专用键")
                    if suffix=="name_full":
                        for mode in ("conference","segment"):
                            put(key,"campaign_bar_"+mode+"#view_front", CAM+"1400-1417,1726-1739","当前战线按钮")
                        put(key,"game_main_menu#menu_item",CAM+"1215-1219,1726-1739","菜单切换当前战线")
        for path, d in self.tables("campaigns/*.usc/main.yml"):
            for m in d.get("milestones", {}).values():
                put(m.get("name_brief"), "campaign_sidebar_strategic#objective_desc", CAM+"1596-1612", "里程碑达成 · "+path)
        for path, d in self.tables("campaigns/*.usc/**/data.yml"):
            if str(d.get("name_brief")).startswith("id_plan_"):
                put(d["name_brief"], "campaign_sidebar_front#objective_desc", CAM+"1741-1764", "战役计划 · "+path)
        self.stats["tutorial_locations"] = len(evidence["tutorial_bindings"])

    def headquarters(self, game):
        sys.path.insert(0, str(STUDY / "d3"))
        import d3_roster
        rows, _ = d3_roster.collect(game, BASE)
        put = self.bind
        # This reuses unchanged rectangle locations, never the Alpha 3 font or CSS.
        geometry = json.loads((STUDY / "d3/a3/render.json").read_bytes())["geometry"]["scales"]
        for name in ("hq_name", "general_name"):
            widget = self.known["hq_sheet#"+name]
            rects = {s: (g["title_rect"] if name=="hq_name" else g["unchanged_spacing"]["general_rect"])
                     for s, g in geometry.items()}
            require([rects[str(s)][2] for s in (100,150,200)] == [152,228,304], "司令部参考坐标变化")
            widget.update(layout_width=rects["150"][2], reference_rects=rects,
                          geometry_source="D3 d3/a3/render.json · 相同布局的离线参考框，不加载试装字体或 CSS")
        for group, target, styles in (("hq_selector_button_bg", "selector:hq", ["large_font", "small_font"]),
                                      ("campaign_hq_upgrade_bg", "upgrade:hq", ["main_title_font", "sub_title_font"])):
            f = self.custom / group / "default.yml"
            fields = load(f)
            for style in styles:
                self.extra[target+"#"+style] = drawing(fields[style], f.relative_to(self.root).as_posix()+"#"+style,
                                                       "自绘按钮，居中" if target=="selector:hq" else "战役升级页标题，左对齐")
        hq = load(self.root/"base/config/scalables.yml")["hq"]
        for style in ("name", "general"):
            self.extra["map:hq#"+style] = drawing(hq[style+"_font"], "base/config/scalables.yml#hq."+style+"_font",
                "世界坐标，随地图缩放，底板随文宽延展", zoom=True, position=hq[style+"_pos"])
        counts, sidebar = Counter(), Counter()
        deployed, names, super_names, campaign_generals = 0, set(), set(), set()
        for r in rows:
            full, brief, short, gen = (r[k+"_key"] for k in ("full","brief","super_brief","general"))
            for key, field, line in ((brief, "name_brief", "1973"),(short, "name_super_brief","1974"),(full,"name_full","1977")):
                if r["kind"]!="catalogue":
                    put(key, "edit_hq#"+field, EDIT+line, "仅登记编辑器字段，取决于载入数据")
            camp = "/campaigns/" in r["document"]
            size = "large_font" if len(r["super_brief"]) <= 2 else "small_font"
            if camp and r["persistent"] and r["kind"]=="scenario":
                # Base scenario order is preserved in d3_roster. The sidebar reads the scenario's own key.
                scene = r["document"], r["scenario"]
                sidebar[scene] += 1
                if sidebar[scene] <= 8:
                    put(r["scenario_brief_key"], "campaign_sidebar_game#hq_name_label",
                        "lib/uoc2/state/campaign/campaign_doc.pyc:349-356 → "+CAM+"1774-1784,1800-1805",
                        "基础场景前八个持续司令部，分两组，每组最多四个")
            if camp and r["persistent"]:
                put(brief, "campaign_hqs#hq_button", CAM+"1955-1961,1989-1998", "当前战线持续司令部列表动态按钮")
                put(brief, "reminder#item_notification", CAM+"622-628", "三级工程提醒，列出当前符合条件的持续司令部短名")
                put(full, "upgrade:hq#main_title_font", CAM+"2058-2061 → "+CUSTOM+"campaign_hq_upgrade.pyc:145-148",
                    "战役升级页，须有全名且可进入升级页")
                if r["general_id"]:
                    campaign_generals.add(r["general_id"])
                put(short, "selector:hq#"+size, CAM+"1452-1461 → "+CUSTOM+"hq_selector.pyc:115-128",
                    "战役栏存在构建函数，未找到调用者，按超短名选字", True)
            if r["kind"] == "catalogue":
                continue
            deployed += 1
            names.add(r["name"])
            super_names.add(short)
            counts[r["name_key"], "hq_name"] += 1
            if gen:
                counts[gen, "general_name"] += 1
            put(short, "selector:hq#"+size, WORLD+"3650-3666 → "+CUSTOM+"hq_selector.pyc:115-128",
                "战场选择器限当前行动方，超过两个字符取前三个，按译文选择字号")
            put(brief, "map:hq#name", MAP+"594-615", "地图司令部，译文仅取前 15 个字符")
            put(gen, "map:hq#general", MAP+"616-639", "地图将领，图标高度超过 30 时取前 25 个字符")
            put(brief, "game_hq_upgrade#title", WORLD+"4470-4481", "存在下一项升级时，将短名传给 id_hq_upgrade_title")
            if not r["on_map"]:
                state = "lib/uoc2/state/game/game.pyc:1049-1050,1150-1164 → "
                put(brief, "game_enroute_menu#enroute_item", state+WORLD+"4119,4167",
                    "初始无坐标样本。阵营匹配且国籍未投降，列表以短名显示。未穷举局中重组")
                put(full, "tooltip_enroute_hq#tooltip_text", state+WORLD+"4204", "在途悬停只取全名")
        for (key, node), times in counts.items():
            put(key, "hq_sheet#"+node, "lib/uoc2/game_world/hq_ctrl.pyc:"+("137" if node=="hq_name" else "138"),
                ("全名优先，空则短名" if node=="hq_name" else "有将领时取短名")+f" · 基础及变体共 {times} 条出场记录")
        self.stats.update(deployed_hqs=deployed, titles=len(names), selector_keys=len(super_names))
        for path, d in self.tables("entity_types/generals/*.yml"):
            put(d.get("name_brief"), "edit_hq#set_general", EDIT+"1984-1985", "选择将领，套用 id_edit_hq_general")
            used = Path(path).stem in campaign_generals
            put(d.get("name_full"), "upgrade:hq#sub_title_font", CAM+"2058-2061 → "+CUSTOM+"campaign_hq_upgrade.pyc:149-152",
                "战役持续司令部将领" if used else "有将领全名，未确认可进入战役升级页", not used)
        for path, d in self.tables("entity_types/specialists/*.yml"):
            for i in range(3):
                put(d.get("name_brief"), "edit_unit#set_unit_spec_"+str(i), EDIT+"879-882", "编辑器所选专属部队槽")
            put(d.get("name_full"), "tooltip_hq_menu_spec#tooltip_text", TIPS+"286-295", "司令部菜单悬停，随专属部队类型")
        for path, d in self.tables("entity_types/nationalities*.yml"):
            for nation, props in d.items():
                parent = props.get("parent_nationality") or nation
                put("id_"+nation+"_name_brief", "tooltip_hq_menu_step#infantry_text", TIPS+"239-241,261-263",
                    "原始国籍，代入 id_tooltip_step_infantry")
                put("id_"+parent+"_name_brief", "tooltip_hq_menu_step#armor_text", TIPS+"239-241,265-276",
                    "有装备时取上级国籍，无上级则取本国，代入 id_tooltip_step_armor")

    def cards(self):
        put = self.bind
        decks = list(self.tables("entity_types/cards/*.yml"))
        skins = {Path(path).stem:d for path,d in self.tables("entity_types/card_reskins/*.yml")}
        configs = {f.stem:f for f in (self.custom / "card_face_bg").glob("*.yml")}
        used = set()
        def part(style, slot):
            f = configs[style]
            cid = f"card:{style}#{slot}"
            if cid not in self.extra:
                field = load(f).get(slot)
                if not field:
                    return None
                self.extra[cid] = drawing(field["font"], f.relative_to(self.root).as_posix()+"#"+slot,
                    "卡面设计画布 180×230，非可用净宽。正文遇 // 分为两行，其他字段各占一行。",
                    "split_//" if slot=="description" else "single_line", canvas=[180,230],
                    placement={k:v for k,v in field.items() if k.endswith(("_pos","_offset","_spacing"))})
            return cid
        factions = {Path(path).parent.stem:spec["player_faction"] for path,spec in self.tables("campaigns/*.usc/main.yml")
                    if Path(path).parent.stem in {"desert","fox"}}
        for path, d in decks:
            style = d["meta_type"] if d["layout"]=="default" else d["layout"]
            for skin in (style,style+"_uk",style+"_fox"):
                campaign = {style+"_uk":"desert",style+"_fox":"fox"}.get(skin)
                if skin not in configs or (campaign and d["faction"]!=factions[campaign]):
                    continue
                if skin in skins:
                    used.add(skin)
                card = d | skins.get(skin,{})
                cond = Path(path).stem+" · "+("基本卡面" if not campaign else campaign+" 战役换肤 "+skin)
                for slot, line in (("title","122-128"), ("subtitle","130-136"), ("description","138-159")):
                    if cid := part(skin,slot):
                        put(card.get(slot),cid,DECK+"464-513 → "+CUSTOM+"card_face.pyc:"+line,cond)
                if cid := part(skin,"cost"):
                    put("id_card_free",cid,CUSTOM+"card_face.pyc:164-176","免费卡的费用栏")
                    if d.get("persistent"):
                        put("id_card_persistent",cid,CUSTOM+"card_face.pyc:178-182","持续生效卡")
            tip = "id_super_tooltip_card_text_"+Path(path).stem
            put(tip if tip in self.keys else "id_super_tooltip_card_text_"+d["meta_type"],
                "tooltip_card#card_text", DECK+"768-773", "卡种优先，回退至类型 · "+Path(path).stem)
        require(all(d["recoup"]>0 for _,d in decks if d.get("persistent")), "需复查非免费持续卡零返还")
        put("id_card_no_recoup",part("face_down_free","cost"),
            "lib/uoc2/state/entities/card.pyc:28-29 → "+DECK+"474-475 → "+CUSTOM+"card_face.pyc:184-193",
            "免费持续卡已用且无返还")
        for key in self.keys:
            for start, widget, line in ((("id_tooltip_deck_card",),"tooltip_text","756-766"),
                                         (("id_super_tooltip_cost_text",),"cost_text","775-786"),
                                         (("id_super_tooltip_card_persistent",),"persistent_text","788-798"),
                                         (("id_footer_buy_card","id_footer_use_card"),"footer_text","806-825")):
                if key.startswith(start):
                    put(key,"tooltip_card#"+widget,DECK+line,"按商店、免费、可用与已用状态选择")
        self.stats.update(card_definitions=len(decks),card_reskins=len(used))

    def cinematics(self):
        paths = set()
        for path, d in self.tables("campaigns/*.usc/cinematics/*/cinematic_*.yml"):
            paths.add(path)
            for element, obj in d["text_elements"].items():
                font = d["fonts"][obj.get("font","default")]
                bg = d["text_backgrounds"][obj.get("text_background","default")]
                group = path.split("/")[3].removesuffix(".usc")+"/"+"/".join(path.split("/")[-2:])
                for field,mate in (("text","text_sub"),("text_sub","text")):
                    if obj.get(field) not in self.keys:
                        continue
                    cid = f"cinematic:{group}/{element}#{field}"
                    require(cid not in self.extra,"字幕标识重复 "+cid)
                    self.extra[cid] = drawing(font, path+"#text_elements."+element+"."+field,
                        "两行分别排印，按较宽行生成背景，渐隐宽度不是上限。", position=obj["pos"],
                        text_align=obj.get("align"), paired_key=obj.get(mate),
                        background={k:v for k,v in bg.items() if k=="margin" or k=="spacing" or k.startswith("fade_")})
                    self.bind(obj[field],cid,"lib/uoc2/main_screen/cinematic.pyc:328-375,426-431",
                              "过场独立第二行" if field=="text_sub" else "过场主行")
        self.stats["cinematics"] = len(paths)


def collect(game, keys, controls, index, evidence):
    ctx = Context(game, keys, controls)
    ctx.documents(index,evidence)
    ctx.headquarters(game)
    ctx.cards()
    ctx.cinematics()
    ctx.stats.update(custom_controls=len(ctx.extra), bindings=len(ctx.routes))
    return ctx.extra, sorted(ctx.routes), ctx.stats
