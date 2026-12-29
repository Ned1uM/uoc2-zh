"""Menu, tooltip, battle event and force-pool samples."""

MAIN = "lib/uoc2/main_screen/ctrl.pyc:"
CAM = "lib/uoc2/main_screen/campaign_ctrl.pyc:"
WORLD = "lib/uoc2/game_world/ctrl.pyc:"
HQ = "lib/uoc2/game_world/hq_ctrl.pyc:"
TIPS = "lib/uoc2/common/tooltips.pyc:"
CONSTANTS = "lib/uoc2/state/constants.pyc:"
CONFIG = "base/config/game.yml"
BERLIN = "dlc9/data/campaigns/berlin.usc"
LEN = BERLIN + "/scenarios/leningrad_novgorod"
KASSERINE = "dlc7/data/campaigns/fox.usc/scenarios/kasserine"
NATIONS = "base/data/entity_types/nationalities.yml"
CARD = "base/data/entity_types/cards/air_attack_soviet.yml"
HQ_NAME = "id_hq_name_brief_2nd_Baltic"


def menus(d):
    d.wrapped("id_subgroup_test_play", "id_campaign_name_c_berlin_p_dlc9", "测试关卡列表以柏林战役显示名作标题",
              f"{BERLIN}/locale.yml; {MAIN}1421")
    for key, value, state, source in (
        ("id_subgroup_copy_scenario_cmp", "berlin", "复制关卡时上级战役文档文件名的干名", f"{BERLIN}/main.yml; {MAIN}1742"),
        ("id_subgroup_edit_scenario_cmp", "berlin", "编辑可写同名战役文档时使用的干名", f"{BERLIN}/main.yml; {MAIN}1715"),
        ("id_new_in_campaign", "berlin", "可新增关卡的可写战役文档干名", f"{BERLIN}/main.yml; {MAIN}1660–1664"),
        ("id_subtitle_campaign", "berlin", "新增关卡的战役干名", f"{BERLIN}/main.yml; {MAIN}587"),
        ("id_edit_map", "europe_10", "选择地图时的文件系统标识", f"base/data/maps/europe_10/map.yml; {MAIN}1790"),
        ("id_new_scenario_map", "europe_10", "新增关卡所选的官方地图标识", f"base/data/maps/europe_10/map.yml; {MAIN}593,625"),
        ("id_wrn_map_exists", "europe_10", "输入与官方地图同名的冲突测试", f"base/data/maps/europe_10/map.yml; {MAIN}523"),
        ("id_wrn_scenario_exists", "leningrad_novgorod", "输入与已有资源同名的冲突测试", f"{LEN}/main.yml; {MAIN}649"),
        ("id_wrn_corrupted_save", "campaigns/test_campaign.usg", "存档损毁流程的假设路径", f"{MAIN}1480"),
        ("id_save_as_overwrite", "test_campaign", "另存时输入已经存在的名称", f"{WORLD}4846,4867"),
        ("id_overwrite_save", "test_campaign", "覆盖同名存档的对话框", f"{MAIN}858,2156"),
    ):
        evidence = "resource" if key in {"id_subgroup_copy_scenario_cmp", "id_edit_map", "id_new_scenario_map"} else "model"
        d.add(key, [value], state, source, evidence)
    d.add("id_wrn_corrupted_save_backup", ["test_campaign.usg", "1944-01-14 12:00:00"], "恢复损毁存档时备份显示",
          f"{MAIN}1446–1448", note="假设显示样本。日期时间实参已经按原代码转换为字符串。")
    map_path = "base/data/maps/europe_10/map.yml"
    u, v = d.read(map_path)["hexmap"]["size"]
    d.add("id_wrn_invalid_scenario_uv", [5, 5, u-5, v-5], "关卡坐标输入不是整数对或超出地图边界",
          f"{map_path}#hexmap.size; lib/uoc2/state/campaign/tools.pyc:5; {MAIN}665–678", "resource",
          note="地图下界及上界两对坐标分别展开，共四个整数。")
    config = d.read(CONFIG)
    for score in (1000, 3000):
        penalty = min(score * config["revert_conference_score_penalty"] // 100, config["revert_conference_max_score_penalty"])
        d.add("id_restart_segment", [score, penalty, score-penalty, 500], "重启段落预览，分别低于与触发分数扣减上限",
              f"{CONFIG}:10–11; {MAIN}2033–2035", note="发起前分数、扣分、重启后分数和重启后声望。")
    for file in sorted(d.root.glob("*/data/campaigns/*.usc/fronts/*/conferences/*.yml")):
        front = file.parent.parent.name
        if front not in {"france", "italy", "south"}:
            continue
        source = file.relative_to(d.root).as_posix()
        for track in (d.read(source).get("tracks") or {}).values():
            for alternative in track.get("alternatives") or ():
                reward = alternative.get("reward")
                if reward and alternative.get("cost") == 0:
                    d.add("id_skipped_scenarios_"+front, [reward, reward], "仅一条该官方免费替代路线触发未参加关卡补偿",
                          f"{source}#{alternative['segment']}; lib/uoc2/state/campaign/campaign.pyc:526–539; {CAM}811–825",
                          note="两处字段用同一整数 total_reward；进入该路线的会议状态为构造。")
    fields = {"air_attack", "engineer_specs", "flying_artillery", "infantry_steps", "saturation_strike", "trucks"}
    examples = {}
    for file in sorted(d.root.glob("*/data/campaigns/*.usc/restart_scenario.yml")):
        source = file.relative_to(d.root).as_posix()
        for item in d.read(source) or ():
            for field in fields & item.keys():
                amount = item[field]
                if type(amount) is int and amount > 0:
                    examples.setdefault((field, amount), (source, item["level"]))
    for (field, amount), (source, level) in sorted(examples.items()):
        d.add("idp_goodie_"+field, [amount], f"{level} 难度重开关卡补偿",
              f"{source}#{level}.{field}; {WORLD}3040–3043,3076–3087", "resource")


def tips(d):
    for level, size, free in zip(("easy", "normal", "classic", "hard"), (5,5,4,3), (2,1,0,0)):
        d.add("id_super_tooltip_difficulty_bullet_deck_size", [size], f"{level} 的卡组容量",
              f"{CONSTANTS}70; {MAIN}2384,2395,2406,2408,2417", "resource")
        if free:
            d.add("id_super_tooltip_difficulty_bullet_free_cards", [free], f"{level} 免费卡张数",
                  f"{CONSTANTS}72; {MAIN}2385,2396,2417", "resource")
    d.add("id_super_tooltip_motor_pool_move", [d.read(CONFIG)["motor_pool_mp"]], "单位正在使用汽车运输队的移动力提示",
          f"{CONFIG}:34; {TIPS}64–68", "resource")
    d.add("id_footer_unit_sheet_hold", ["X"], "标准键位上按住单位面板锁定键",
          f"lib/uoc2/settings.pyc:158; lib/engine/ui/state.pyc:535–558; {TIPS}77–80", "resource",
          note="键位字符串属于默认映射样本；可随手动键位配置变化。")
    nations = d.read(NATIONS)
    for country in ("soviet", "polish", "polish_s"):
        child = nations[country]["name_brief"]
        parent = nations[nations[country].get("parent_nationality", country)]["name_brief"]
        source = f"{NATIONS}#{country}"
        d.wrapped("id_tooltip_step_infantry", child, "步兵步数国籍", f"{source}; {TIPS}258–263")
        for equipment_q in (1,2):
            d.wrapped("id_tooltip_step_armor", parent, "混合单位的装备数和供应国籍", f"{source}; {TIPS}265–276",
                      "model", prefix=(equipment_q,))
        if country == "soviet":
            d.wrapped("id_tooltip_eq_infantry_1", child, "装备与本国国籍一致", f"{source}; {HQ}1190–1194")
        else:
            d.add("id_tooltip_eq_infantry_2", [d.local(parent), d.local(child)], "母国装备用于关联国单位",
                  f"{source}; {HQ}1190–1197", "resource", inner_keys={0:parent, 1:child})


def force_pool(d):
    nations = d.read(NATIONS)
    examples = {}
    for file in sorted(d.root.glob("*/data/*/*.usc/scenarios/**/hqs.yml")):
        relative = file.relative_to(d.root).as_posix()
        for hq in d.read(relative) or ():
            for item in hq.get("force_pool") or ():
                if item.get("equipment") in {"infantry", "armor"} and type(item.get("quantity")) is int:
                    examples.setdefault((item["equipment"], item["quantity"]), (relative, hq["id"], item))
                if item.get("spec") and type(item.get("quantity")) is int:
                    examples.setdefault(("specialist", item["quantity"]), (relative, hq["id"], item))
    for equipment, key, line in (("infantry", "id_equipment_infantry", 840), ("armor", "id_equipment_armor", 840),
                                 ("specialist", "id_deploy_reorg_specialists", 849)):
        found = sorted(q for k, q in examples if k == equipment and q > 0)
        for amount in sorted({found[0],found[-1]}) if found else ():
            relative, hq, item = examples[equipment,amount]
            name = nations[item["nationality"]]["name_brief"] if equipment != "specialist" else d.read(
                f"base/data/entity_types/specialists/{item['spec']}.yml")["name_brief"]
            d.wrapped(key, name, "官方关卡的编入池国籍或专长及其数量",
                      f"{relative}#{hq}.force_pool; lib/uoc2/state/entities/force_pool.pyc:128–152; {HQ}{line},852",
                      suffix=(amount,))
    for equipment, country, quantity in (("infantry","soviet",3), ("mechanized","uk",2), ("armor","german",3)):
        d.wrapped("id_n_steps_"+equipment, nations[country]["name_brief"], "重组中的步兵、机械化或装甲步数组合",
                  f"{NATIONS}#{country}; lib/uoc2/state/entities/force_pool.pyc:108–119; {HQ}817–829,852", "model", suffix=(quantity,),
                  note="原实参先传名称再传数量。")
    for count in (1,2):
        d.wrapped("id_security_steps", "id_soviet_name_brief", "派出警备队时选择可用步数",
                  f"{NATIONS}#soviet; {HQ}537", "model", suffix=(count,))
        for length in ("brief","full"):
            d.wrapped("id_security_unit_name_"+length, "id_soviet_name_brief", "按现有编制生成下一个警备队名称",
                      f"{NATIONS}#soviet; {WORLD}1211–1214; lib/uoc2/state/proxy/game_proxy.pyc:561–563",
                      "model", prefix=(count,))
        for key, source in (("idp_n_turns_from_now", f"{HQ}705,782"), ("idp_n_turn_delay", f"{HQ}742"),
                            ("idp_n_turns_caps", f"{WORLD}1912")):
            d.add(key, [count], f"编入池延迟 {count} 回合", f"{LEN}/hqs.yml#31.force_pool; {source}",
                  "resource" if count == 1 else "model")
        names = {1:"id_soviet_name_brief",2:"id_equipment_type_infantry",3:"idp_n_turns_caps"}
        d.add("id_transient_message_reorg", [3, d.local(names[1]), d.local(names[2]), d.env.lookup(names[3], count)],
              "把后备步兵补充给编制的短消息", f"{LEN}/hqs.yml#31.force_pool; {WORLD}1909–1921",
              inner_keys=names, inner_args={3:[count]}, note=f"第 4 项是已经查词的 idp_n_turns_caps({count})。")
    hq = next(row for row in d.read(KASSERINE+"/hqs.yml") if row["name_brief"] == "id_hq_name_brief_DAK")
    enroute_id = hq["id"]
    unit = next(unit for unit in d.read(KASSERINE+"/enroute_units.yml") if unit["unit"]["hq_id"] == enroute_id)
    arrival = unit["on_turn"]
    source = f"{KASSERINE}/hqs.yml#{enroute_id}; {KASSERINE}/enroute_units.yml#{unit['unit']['id']}"
    d.add("id_command_points_turn", [hq["max_cp"]], "卡塞林非洲军在途参谋部提示", f"{source}; {WORLD}4212",
          "resource")
    from p2_range import inputs
    for r in inputs(d.env):
        d.add("id_range_trucks", [r["mp"],r["trucks"]], r["scene"]+" · 指挥范围与卡车",
              r["ref"]+" → "+WORLD+"4216", "resource",
              note="初始无坐标场景，按实际模板的固定范围或卡车数组回放。未含战役存档覆盖。")
    for key, line in (("id_hq_upgrade_title", 4481), ("id_hq_upgrade_available", 1193)):
        d.wrapped(key, HQ_NAME, "波波夫司令部达到升级条件的代表样本", f"{LEN}/hqs.yml#27; {WORLD}{line}", "model")
    popov = next(row for row in d.read(LEN+"/hqs.yml") if row["id"] == 27)
    costs = {row["cost"] for row in popov["branches"]["operations"] if row["action"] in {"pindown", "set_piece_attack"}}
    for amount in sorted(costs):
        d.add("id_attack_cost_cp", [amount], "波波夫司令部的钳制及准备进攻行动花费",
              f"{LEN}/hqs.yml#27.branches.operations; lib/uoc2/common/scalables.pyc:1542–1547", "resource")
    d.add("id_turn_cap", [arrival], "卡塞林在途的非洲军部队到达回合", f"{source}; {WORLD}4088–4090", "resource",
          note="原代码先把当前回合与相对延迟相加。")


def events(d):
    kursk = "dlc8/data/campaigns/kursk.usc"
    conference = f"{kursk}/fronts/north/conferences/c_04.yml"
    planned = d.read(conference)["tracks"]["s_03_north"]["hqs_engineering_level_3"]
    persistent = {item["id"]:item["name_brief"] for item in d.read(kursk+"/hqs.yml")}
    for hq_ids in ([planned[0]], planned):
        names = [persistent[hq_id] for hq_id in hq_ids]
        d.add("id_hq_engineering_level_3_notification", [", ".join(d.local(name) for name in names)],
              "库尔斯克战役会前提醒中工程等级加压制量低于 3 的持久化司令部名单",
              f"{conference}:76; {kursk}/hqs.yml#{','.join(map(str,hq_ids))}; lib/uoc2/state/campaign/campaign.pyc:794–811; {CAM}622–628",
              joined_keys={0:names}, note="真实计划与司令部标识，名单是可到达的会议状态样本。")
    for key in ("id_adjustment_landings", "id_adjustment_kia"):
        d.wrapped(key, "id_stavka", "原版关卡级指挥机关的调整通告",
                  f"{LEN}/main.yml#command_authority; {WORLD}3066–3071", "model", note="部队名单由代码在主句后拼接。")
    for suffix in ("sup","kia"):
        d.wrapped("id_msg_move_hq_"+suffix, "id_msg_move_hq_branch_engineering", "移动遭遇攻击时受影响的司令部工兵分支",
                  "lib/uoc2/common/animations/unit_move.pyc:193–202,242–267; lib/uoc2/common/animations/naval.pyc:440–449,816–867",
                  "model")
    for level in (2,3):
        d.wrapped("id_msg_level_gained", f"id_msg_level_{level}", "战斗动画在单位升至新经验等级时显示",
                  "lib/uoc2/common/animations/combat.pyc:91–95", "model")
    for key, numbers, source, state in (
        ("id_msg_xp_gained", [5,25], "lib/uoc2/common/animations/combat.pyc:86–108", "战斗经验增加 {}"),
        ("idp_msg_combat_kia", [1,2,6], "lib/uoc2/common/animations/common.pyc:145–186", "战斗损失 {} 步"),
        ("idp_msg_combat_sup", [1,2,6], "lib/uoc2/common/animations/common.pyc:145–186", "战斗压制 {} 步"),
        ("idp_n_enemy_units_located", [1,2,6], "lib/uoc2/common/animations/unit_move.pyc:323–326", "单位移动时发现 {} 个敌方单位"),
        ("idp_n_enemy_units_located_start_turn", [1,2,6], f"{WORLD}3883", "回合开始时发现 {} 个敌方单位"),
        ("idp_n_stragglers_reorgd", [1,2,6], f"{WORLD}3862", "原 n_str 变量计数为 {}"),
        ("idp_n_units_supply_disrupted", [1,2,6], f"{WORLD}3930", "{} 个单位补给被切断"),
        ("idp_unit_delayed", [1,2,3], f"{WORLD}2131", "单位抵达被延迟 {} 回合"),
        ("idp_sheet_out_of_supply_n_turns", [1,2,3], "lib/uoc2/common/sheets/unit_sheet.pyc:346–352", "单位断补 {} 回合"),
    ):
        d.bounds(key,numbers,state,source)
    d.add("idp_sheet_extra_supplies_n_turns", [1], "当前显示追加补给的固定 1 回合",
          "lib/uoc2/common/sheets/unit_sheet.pyc:361–367", "resource")
    for trucks, turn in ((1,2),(2,3)):
        d.add("idp_supply_sabotage", [trucks,turn], "补给破袭消息中的卡车数及可重组回合", f"{WORLD}4255–4260")
    for key, inner, source, state in (
        ("id_reward_card", d.read(CARD)["title"], f"{LEN}/objectives.yml#8; {CARD}#title; {WORLD}2124", "额外目标奖励对地攻击卡"),
        ("id_surrendered_nation", "id_italian_name_brief", f"{NATIONS}#italian; {WORLD}2160", "意大利阵营投降时的通知"),
        ("id_unit_kia_by_supply", "id_unit_name_brief_14_dot__Guards_Rifle_Corps",
         f"{LEN}/units.yml#505; {WORLD}3940", "断补导致该单位损失的代表样本"),
        ("id_objective_lost", "id_objective_name_brief_Krasnogvardeysk",
         f"{LEN}/objectives.yml#1; {WORLD}3951", "主要目标被敌方重新占领"),
        ("id_objective_failed", "id_objective_name_brief_Ropsha",
         f"{LEN}/objectives.yml#2; {WORLD}3963", "额外目标过期未占领"),
    ):
        d.wrapped(key, inner, state, source, "resource" if key=="id_reward_card" else "model")
    for key, inner, source, state in (
        ("id_reward_specialist", d.read("base/data/entity_types/specialists/sov_heavy_tank_dlc9.yml")["name_brief"],
         f"{LEN}/objectives.yml#2; {WORLD}2142", "取得关卡额外目标奖励的苏军重坦专长"),
        ("id_hq_branch_recovered", "id_hq_branch_engineering", f"{WORLD}3919", "司令部工兵分支恢复"),
    ):
        d.add(key, [d.local(HQ_NAME),d.local(inner)], state, source, inner_keys={0:HQ_NAME,1:inner})
    d.wrapped("id_hq_xp_lost", HQ_NAME, "司令部遭受经验损失", f"{LEN}/hqs.yml#27; {WORLD}2152", "model", suffix=(2,))


def collect(d):
    menus(d)
    tips(d)
    force_pool(d)
    events(d)
