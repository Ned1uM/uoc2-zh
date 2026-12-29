"""由官方名册、增援、地块与目标模型解析控件取值。路径相对 _packages/ 或游戏根目录。"""
from collections import Counter, defaultdict
from datetime import date
from e1_inputs import pinned, probe, require, yaml


UNIT = "lib/uoc2/common/sheets/unit_sheet.pyc"
OBJ = "lib/uoc2/common/sheets/objective_sheet.pyc"
SCORE = "lib/uoc2/common/sheets/score_sheet.pyc"
LEGEND = "lib/uoc2/common/sheets/legend_sheet.pyc"
WORLD = "lib/uoc2/game_world/ctrl.pyc"
EDIT = "lib/uoc2/scenario_editor/edit_ctrl.pyc"
CAMP = "lib/uoc2/main_screen/campaign_ctrl.pyc"
TYPES = "lib/uoc2/state/entities_view/unit.pyc"
MOVES = ("infantry", "mobile", "cavalry", "ski", "mountain", "fully_tracked")
FLAGS = ("aa", "at", "engineers", "no_retreat", "recon", "towed", "arty", "special", "lci", "ski")


def _load(file, default=None):
    if not file.is_file():
        return default
    data = yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader)
    return default if data is None else data


def _source(root, path, ident=None):
    return path.relative_to(root).as_posix() + (f"#{ident}" if ident is not None else "")


def _segments(doc):
    """对应 CampaignDoc.get_segment_start_date:543–546。保留各变体可能的战役段。"""
    starts = {x.parent.name: _load(x).get("start") for x in doc.glob("scenarios/*/main.yml")}
    choices = defaultdict(list)
    for path in sorted(doc.glob("fronts/*/segments/*/data.yml")):
        groups = [[tuple(s.partition(":")[::2]) for s in group]
                  for group in _load(path)["situations"] if group]
        if not groups:
            continue
        dates = [starts.get(tag) for tag, _ in groups[0]]
        day = min(dates) if all(isinstance(d, date) for d in dates) else None
        specific = _load(path.with_name("unit_types.yml"), {})
        for item in sorted({item for group in groups for item in group}):
            choices[item].append((path, day, specific))
    return choices


def _kind(unit, day, rules, chains):
    """CampaignDoc:585–610 + UnitTypes:73–81。数字替换编号不能当作兵种名。"""
    initial = unit["type"]
    direct = rules.get(unit["id"])
    if not direct:
        direct = rules.get(initial)
    if isinstance(direct, str):
        return direct
    chain = chains.get(initial)
    if not chain:
        return initial
    if day is not None:
        return next((kind for kind, start in reversed(chain) if day > start), chain[0][0])
    return None


def _entries(doc):
    """静态来源并集。所有基础表都单独可查，变体按 ID 覆盖/删除，在途表整表替换。"""
    filenames = ("units.yml", "enroute_units.yml", "prepositioned_assets.yml", "objectives.yml")
    for scenario in sorted(f for f in (doc/"scenarios").glob("*") if f.is_dir()):
        base = {}
        for variant in [None, *sorted(f for f in (scenario/"variants").glob("*") if f.is_dir())]:
            directory = variant or scenario
            deleted = _load(directory/"deleted_entities.yml", {}) if variant else {}
            tables = {}
            for name in filenames:
                file = directory / name
                loaded = [(file, x) for x in _load(file, [])]
                if not variant:
                    base[name] = loaded
                elif name == "enroute_units.yml":
                    loaded = loaded or base[name]
                else:
                    field = "pp_assets" if name == "prepositioned_assets.yml" else file.stem
                    exclude = set(deleted.get(field, ())) | {r["id"] for _, r in loaded}
                    loaded.extend(entry for entry in base[name] if entry[1]["id"] not in exclude)
                tables[name] = loaded
            yield scenario.name, variant.name if variant else "", directory, tables


def _unit_stats(index, roster, visible, incoming, actual_types, enroute_types, enroute_specs,
                full, ignored, cards):
    """按键聚合首例。保留名册存在、原始关卡出现、战役升级和在途来源的区别。"""
    root = index.pkgs
    definitions, kinds, movements, flags = {}, {}, {}, {}
    for path in sorted(root.glob("*/data/entity_types/unit_types/*.yml")):
        spec = _load(path)
        src = _source(root, path)
        key = spec["name_brief"]
        require(not spec.get("name_full"), "类型库出现了全名字段，请单独追踪")
        definitions[path.stem] = key
        kinds.setdefault(key, src)
        movements.setdefault(spec["movement"], src)
    direct, delayed = {}, {}
    for pool, target in ((actual_types, direct), (enroute_types, delayed)):
        for kind, (src, conditional) in pool.items():
            key = definitions[kind]
            if key not in target or target[key][1]:
                target[key] = (src, conditional, kind)
    for key, first in kinds.items():
        index.add(key, "add_menu#unit_types_item", first+" + lib/uoc2/scenario_editor/ctrl.pyc:976–1019",
                  "编辑器添加单位的类型菜单。原始类型代码 + 空格 + (短名)，按所选国籍筛选后最多 35 项，实际可达性未验。", True)
        ref, conditional, kind = direct.get(key, ("", True, None))
        source = f"base/data/entity_types/unit_types/{kind}.yml" if kind else first
        if ref:
            source += " + " + ref
        index.add(key, "sheet:unit#unit_type_font", source+f" + {TYPES}:226 + {UNIT}:109",
                  "主单位类型 name_brief。战役段及日期可改变实际兵种。" if ref else "仅见类型定义，未确认本局使用。", conditional)
        if key in delayed:
            ref, conditional, kind = delayed[key]
            source = f"base/data/entity_types/unit_types/{kind}.yml + {ref} + {WORLD}:4175–4195"
            index.add(key, "sheet:enroute_unit#unit_type_font", source,
                      "在途单位类型短名。按名册或战役段匹配，实际到达和已分配兵种取决于进度。", conditional)
    specs = {}
    for path in sorted(root.glob("*/data/entity_types/specialists/*.yml")):
        spec = _load(path)
        src = _source(root, path)
        key = spec["name_brief"]
        specs.setdefault(key, src)
        for flag in spec.get("flags", []):
            flags.setdefault(flag, src)
        if path.stem in enroute_specs:
            index.add(key, "sheet:enroute_unit#current_font",
                      src+" + "+enroute_specs[path.stem]+f" + {WORLD}:4185–4187 + {UNIT}:583",
                      "在途编成含该配属。仅排序首项可见，未复现存档中的实力和激活顺序。", True)
    for key, src in specs.items():
        index.add(key, "sheet:unit#current_font", src+f" + {TYPES}:25,214–221 + {UNIT}:518–519,582–584",
                  "选中配属分队时取当前首项 name_brief，排序取决于激活和攻防顺序。")
    for key, src in roster.items():
        deployed = visible.get(key)
        evidence = deployed or src
        condition = "部队白字按编号读名册 name_brief。"
        if not deployed:
            condition += "仅见名册或卡牌关联，未确认关卡出场。"
        index.add(key, "sheet:unit#unit_font", evidence+f" + lib/uoc2/state/entities/unit.pyc:73–86 + {UNIT}:101",
                  condition, not deployed)
        index.add(key, "edit_unit#name_brief", evidence+f" + {EDIT}:2002–2005",
                  "剧本编辑器初始化短名框。未见回填部队全称框。", not deployed)
        if key in incoming:
            ref = incoming[key]
            index.add(key, "game_enroute_menu#enroute_item", ref+f" + lib/uoc2/state/game/game.pyc:1101–1119 + {WORLD}:4074–4096,4122–4144",
                      "在途名单按行动方或敌方分组取短名，受回合和可见性限制。")
            index.add(key, "sheet:enroute_unit#unit_font", ref+f" + lib/uoc2/state/game/game.pyc:1089–1099 + {WORLD}:4175–4195",
                      "悬停在途部队才生成画布。优先用战役已分配部队，否则按编号建视图。")
    index.add("id_security_unit_name_brief", "sheet:unit#unit_font", f"{WORLD}:1211–1217 + {UNIT}:101",
              "临时警卫部队，参数为次序和已查词的国籍短名。另建的全称不作白字。")
    _unit_fixed(index, movements, flags)
    return dict(roster_keys=len(roster), placed_keys=len(visible), enroute_keys=len(incoming),
                roster_only=len(roster.keys()-visible.keys()), card_only=len(cards-visible.keys()),
                enroute_type_keys=len(delayed), type_keys=len(kinds), type_files=len(definitions),
                specialist_keys=len(specs), observed_movements=sorted(movements), observed_flags=sorted(flags),
                untyped_alternate_values=len(ignored), alternate_keys_in_dictionary=sorted(ignored.keys() & index.keys.keys()),
                full_keys=full, full_reference="UnitState:86 → entities_view/unit.pyc:225 保存全称。"
                    "unit_sheet:101 与 edit_ctrl:2005 读取短名，不推断全称有显示入口。")


def _unit_fixed(index, movement_sources, flag_sources):
    for panel in ("unit", "enroute_unit"):
        def bind(key, role, line, note, candidate=False, source=""):
            index.add(key, f"sheet:{panel}#{role}", source+f"{UNIT}:{line}", note, candidate)
        bind("id_sheet_experience", "exp_font", 286, "与经验数值同排。")
        for level in ("green", "regular", "veteran", "elite"):
            bind("id_sheet_xp_"+level, "exp_font", 299, "按 unit.exp 下标取经验级别。")
        bind("id_sheet_movement", "exp_font", 312, "移动类型行首。")
        for name in MOVES:
            src = movement_sources.get(name, "lib/uoc2/state/constants.pyc:13")
            for role, line, condition in (("exp_font", 336, "按当前 movement 拼接。"),
                                           ("movement_value_font", "315–328", "预置或借车时，显示被替代的移动类型。")):
                bind("id_sheet_movement_"+name, role, line, condition +
                     ("仅枚举定义，未在兵种表中见到。" if name not in movement_sources else ""),
                     name not in movement_sources, src+" + ")
        bind("idp_sheet_out_of_supply_n_turns", "exp_font", "346–352", "缺补给回合数，首参数为数值，分支取决于实参类型。")
        bind("idp_sheet_extra_supplies_n_turns", "exp_font", "361–367", "补给储备，原函数传数值 1，分支取决于实参类型。")
        for name, line in (("trench", 499), ("fort", 499), ("weak", 503)):
            bind("id_sheet_"+name, "current_font", line, "按工事等级或虚弱状态显示。")
        for name in ("attack", "defense", "armor", "artillery"):
            bind("id_sheet_spec_"+name, "spec_key_font", "632–636", "显示配属分队属性名。")
        for flag in FLAGS:
            src = flag_sources.get(flag, "lib/uoc2/state/entity_types/specialist_types.pyc:14")
            bind("id_sheet_spec_flag_"+flag, "spec_flags_font", "642–674",
                 "由当前配属分队 flags 拼接。" if flag in flag_sources else "仅见允许的标志，未在配属定义中见到。",
                 flag not in flag_sources, src+" + ")


def _units(index, docs, scenes):
    root = index.pkgs
    chains = {kind: table for file in sorted(root.glob("*/data/entity_types/unit_type_upgrades.yml"))
              for table in _load(file, []) for kind, _ in table}
    names, full, visible, incoming, ignored = {}, {}, {}, {}, {}
    kinds, delayed, specs, cards = {}, {}, {}, set()
    counts = Counter()
    for doc in docs:
        path = doc/"units.yml"
        roster = {r["id"]: r for r in _load(path, [])}
        for uid, row in roster.items():
            for field, output in (("name_brief", names), ("name_full", full)):
                if row[field] in index.keys:
                    output.setdefault(row[field], _source(root, path, uid))
        for card in _load(doc/"main.yml").get("card_type_units", []):
            for field in ("unit_id", "replacement_unit_id"):
                if card.get(field) in roster:
                    key = roster[card[field]]["name_brief"]
                    if key in index.keys:
                        cards.add(key)
        segments = _segments(doc)
        for scenario, variant, directory, tables in _entries(doc):
            scenes.append((doc, scenario, directory, tables["objectives.yml"]))
            exact = segments.get((scenario, variant))
            choices = exact or [item for (tag, _), items in segments.items() if tag == scenario for item in items]
            for filename in ("units.yml", "enroute_units.yml", "prepositioned_assets.yml"):
                enroute = filename == "enroute_units.yml"
                for source, outer in tables[filename]:
                    record = outer if filename == "units.yml" else outer.get("unit")
                    if not record:
                        continue
                    counts[filename] += 1
                    uid = record["id"]
                    unit = record if record.get("type") else roster[uid]
                    key, kind = unit["name_brief"], unit["type"]
                    ref = _source(root, path, uid) + " + " + _source(root, source, outer.get("id", uid))
                    if record.get("name_brief") and record["name_brief"] != key:
                        ignored.setdefault(record["name_brief"], ref)
                    if key in index.keys:
                        visible.setdefault(key, ref)
                        if enroute:
                            incoming.setdefault(key, ref)
                    active_types = {kind: (ref, False)}
                    for rule_file, day, rules in choices:
                        changed = _kind(unit, day, rules, chains)
                        if changed and changed != kind:
                            active_types[changed] = (ref+" + "+_source(root, rule_file), True)
                    for current, value in active_types.items():
                        if current not in kinds or kinds[current][1]:
                            kinds[current] = value
                        if enroute and (current not in delayed or delayed[current][1]):
                            delayed[current] = value
                    if enroute:
                        for spec in record.get("specs", []):
                            specs.setdefault(spec["type"], ref)
    return _unit_stats(index, names, visible, incoming, kinds, delayed, specs, full, ignored, cards) | {
        "deployment_rows_including_variants": dict(counts),
        "type_reference": "CampaignDoc.get_upgraded_unit_type:585–610；UnitTypes.get_history_unit_type:73–81。"
                          "段内升级、变体推断与名册默认兵种并列，未按存档选择唯一结果。"}


def _city(index):
    regular, editor, fallback = {}, {}, {}
    # 排除 english_channel/english_channel 重复嵌套目录，只用地图直接的 features。
    for path in sorted(index.pkgs.glob("*/data/maps/*/features/cities/*.yml")):
        for item in _load(path, []):
            for field, dest in (("label", regular), ("map_editor_label", editor)):
                key = item.get(field)
                if key in index.keys:
                    dest.setdefault(key, _source(index.pkgs, path, item["map_id"]))
                    if field == "map_editor_label" and item.get("label") == "__no_label__":
                        fallback.setdefault(key, _source(index.pkgs, path, item["map_id"]))
    for key, src in regular.items():
        index.add(key, "map:city#label", src+" + lib/uoc2/common/scalables.pyc:211–218,229–236",
                  "普通城市开启地名且同格无目标。占领动画分别取变化前后名称。")
        index.add(key, "edit_cities_name#name", src+" + lib/uoc2/map_editor/ctrl.pyc:460–465",
                  "地图编辑器城市名称框取 label。")
        index.add(key, "map:editor#label", src+" + lib/uoc2/common/world_view.pyc:588–606",
                  "编辑模式切换地图标注，优先取 label。")
    for key, src in editor.items():
        index.add(key, "edit_cities_name#map_editor_name", src+" + lib/uoc2/map_editor/ctrl.pyc:462–466",
                  "地图编辑器专用名称框取 map_editor_label。")
    for key, src in fallback.items():
        index.add(key, "map:editor#label", src+" + lib/uoc2/common/world_view.pyc:591–606",
                  "仅在 label 为 __no_label__ 时替代，程序追加英文 (Editor)。")
    return dict(ordinary=len(regular), editor=len(editor), editor_only=len(editor.keys()-regular.keys()),
                shared=len(regular.keys() & editor.keys()), editor_fallback=len(fallback))


# 目标面板 342–400。这里的 turns 和 hold 是传入绘制函数的字段，不是 YAML 原值。
_DESCRIPTIONS = {
    "take_by": (347, "take，传入期限"),
    "unit_survive_forever": (350, "unit_survive，turns=-1"),
    "unit_survive_turn": (352, "unit_survive，传入期限"),
    "unit_kill": (355, "unit_kill，turns=-1"),
    "unit_kill_turn": (357, "unit_kill，传入期限"),
    "loss_max_step": (360, "loss_max_step，传入阈值及当前计数"),
    "loss_max_spec": (363, "loss_max_spec，传入阈值及当前计数"),
    "prisoners": (366, "prisoners，传入阈值及当前计数"),
    "destroy_max": (369, "destroy_max，传入阈值及当前计数"),
    "hold": (374, "take_hold，turns=-1，hold=-1"),
    "hold_until_turn_1": (377, "take_hold，turns=-1，hold=0"),
    "hold_until_turn": (380, "take_hold，turns=-1，传入 hold"),
    "take_and_hold": (384, "take_hold，turns=0，hold=-1"),
    "take_hold_1_turn": (387, "take_hold，turns=0，hold=0"),
    "take_hold_turns": (390, "take_hold，turns=0，传入 hold"),
    "take_by_hold": (394, "take_hold，hold=-1，传入期限"),
    "take_by_hold_1_turn": (397, "take_hold，hold=0，传入期限"),
    "take_by_hold_turns": (400, "take_hold，传入期限及 hold"),
}


def _description(model, turns):
    kind = model["type"]
    if kind == "take_hold":
        stem = {-1: ("hold", "hold_until_turn_1", "hold_until_turn"),
                0: ("take_and_hold", "take_hold_1_turn", "take_hold_turns")}.get(
                    turns, ("take_by_hold", "take_by_hold_1_turn", "take_by_hold_turns"))
        return stem[{-1: 0, 0: 1}.get(model["hold"], 2)]
    if kind == "take":
        return "take_by"
    if kind == "unit_survive":
        return "unit_survive_forever" if turns == -1 else "unit_survive_turn"
    if kind == "unit_kill":
        return "unit_kill" if turns == -1 else "unit_kill_turn"
    return kind


def _visible(rows, length, extra):
    """GamelikeProxy 216–232 依阵营排序，面板最多共八项。"""
    groups = defaultdict(list)
    for path, row in rows:
        model = row["model"]
        kind = model["type"]
        turns = model.get("turns", 0)
        if turns > 0:
            turns += extra
        if kind in ("take", "take_hold") and turns <= 0:
            turns = length  # entities_view/objective.pyc:33–37
        order = not row["primary"], kind != "take_hold", kind, turns if kind in ("take", "take_hold") else 0
        groups[row["player_faction"]].append((order, path, row, turns))
    for group in groups.values():
        for _, path, row, turns in sorted(group, key=lambda x: x[0])[:8]:
            yield path, row, turns


def _sidebar_tokens(doc):
    # Conference.get_strategic_tokens:262–266。是否轮到这一会议由运行状态决定。
    result = {}
    for path in sorted(doc.glob("fronts/*/conferences/*.yml")):
        for track in (_load(path).get("tracks") or {}).values():
            for alt in track["alternatives"]:
                for token in alt.get("tokens", []):
                    result.setdefault(tuple(token), path)
    return result


def _objectives(index, docs, scenes):
    config = _load(index.pkgs/"base/config/game.yml")
    strategic = {doc: _sidebar_tokens(doc) for doc in docs}
    scenarios, descriptions, short, full, locations, map_names = {}, {}, {}, {}, {}, {}
    tokens, used, seen = {}, {}, set()
    for doc, tag, folder, rows in scenes:
        locale = folder/"locale.yml"
        scenarios.setdefault(_load(locale)["scenario_name"], _source(index.pkgs, locale))
        main = _load(doc/"scenarios"/tag/"main.yml")
        if folder.name != tag:
            main.update(_load(folder/"main.yml", {}))
        for path, row in rows:
            ref = _source(index.pkgs, path, row["id"])
            if ref in seen:
                continue
            seen.add(ref)
            key = row["name_brief"]
            short.setdefault(key, ref)
            if row.get("name_full"):
                full.setdefault(row["name_full"], ref)
            if row["model"].get("uv") is not None:
                map_names.setdefault(key, ref)
            if not row["primary"] and row["reward"]["type"] == "token":
                token = row["reward"]["token"]
                tokens[ref] = key, token, strategic[doc].get((tag, token))
        adjustable = "no_length_modification" not in main.get("flags", [])
        for level in ("classic", "normal", "easy"):
            extra = config["extra_turns_on_objectives"].get(level, 0) if adjustable else 0
            more = config["extra_turns_on_scenario_length"].get(level, 0) if adjustable else 0
            for path, row, turns in _visible(rows, main["base_num_turns"]+more, extra):
                ref = _source(index.pkgs, path, row["id"])
                key, kind = row["name_brief"], row["model"]["type"]
                primary = row["primary"]
                name = "主要" if primary else "额外"
                used[ref] = key, kind, primary
                details = locations.setdefault((key, name, kind), [ref, set()])
                if kind in ("take", "take_hold"):
                    details[1].add(turns)
                if not primary:
                    descriptions.setdefault(_description(row["model"], turns), ref)

    for key, ref in scenarios.items():
        index.add(key, "sheet:objective#title_font", ref+f" + {OBJ}:93–117", "场景 locale.scenario_name，追踪目标时。")
        index.add(key, "sheet:score#title_font", ref+f" + {SCORE}:77–101", "场景 locale.scenario_name，追踪分数时。")
    for key, ref in short.items():
        index.add(key, "edit_objective#name_brief", ref+f" + {EDIT}:1952", "编辑器初始化目标短名。")
    for key, ref in full.items():
        index.add(key, "edit_objective#name_full", ref+f" + {EDIT}:1953", "编辑器初始化目标全称。未据此绑定面板和地图。")
    for key, ref in map_names.items():
        index.add(key, "map:city#objective", ref+" + lib/uoc2/state/proxy/visibility.pyc:58,92 + "
                  "lib/uoc2/common/gamelike_view.pyc:609–613 + lib/uoc2/common/scalables.pyc:211–218",
                  "有坐标的目标，所属视角可见且未失败。开启地名时优先用短名。")
    for (key, name, kind), (ref, turns) in locations.items():
        primary = name == "主要"
        trigger = name+"目标 "+kind+"，按当前视角取前八项。"
        if turns:
            listed = sorted(turns)
            trigger += f"期限示例 {listed[0]}–{listed[-1]} 回合，随难度或关卡长度变化。" if len(turns)>1 else f"期限示例 {listed[0]} 回合。"
        if primary:
            index.add(key, "sheet:objective#objective_font", ref+f" + {OBJ}:125–194",
                      trigger+"未夺取且早于期限时，与 id_sheet_turn 共行。")
        else:
            index.add(key, "sheet:objective#bonus_name_font", ref+f" + {OBJ}:200–214,297–306,337–339",
                      trigger+"下行为模型说明。")
        score = {"unit_kill": "程序拼接 Destroy + 空格 + 短名。",
                 "unit_survive": "程序拼接 Keep + 空格 + 短名 + 空格 + Alive。"}
        note = score.get(kind, "取目标短名。") if not primary else "取目标短名。"
        index.add(key, "sheet:score#objective_font", ref+f" + {SCORE}:110–158,253–262",
                  trigger+note+"右侧分值独立绘制。")
    for ref, (key, token, proof) in tokens.items():
        evidence = ref+" + lib/uoc2/state/campaign/campaign.pyc:663–688,2072–2100"
        index.add(key, "campaign_sidebar_game#objective_desc", evidence+f" + {CAMP}:1854–1858,1917–1941",
                  f"战役侧栏，奖励 token={token}，未列为本次战略目标时。失败改红。")
        if proof:
            index.add(key, "campaign_sidebar_game#objective_desc_strategic_objectives_list",
                      evidence+" + "+_source(index.pkgs, proof)+f" + {CAMP}:1861–1865,1917–1941",
                      f"会议备选方案引用 token={token}。当前战线和会议列为战略目标才进此组。")
    for key, (line, condition) in _DESCRIPTIONS.items():
        proof = descriptions.get(key)
        index.add("id_sheet_"+key, "sheet:objective#bonus_description_font",
                  (proof+" + " if proof else "")+f"{OBJ}:302–306,{line}",
                  condition+("。" if proof else "。仅见模板分支，现行静态场景未命中。"), not proof)
    for key, panel, role, line, note in (
        ("no_name", "objective", "title_font", 93, "场景名查词为空时回退。"),
        ("no_name", "score", "title_font", 77, "场景名查词为空时回退。"),
        ("objectives", "objective", "subtitle_font", 122, "目标页副标题。"),
        ("score_sheet", "score", "subtitle_font", 105, "计分页副标题。"),
        ("bonus_objectives", "objective", "bonus_font", 329, "有额外目标且显示分组标题。"),
        ("not_defined", "objective", "objective_font", 181, "主要目标短名查词为空时回退。"),
        ("not_defined", "objective", "bonus_name_font", 339, "额外目标短名查词为空时回退。"),
        ("turn", "objective", "deadline", 190, "未夺取的主要目标，当前回合早于期限。"),
        ("turn", "score", "objective_font_turns", 142, "目标未完成且未失败，存在期限，早于期限。期满改用括号内分值。"),
        ("campaign_total", "score", "campaign_total", 226, "战役模式，传累计分数。"),
        ("total", "score", "total_font", 237, "传入关卡总分。正倍率另画。"),
    ):
        file = OBJ if panel == "objective" else SCORE
        index.add("id_sheet_"+key, "sheet:"+panel+"#"+role, f"{file}:{line}", note)
    for name in ("enemy_kia", "prisoners", "casualties", "destruction"):
        index.add("id_sheet_result_"+name, "sheet:score#result", f"{SCORE}:175–200", "统计项目名，数字或横线另画。")
    prefixed = [k for k, kind, main in used.values() if not main and kind in ("unit_kill", "unit_survive")]
    return dict(tables=len({s.split("#")[0] for s in seen}), raw_rows=len(seen), in_panel_rows=len(used),
                short_keys=len(short.keys() & index.keys.keys()), full_keys=len(full.keys() & index.keys.keys()),
                short_literal=sorted(short.keys()-index.keys.keys()), full_literal=sorted(full.keys()-index.keys.keys()),
                map_keys=len(map_names.keys() & index.keys.keys()), header_keys=len(scenarios.keys() & index.keys.keys()),
                scenes=len(scenes), token_rows=len(tokens), strategic_candidates=sum(bool(x[2]) for x in tokens.values()),
                descriptions_with_rows=sorted(descriptions), english_prefix_rows=len(prefixed),
                english_prefix_keys=len(set(prefixed)), unrepresented_rows=sorted(seen-used.keys()))


def _legend(index):
    # 原版 legend_sheet:108–222，沿用 D2 a2_legend 中按分组常量枚举的方法。
    code = probe.read_code(pinned(index.game/LEGEND, "acf8273e1ba91841804b313ecd74c5b52f413a4afe9308bd0d8b3f0d3c10f0b5"))
    render = next(c for c in probe.codes(code) if c.co_name == "_render_legend_sheet")
    groups = [v for v in render.co_consts if isinstance(v, tuple) and v and isinstance(v[0], tuple)]
    terrain = _load(index.pkgs/"base/config/terrain/terrain.yml")
    keys = set()
    for name in terrain["types"]:
        if name not in terrain["special"]["sea_types"]:
            key = "id_terrain_"+name
            keys.add(key)
            index.add(key, "sheet:legend#terrain_column", "base/config/terrain/terrain.yml + "+LEGEND+":108–146",
                      "地形视角，排除海域，双列图标及文字。")
    sections = (("supply_legend", 150), ("movement_legend", 151), ("weather_legend", 152),
                ("terrain", 173), ("supply_legend", 174), ("hexside", 191), ("supply_legend", 192),
                ("hexside", 209), ("supply_legend", 210))
    for (prefix, line), group in zip(sections, groups, strict=True):
        for name, _ in group:
            key = f"id_{prefix}_{name}"
            keys.add(key)
            index.add(key, "sheet:legend#objective_font", f"{LEGEND}:{line},248–272",
                      "部署补给视角专用。" if line == 210 else f"图例分组 {prefix}，图标与文字共行。")
    require(len(keys) == 40, "D2 地图图例键数不符")
    index.add("id_sheet_map_legend", "sheet:legend#title_font", LEGEND+":68–92", "图例与计分页共用标题样式。")
    for view in ("terrain", "movement", "weather", "supply", "edit_supply", "enemy_supply"):
        index.add("id_"+view+"_view", "sheet:legend#subtitle_font", LEGEND+":94–97",
                  "查词后转大写。部署补给映射 edit_supply，其余取当前视角。")
    return dict(body_keys=len(keys), views=7)


def collect(index):
    docs = sorted(index.pkgs.glob("*/data/*/*.usc"))
    scenes = []
    units = _units(index, docs, scenes)
    return dict(unit=units, objectives=_objectives(index, docs, scenes), cities=_city(index), legend=_legend(index))
