"""地图文本、视图横幅、动态菜单、状态消息。只读取已锁定版本的常量及指令。"""
import dis
from e1_context import (CAM, CUSTOM, DECK, MAP, WORLD, Context, drawing, load)
from e1_inputs import probe, require
import e1_dynamic

ANIM = "lib/uoc2/common/animations/"
HQ = "lib/uoc2/game_world/hq_ctrl.pyc:"
MSG = " → lib/uoc2/common/msg_ctrl.pyc:295-307"
DING = " → lib/uoc2/main_screen/transient_ctrl.pyc:73-83"


def map_controls(ctx):
    config = load(ctx.root / "base/config/scalables.yml")
    def field(name, props, font, note, **kw):
        ctx.extra["map:"+name+"#"+font] = drawing(props[font], "base/config/scalables.yml#"+name+"."+font,
                                                   note, zoom=True, **kw)
    field("combat", config["combat"], "message_font",
          "地图飘字，先按固定字号生成文字贴图，再由 Billboard 定位。UI 比例不直接乘此字号。",
          text_align=config["combat"]["align"], texture_px=config["combat"]["message_font"]["font_size"])
    for item, key, anchor in (("arrow_exp","id_fp_minus_exp","1593-1596"),("attack_icon_cost","id_attack_cost_cp","1542-1547")):
        field(item,config[item],"font","地图自绘图标内标签，随图标缩放",position=config[item]["pos_1"])
        ctx.bind(key,"map:"+item+"#font",MAP+anchor,"攻击预览，费用值与余量分开绘制" if item=="attack_icon_cost" else "经验箭头")
    for k in ctx.keys:
        if k.startswith("id_msg_move_"):
            source = ANIM+"unit_move.pyc:193-202,242-267 + "+ANIM+"naval.pyc:440-449,816-867"
        elif k.startswith(("id_msg_combat_","idp_msg_combat_")):
            source = ANIM+"common.pyc:145-186"
        elif k.startswith(("id_msg_xp_", "id_msg_level_")) or k=="id_msg_ap_not_spent":
            source = ANIM+"combat.pyc:86-108"
        else:
            continue
        ctx.bind(k,"map:combat#message_font",source+" → "+ANIM+"message.pyc:35-37 → lib/engine/gl/scratch.pyc:376-378",
                 "按战斗、移动或升级事件选取，部门名与经验等级可作为格式实参")
    intro = load(ctx.root / "base/config/intro.yml")
    ctx.extra["cinematic:intro#bottom"] = dict(type="direct",family=intro["font"]["font_family"],
        weight=intro["font"]["font_weight"],size=None,px=None,width=None,wrap="single_line",
        source="base/config/intro.yml#size_bottom",formula="int(screen_height × "+str(intro["size_bottom"])+")",
        note="片头第二行，按屏幕高度定字号，上行是年份。")
    for key in ("id_cinematic_intro_europe","id_cinematic_intro_africa"):
        ctx.bind(key,"cinematic:intro#bottom",CAM+"234-239 → lib/uoc2/main_screen/campaign_view.pyc:175-201",
                 "按战役选择洲名")
    # Read the constructor arguments in each actual MapView call. Selection views return before creating a banner.
    for mod in ("game_world/view", "common/world_view", "common/gamelike_view"):
        path = "lib/uoc2/"+mod+".pyc"
        for code in probe.codes(probe.read_code((ctx.root.parent / path).read_bytes())):
            if code.co_name!="__init__":
                continue
            ops = list(dis.get_instructions(code))
            for i,op in enumerate(ops):
                if op.opname!="LOAD_GLOBAL" or op.argval!="MapView":
                    continue
                name = ops[i+1].argval
                require(ops[i+1].opname=="LOAD_CONST" and isinstance(name,str),"地图模式拼键已变化")
                role = "action"
                for arg in ops[i+2:i+12]:
                    if arg.opname=="LOAD_CONST" and arg.argval in ("selection","info","action"):
                        role = arg.argval
                    if arg.opname.startswith("CALL"):
                        break
                if role=="selection":
                    continue
                names = {"transferable_units":["super_transferable_units"], "security_unit":["kampfgruppe"],
                         "supply_dump":["oversupply"]}.get(name,[])
                for view in [name]+names:
                    suffix = "@action" if role=="action" else ""
                    link = f"{path}:{op.line_number} → "+WORLD+"3754-3786"
                    ctx.bind("id_"+view+"_view","banner#large_text"+suffix,link,"视图 "+view+" · "+role)
                    info = "id_"+view+"_banner_info"
                    ctx.bind(info if info in ctx.keys else "id_map_view_banner_info",
                             "banner#small_text"+suffix,link,"视图 "+view+"，无专用说明时回退")


def messages(ctx):
    def post(key, anchor, note):
        ctx.bind(key,"message#text_content",anchor+MSG,note)
    for key, ln in (("id_reward_card",2124),("idp_unit_delayed",2131),("id_reward_specialist",2142),
                    ("id_hq_xp_lost",2152),("id_surrendered_nation",2160),("id_hq_upgrade_available",2206),
                    ("id_stragglers_free_reorg",3860),("idp_n_stragglers_reorgd",3862),
                    ("idp_n_enemy_units_located_start_turn",3883),("id_supply_dump_exhausted",3907),
                    ("id_oversupply_exhausted",3907),("id_hq_branch_recovered",3919),
                    ("idp_n_units_supply_disrupted",3930),("id_unit_kia_by_supply",3940),
                    ("id_objective_lost",3951),("id_objective_failed",3963),("id_hq_xp_lost",3977),
                    ("idp_n_enemy_units_located_start_turn",4017),("idp_supply_sabotage",4253),
                    ("idp_supply_sabotage",4263)):
        post(key,WORLD+str(ln),"局内事件通知，依事件填入名称、回合或数量，图标由消息类型决定")
    for branch in ("engineering","force_pool","intel","logistics","operations"):
        post("id_hq_branch_"+branch,WORLD+"3918-3923","作为 id_hq_branch_recovered 的部门名参数")
    for key, src in (("idp_n_enemy_units_located","unit_move.pyc:323-326"),
                     ("id_no_enemy_units_to_locate","unit_move.pyc:331-334"),
                     ("id_supply_dump_abandoned","unit_move.pyc:338-341"),
                     ("id_para_unit_was_kia","air.pyc:724-727"),
                     ("id_para_unit_was_kia_card","air.pyc:724-727"),
                     ("id_naval_unit_was_kia","naval.pyc:755-758"),
                     ("id_naval_unit_was_kia_card","naval.pyc:755-758")):
        post(key,ANIM+src,"移动、空降或海运事件通知，经消息队列显示")
    for key, source in (("id_enroute_units_and_hqs_available",WORLD+"3984-3986"),
                        ("id_enroute_units_available",WORLD+"3988-3990"),("id_enroute_hqs_available",WORLD+"3992-3994"),
                        ("id_hq_upgrades_available",CAM+"454-456"),("id_plans_available",CAM+"462-464")):
        ctx.bind(key,"transient_ding#text_content@positive",source+DING,"正向短提示，按事件选择位置")
    for key in ("id_press_play","id_ai_opponent"):
        ctx.bind(key,"gamebar_nonphasing#playback_text_2",WORLD+"3435-3439,3461","非行动方回放栏状态")
    for key,ln in (("id_own_perspective",4669),("id_enemy_perspective",4673),("id_show_units_in_fow",4713)):
        ctx.bind(key,"game_main_menu#menu_item",WORLD+str(ln),"回放视角与迷雾菜单项，含状态图标")


def menus(ctx):
    unit = ("axis","allies","soviet","neutral")
    world = ("brass",)
    for roles,line,a,b in (
        (unit+world,522,"unit_forces","click_security_unit"),(unit,546,"unit_forces","transferable"),
        (world,569,"on_map_forces","click_to_transfer"),(unit,588,"elite_reserves","buy_and_deploy_to_unit"),
        (world,608,"elite_reserves","buy_and_deploy_to_map"),(unit,627,None,"buy_and_deploy_to_unit"),
        (world,648,None,"buy_and_deploy_to_map"),(unit,666,"hq_reserves","deploy_to_unit"),
        (world,688,"hq_reserves","click_to_deploy_on_map"),(unit,730,"unit_forces","reorg_to_hq"),
        (world,765,"on_map_forces","click_to_reorg_from_map")):
        for role in roles:
            stem = "hq_menu_titled_"+role+"#titlebar_label_"
            for key in (["id_"+a] if a else [k for k in ctx.keys if k.endswith("_reserves") and
                                             k.removesuffix("_reserves")+"_dispatch" in ctx.keys]):
                ctx.bind(key,stem+"1",HQ+str(line),"兵力菜单首行，按阵营和选中对象取模板")
            ctx.bind("id_"+b,stem+"2",HQ+str(line+3),"兵力菜单次行，取决于行动类型")
    for key, roles, ln in (("idp_n_turns_from_now",world,"705,782"),("idp_n_turn_delay",unit,"742"),
                           ("id_no_reorg",unit,"748"),("id_no_reorg",world,"782")):
        for role in roles:
            ctx.bind(key,"hq_menu_titled_"+role+"#label_subgroup",HQ+ln,"按回合延迟和重组权限插入分组标题")
    for key, line in (("id_full_list","715,792"),("id_show_less","715,792"),("id_security_steps","537"),
                      ("id_deploy_reorg_specialists","849")):
        ctx.bind(key,"hq_menu#force_pool_item",HQ+line,"兵力池动态菜单项，按展开状态、国籍或专属部队名称填充")
    pool = "lib/uoc2/state/entities/force_pool.pyc:"
    for path, nation in ctx.tables("entity_types/nationalities.yml"):
        for props in nation.values():
            ctx.bind(props["name_brief"],"hq_menu#force_pool_item",pool+"108-111,128-131 → "+HQ+"827,840",
                     "兵力池步兵和装备，取资源登记的国籍短名，不拼装国籍键")
    for path, spec in ctx.tables("entity_types/specialists/*.yml"):
        ctx.bind(spec.get("name_brief"),"hq_menu#force_pool_item",pool+"141-150 → "+HQ+"849",
                 "兵力池有对应配属分队时，将短名和数量传入 id_deploy_reorg_specialists")
    for key, slot, ln in (("id_movement_upgrades_only","fixed",2041),("id_this_hq_range_fixed","sub",2045),
                          ("id_range_upgrades_only","fixed",2050),("id_this_hq_movement_fixed","sub",2054)):
        ctx.bind(key,"campaign_hq_upgrade#range_heading_label_"+slot,CAM+"2033-"+str(ln),
                 "固定指挥范围或移动力时移除原标签，并插入两行")
    ctx.bind("id_strategic_situation_store","campaign_sidebar_strategic#situation",CAM+"1539-1541","商店状态替换战略态势")
    audit = e1_dynamic._Audit(ctx.root.parent,ctx.keys,ctx.known)
    level_label = audit.generated("campaign_hq_upgrade","branch_level_label","label.branch_level_label",
                            note="动态部门状态，启用、未启用、悬停可切换。")
    bullet = audit.generated("tooltip_hq_menu_spec","bullet","multiline.bullet",wrap=True)
    ctx.extra.update(audit.extra)
    # Only claim a family if an unambiguous, actually declared flag set can select it.
    for path, spec in ctx.tables("entity_types/specialists/*.yml"):
        flags = set(spec.get("flags",[]))
        if len(flags)==1:
            label = next(iter(flags))
        elif len(flags)==2 and len(flags & {"towed","lci"})==1:
            prefix = next(iter(flags & {"towed","lci"}))
            label = prefix+"_"+next(iter(flags-{prefix}))
        else:
            continue
        for key in e1_dynamic._numbered(ctx.keys,"id_super_tooltip_spec_flags_"+label+"_bullet_"):
            ctx.bind(key,bullet,"lib/uoc2/common/tooltips.pyc:326-337,360-373","配属分队标记 "+label+"，按连续序号生成")
    ctx.bind("id_footer_spec","tooltip_hq_menu_spec#footer_text",WORLD+"2917-2923 + lib/uoc2/scenario_editor/ctrl.pyc:405-411",
             "面板悬停且存在可轮换配属时，传入页脚")
    for page in (1,2,3):
        ctx.bind("id_press_any_key",f"options_controls{page}#binding_input",
                 "lib/uoc2/main_screen/opt_ctrl.pyc:483-531 → lib/engine/ui/widgets/hotkey_entry.pyc:114-119",
                 "热键输入框在等待按键时显示，与旁边的动作名分开")
    for key in ("id_hq_branch_active","id_hq_branch_inactive","id_hq_branch_activate"):
        ctx.bind(key,level_label,CAM+"2114-2134,2191-2194,2243-2246","随等级与鼠标状态改变")
    for i in (1,2):
        file = ctx.custom / "campaign_hq_upgrade_bg/default.yml"
        cid = "upgrade:hq#cp_label_"+str(i)
        ctx.extra[cid] = drawing(load(file)["cp_label_font"],file.relative_to(ctx.root).as_posix()+"#cp_label_font",
                                 "战役升级页指挥点，分行直接绘制")
        ctx.bind("id_hq_upgrade_command_points_line_"+str(i),cid,CUSTOM+"campaign_hq_upgrade.pyc:239-247","第 "+str(i)+" 行")
    for key, kind in (("id_card_use_with","box"),("id_card_use_card","default")):
        file = ctx.custom / ("card_bg/"+kind+".yml")
        cid = "card:use_"+kind+"#title"
        ctx.extra[cid] = drawing(load(file)["title_font"],file.relative_to(ctx.root).as_posix()+"#title_font",
                                 "使用卡牌的拖放区，与卡面标题分开")
        ctx.bind(key,cid,DECK+"426-441 → "+CUSTOM+"card.pyc:101-111","指定对象" if kind=="box" else "普通使用")


def collect(game,keys,controls):
    ctx = Context(game,keys,controls)
    map_controls(ctx)
    messages(ctx)
    menus(ctx)
    return ctx.extra, sorted(ctx.routes), dict(controls=len(ctx.extra), bindings=len(ctx.routes),
                                               keys=len({k for k,*_ in ctx.routes}))
