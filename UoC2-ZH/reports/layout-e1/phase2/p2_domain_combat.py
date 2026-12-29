"""Argument conversion performed by the native combat details renderer."""

STATE = "lib/uoc2/state/game/combat.pyc"
SHEET = "lib/uoc2/common/sheets/combat_sheet.pyc"
CONFIG = "base/config/game.yml"
PREFIX = "id_combat_sheet_"


def collect(d):
    def add(key, args, state, producer, renderer, evidence="model", *, note=None, resource=None, inner=None):
        sources = [f"{STATE}:{producer}", f"{SHEET}:{renderer},621"]
        if resource:
            sources.insert(0, resource)
        d.add(PREFIX + key, args, state, "; ".join(sources), evidence, note=note, inner_keys=inner)

    def reason(key, token, initial, state, producer, renderer, evidence="model", resource=None):
        inner = PREFIX + token
        add(key, [*initial, d.local(inner)], state, producer, renderer, evidence,
            resource=resource, inner={len(initial): inner})

    config = d.read(CONFIG)
    for key, values, producer, state in (
        ("attacker_suppression", [(70, 25), (100, 0)], "217,1310,1406", "进攻方压制 1/2 步的概率"),
        ("armor_shift", [("-1.5",), ("2.0",)], "219", "装甲差值"),
        ("defender_sup", [("0.5",), ("1.5",)], "1056", "压制射击的预期压制量"),
        ("defender_armor_bonus", [(20, "entr"), (50, "fort")], "246–247,1319–1320", "防御工事的装甲百分比及工事类型"),
        ("defender_entr_removed", [(1,), (2,)], "238,1107", "确定移除的工事级数"),
        ("defender_to_ruin_fort", [(10,), (20,)], "1065", "现存要塞被击毁的百分比"),
    ):
        for args in values:
            renderer = "598–599" if key in {"armor_shift", "defender_sup"} else "612"
            add(key, args, state, producer, renderer)
    for key, value, producer, state in (
        ("armor_capped", "+2", "219–221", "装甲修正达到上限"),
        ("arty_capped", "+2", "223–225", "炮兵修正达到上限"),
        ("naval_defensive_fire", "-2", "240,1313,1409", "海军防御炮击的修正"),
    ):
        add(key, [value, ""], state, producer, "575–582", note="第二实参是没有原因时 join 产生的空字符串。")
    for key, token, value, source, state in (
        ("attacker_loss_shift", "veteran", "-1", "501–503,520", "常规攻击的攻方损失修正"),
        ("counterattacker_loss_shift", "veteran", "-1", "501–503,520", "反击方的损失修正"),
        ("defender_loss_shift", "no_retreat", "+1", "501–503,522", "坚守防守方的损失修正"),
        ("attacker_loss_shift_elastic_defense", "veteran", "-1", "501–503,522", "弹性防御反击中的原攻方损失修正"),
        ("retreat_shift", "no_retreat", "-2", "501–503,524", "坚守改变撤退概率"),
    ):
        reason(key, token, (value,), state, source, "575–582")
    for token, field, line in (("MTN", "combat_armor_penalty_armor", 149), ("FOR", "combat_armor_penalty_mechanized", 148)):
        reason("armor_penalty", token, (str(config[field]),), "地形上受到的装甲惩罚", "227–235", "575–582",
               resource=f"{CONFIG}:{line}")
    for token, field, line in (
        ("engineers", "naval_assault_beach_engineers_shift", 213),
        ("lci_specials", "naval_assault_beach_engineers_shift", 213),
        ("no_engineers", "naval_assault_beach_no_engineers_shift", 214),
    ):
        reason("beach", token, (str(config[field]),), "登陆作战的滩头修正", "1324–1328", "575–582",
               "resource", f"{CONFIG}:{line}")
    for token in ("entr", "fort", "MTN", "FOR", "CTY"):
        reason("defender_suppression_reason", token, ("1",), "压制 1 步由此条件保证", "505–511", "585–588")
    causes=[PREFIX+"fort",PREFIX+"FOR"]
    d.add(PREFIX+"defender_suppression_reason", ["1",", ".join(map(d.local,causes))],
          "压制 1 步，堡垒与森林两个原因同时成立的条件样本",
          STATE+":505–511,1154–1157 → "+SHEET+":585–588,621",joined_keys={1:causes})
    for key, token, source in (
        ("no_armor_shift", "naval_assault_", 1337), ("no_armor_penalty", "naval_assault_", 1344),
        ("no_arty_shift", "naval_assault_", 1349), ("no_terrain_shift", "para_drop_", 1420),
        ("no_weather_shift", "para_drop_", 1423), ("no_entr_shift", "para_drop_", 1426),
    ):
        reason(key, token, (), "登陆或空降跳过这项修正", source, "591–595", "resource")
    add("defender_to_remove_entr", [25], "压制射击移除一级工事的概率", "1058", "601–607", "resource")
    for probability in config["set_piece_attack_dfe_entr_table"]:
        if 0 < probability < 1:
            add("defender_multi_remove_entr", [2, int(100 * probability)], "带工兵的准备进攻移除两级工事的概率",
                "1105–1109", "601–610", resource=f"{CONFIG}:176")
    add("defender_to_ruin_city", [int(config["suppressive_fire_city_ruin_chance"] * 100)],
        "压制射击在默认指定规则下破坏完好城市的概率", "1062–1063", "612",
        resource=f"{CONFIG}:202")
    add("defender_suppression_odds", [70, 30], "钳制未命中保证压制条件时的固定赔率", "513", "612", "resource")
    add("defender_retreat", [100, "rearguard"], "后卫撤退确定发生", "517", "612", "resource",
        note="第二实参是程序内部的 rearguard 标识。")
