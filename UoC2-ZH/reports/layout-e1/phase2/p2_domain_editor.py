"""Editor labels, selections and input validation arguments."""

EDIT = "lib/uoc2/scenario_editor/edit_ctrl.pyc:"
TOOL = "lib/uoc2/scenario_editor/ctrl.pyc:"
ENV = "lib/uoc2/common/env_ctrl.pyc:"
PA = "lib/uoc2/state/gamelike/playable_area.pyc:"
BERLIN = "dlc9/data/campaigns/berlin.usc"
LEN = f"{BERLIN}/scenarios/leningrad_novgorod"
BAL_VARIANT = f"{BERLIN}/scenarios/balaton/variants/banska_bystrica2"
SPEC = "base/data/entity_types/specialists"


def collect(d):
    def add(key, args, state, source, line, note=None):
        d.add("id_" + key, args, state, f"{source}; {EDIT}{line}", "resource", note=note)

    main = d.read(LEN+"/main.yml")
    hqs = d.read(LEN+"/hqs.yml")
    popov = next(hq for hq in hqs if hq["id"] == 27)
    for key, value, source, line in (
        ("package_name", "dlc9", BERLIN, 758), ("campaign_id", "berlin", BERLIN, 760),
        ("scenario_tag", "leningrad_novgorod", LEN+"/main.yml", 763),
        ("variant_name", "banska_bystrica2", BAL_VARIANT+"/main.yml", 766),
    ):
        d.add("id_"+key, [value], "官方资源对应的编辑器标识样本", f"{source}; {TOOL}{line}", "resource")
    for faction in main["turn_seq"]:
        d.add("id_live_faction", [faction], "编辑器当前生效阵营", f"{LEN}/main.yml#turn_seq; {TOOL}772", "resource")
        add("edit_scenario_trucks", [faction], "供给卡车字段按回合顺序生成", LEN+"/main.yml#turn_seq", 2055)
    for value in (True, False, "-"):
        d.add("id_propagate_changes_to_variants", [value], "基础关卡开关或变体无选项",
              f"{TOOL}768–770", "resource" if value == "-" else "model")
    d.add("id_confirm_delete_variant", ["banska_bystrica2"], "选中现有变体时预览删除询问",
          f"{BAL_VARIANT}/main.yml; {EDIT}736–741", note="只回放查词。")
    add("entity_ID", [popov["id"]], "波波夫集团军群的实体编号", LEN+"/hqs.yml#27", 1940)
    add("edit_hq_type", [popov["template"]], "编辑器选中实际 HQ 模板", LEN+"/hqs.yml#27", 1038)
    d.wrapped("id_edit_hq_general", "id_sov_popov_brief", "已配置将领",
              f"{LEN}/hqs.yml#27; {EDIT}1983–1985")
    for key, line in (("edit_hq_general", 1985), ("edit_hq_fp_eq_spec", 1996), ("menu_button_nationality", 1994)):
        add(key, ["-"], "编辑器空选项", "游戏字节码显式缺省值", line)
    for faction in ("soviet", "german"):
        add("menu_button_nationality", [faction], "已选装备所属国的标识", "base/data/entity_types/nationalities.yml",
            "1002–1004,1017–1022")
    add("edit_hq_fp_eq_spec", ["infantry"], "选中步兵装备", "游戏字节码显式装备分支", "1006–1012")
    spec_path = f"{SPEC}/sov_eng_dlc9.yml"
    d.wrapped("id_edit_hq_fp_eq_spec", d.read(spec_path)["name_brief"], "选中工兵专长",
              f"{spec_path}#name_brief; {EDIT}1017–1020")
    for branch in popov["branch_levels"]:
        for field, suffix, line in (("level", "", 1988), ("suppressed", "_suppression", 1990)):
            examples = {}
            for hq in hqs:
                levels = hq["branch_levels"].get(branch)
                if levels and field in levels:
                    examples.setdefault(levels[field], hq["id"])
            for amount, hq_id in sorted(examples.items()):
                add(f"edit_{branch}{suffix}", [amount], "编制分支等级或当前被压制数",
                    f"{LEN}/hqs.yml#{hq_id}.branch_levels.{branch}.{field}", line)
    for i, key in enumerate(("id_set_command_authority1", "id_set_command_authority2")):
        d.wrapped(key, "id_"+main["command_authority"][i], "关卡实际指挥机关",
                  f"{LEN}/main.yml#command_authority; {EDIT}{2073+i}")
    add("edit_scenario_weather_hint", [main["weather_hint"]], "关卡天气原始提示标识", LEN+"/main.yml#weather_hint", 2069)
    for key, line in (("id_env_name", f"{ENV}136"), ("id_edit_env_set_env", f"{ENV}87; {EDIT}819")):
        d.add(key, [main["env"]], "关卡当前环境配置", f"{LEN}/main.yml#env; {line}", "resource")
    description = d.read(LEN+"/ai_hints.yml")["targets"][0]["description"]
    add("ai_hint_edit", [description], "AI 提示条目的原始作者说明", LEN+"/ai_hints.yml#targets[0].description", 243)
    add("ai_hint_edit", [""], "提示未提供说明时的缺省空字符串", "游戏字节码显式字面量", 243)
    d.wrapped("id_edit_unit_hq", popov["name_brief"], "选择附属于波波夫司令部的单位",
              f"{LEN}/hqs.yml#27; {LEN}/units.yml#505; {EDIT}867")
    add("edit_unit_hq", ["-"], "单位未分配 HQ", "游戏字节码显式后备值", 867)
    examples = d.read(LEN+"/units.yml")
    for value in (0, 2):
        unit = next(u for u in examples if u["entr"] == value)
        add("edit_unit_entrenched", [value], "单位实际当前工事级数", f"{LEN}/units.yml#{unit['id']}.entr", 870)
    for amount, value in enumerate(("green", "regular", "veteran", "elite")):
        d.add("id_edit_unit_level", [value], f"经验等级索引 {amount}", f"lib/uoc2/state/constants.pyc:30; {EDIT}863", "resource")
    for value in ("no_retreat", "elastic_defense"):
        d.add("id_edit_unit_defense", [value], "编辑器单位的防御选项", f"{EDIT}2009,2019")
    for i in range(3):
        key = f"id_edit_unit_spec_{i}"
        add(f"edit_unit_spec_{i}", ["-"], "空专长槽", "游戏字节码显式后备值", 875)
        selected = next(((u, s) for u in examples for s in u["specs"] if s["idx"] == i), None)
        if selected:
            unit, specialist = selected
            path = f"{SPEC}/{specialist['type']}.yml"
            d.wrapped(key, d.read(path)["name_brief"], "已装备的原版专长",
                      f"{LEN}/units.yml#{unit['id']}.specs; {path}#name_brief; {EDIT}879–882")
    for faction in ("soviet", "axis"):
        source = next(s for s in d.read(LEN+"/supply_sources.yml") if s["faction"] == faction)
        add("edit_supply_source_faction", [faction], "改选供给源所属阵营", f"{LEN}/supply_sources.yml#{source['id']}", 1119)
    objectives = d.read(LEN+"/objectives.yml")
    for identifier in (1, 2, 8):
        record = next(t for t in objectives if t["id"] == identifier)
        origin = f"{LEN}/objectives.yml#{identifier}"
        add("edit_objective_faction", [record["player_faction"]], "实际目标所属玩家阵营", origin, 1190)
        d.wrapped("id_edit_objective_model", "id_obj_model_"+record["model"]["type"], "实际任务类型", f"{origin}; {EDIT}1195–1196")
        reward = record.get("reward")
        if not reward:
            continue
        d.wrapped("id_edit_objective_reward", "id_obj_reward_"+reward["type"], "额外目标的奖励类型",
                  f"{origin}; {EDIT}1213–1215")
        if "spec_type" in reward:
            add("edit_objective_reward_spec_type", [reward["spec_type"]], "已选目标奖励专长标识", origin, 1291)
        if "card_type" in reward:
            add("edit_objective_reward_card_type", [reward["card_type"]], "已选目标奖励卡标识", origin, 1287)
    for kind in ("armor", "infantry"):
        d.add("id_edit_objective_model_equipment", [kind], "损失上限目标的装备类型选项", f"{EDIT}1264–1267")
    add("edit_objective_model_spec_type", ["sov_eng_dlc9"], "专长限制目标原始标识", spec_path, "1272–1275")
    d.add("id_edit_campaign_unit_type", [None], "编辑器尚未选择战役单位类型", f"{EDIT}71,2084–2093", "resource")
    d.add("id_edit_pp_skin", [None], "苏军伞兵运输机模型未配置额外皮肤时的原始实参",
          f"base/assets/models/soviet_para_plane_meta.yml#skins; {EDIT}2030–2033; "
          "lib/uoc2/common/world_object.pyc:179–181; lib/engine/gl/model.pyc:220–223", "resource")
    for value in ("0 - private", "1 - friends only", "2 - public"):
        d.add("id_ws_item_visibility", [value], "工坊编辑器本地可见度菜单",
              f"{EDIT}369–372,389–393,409,490", "resource")
    for key, target, lines in (
        ("horizontal", (103, 100), "113–118"),
        ("side", (104, 101), "128–141"),
        ("corner", (102, 103), "145–158"),
    ):
        d.add(f"id_playable_area_{key}_line", [(100, 100), target], "编辑器输入边未对齐允许的六边形方向",
              f"{PA}{lines}", note="两个实参都是原始坐标元组。")
