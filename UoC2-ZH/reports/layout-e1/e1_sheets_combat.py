"""沿战斗状态生产者到 combat_sheet 的查词分支。原版字节码仅读常量和行号。"""
from collections import Counter, defaultdict
import dis

from e1_inputs import probe, pinned, require


COMBAT = "lib/uoc2/state/game/combat.pyc"
UNIT = "lib/uoc2/state/entities/unit.pyc"
SHEET = "lib/uoc2/common/sheets/combat_sheet.pyc"
PREFIX = "id_combat_sheet_"
PINS = {
    COMBAT: "732610916d66bf468b484783284e3683e8d135a804a0be5f179db6f0050eea84",
    UNIT: "b821468cfa15fe666a2179ac9d834d28b0f2e139ef7172b3cfdaf687bc8eb8fa",
    SHEET: "5ff51d1cc952bdfcfe841c671fd437bff861e930048692046dbad9c63cfbafab",
}


def _events(game, path):
    """只从 add_condition/add_info* 紧接的字符串取事件名。拼接、改名和嵌套原因单列。"""
    code = probe.read_code(pinned(game/path, PINS[path]))
    for func in probe.codes(code):
        items = list(dis.get_instructions(func))
        for first, arg in zip(items, items[1:]):
            if (first.opname == "LOAD_ATTR" and first.argval in ("add_info", "add_condition", "add_info_value")
                    and arg.opname == "LOAD_CONST" and isinstance(arg.argval, str)):
                yield first.argval, arg.argval, first.line_number


def collect(index):
    used, counts = set(), Counter()

    def add(name, line, note, role="info_font", src=COMBAT, paint="555–621"):
        key = PREFIX + name
        if key in index.keys:
            used.add(key)
            counts[role] += 1
            index.add(key, "sheet:combat#"+role, f"{src}:{line} + {SHEET}:{paint}", note)

    for name, line in {"combat": 359, "pindown": 1129, "suppressive_fire": 1177,
                       "set_piece_attack": 1242, "assault_crossing": 1284,
                       "naval_assault": 1367, "para_drop": 1444}.items():
        add(name, line, f"非反击时按 combat_type={name} 拼标题。", "title_font", paint="545–552")
    index.add("id_combat_sheet_counterattack", "sheet:combat#title_font", SHEET+":545–552", "反击时改用固定标题。")
    used.add("id_combat_sheet_counterattack")
    counts["title_font"] += 1
    for name, line in (("retreat", 636), ("overrun", 654)):
        index.add("id_sheet_"+name, "sheet:combat#retreat_text_font", f"{SHEET}:{line}",
                  f"{name}_prob > 0 才绘制。百分比另用 retreat_num_font。")

    special = {
        "defender_armor_bonus": "攻击或登陆分支。第二参数为原文 entr 或 fort，未再查词。首参数为加成百分数。",
        "defender_retreat": "后卫部队分支传入 100、rearguard，按原值格式化。",
        "defender_suppression_reason": "佯攻压制原因。数值后另查工事、地形键，以逗号连接。",
        "defender_sup": "按一位小数格式化守方平均压制点数。",
        "armor_shift": "按一位小数格式化装甲修正。",
        "attacker_suppression": "传入两种压制概率的整数百分数。",
        "defender_suppression_odds": "无固定压制原因时传入两个整数百分数。",
    }
    sources = defaultdict(list)
    excluded = {"no_", "arty_shift", "defender_entr_remove_prob"}
    for path in (UNIT, COMBAT):
        for method, name, line in _events(index.game, path):
            if name not in excluded:
                sources[path, method, name].append(line)
    for (path, method, name), lines in sorted(sources.items()):
        if method == "add_condition":
            role, note = "condition", "攻击限制条件，带叉号。由状态检查写入，优先于说明。"
        else:
            role = "info_font"
            if name in ("armor_penalty", "naval_defensive_fire", "beach", "armor_capped", "arty_capped"):
                note = "首值加正负号。后续原因另查词并以逗号连接。"
            elif name.startswith("no_"):
                note = "战斗说明。按实参逐个查原因键并以逗号连接。"
            else:
                note = special.get(name, "状态写入信息列表后，按原实参格式化。")
        add(name, ",".join(map(str, lines)), note, role, path)
    for action, line in (("pindown", 1003), ("suppressive_fire", 1049), ("set_piece_attack", 1090)):
        add(f"no_{action}_attack_capability", f"146–148,{line}", f"司令部无 {action} 行动能力时拼接。", "condition")
    for i, suffix in enumerate(("to_remove_entr", "multi_remove_entr")):
        add("defender_"+suffix, "1058,1109", "defender_entr_remove_prob 改键。" +
            ("数量不是 1，传入数量与概率。" if i else "数量为 1，只传概率。"), paint="601–621")
    for name, line, condition in (("attacker_loss_shift", 520, "普通攻击方"),
                                  ("counterattacker_loss_shift", 520, "反击方"),
                                  ("defender_loss_shift", 522, "普通防御方"),
                                  ("attacker_loss_shift_elastic_defense", 522, "弹性防御时的攻击方"),
                                  ("retreat_shift", 524, "撤退")):
        add(name, f"501–503,{line}", condition+"修正。首值加符号，排序后的原因另查词。")

    # 以下是其他模板内的实参。不能用“词典中有对应键”推断防御装甲加成会查词。
    for reason in ("entr", "fort"):
        add(reason, "507–511,1154–1158", "嵌入 defender_suppression_reason 的工事原因。", paint="585–588,621")
    for reason in ("MTN", "BOC", "FOR", "CTY", "TUN", "SWP"):
        add(reason, "33–35,508–511,1154–1158", "嵌入 defender_suppression_reason 的地形原因。", paint="585–588,621")
    for reason in ("MTN", "FOR", "CTY", "fort_intact"):
        add(reason, "227–235", "嵌入 armor_penalty 的地形或固定工事原因。", paint="575–582,621")
    for reason in ("engineers", "lci_specials", "no_engineers"):
        add(reason, "1324–1328", "嵌入 beach 的登陆原因。", paint="575–582,621")
    for reason, line in {"veteran": 865, "elite": 867, "special_forces": 871, "green": 875,
                         "no_retreat": "878,898", "losses": 892, "retreated": 895,
                         "naval_assault_": 1382}.items():
        add(reason, f"501–503,520–524,{line}", "嵌入损失或撤退修正的原因列表。", paint="575–582,621")
    add("naval_assault_", "1337,1344,1349", "嵌入 no_armor_shift、no_armor_penalty 或 no_arty_shift。",
        paint="591–595,621")
    add("para_drop_", "1420,1423,1426", "嵌入空降的无地形、天气或工事修正说明。", paint="591–595,621")
    require("defender_armor_bonus" in {n for _, _, n in sources}, "战斗装甲加成路径变化")
    return dict(proven_keys=len(used & index.keys.keys()), routes=dict(counts),
                unassigned=sorted(k for k in index.keys if k.startswith(PREFIX) and k not in used),
                scope="拼键与绘字路径。条件优先，合计先取五项，再略去 arty_shift。不能据此确定具体排列或出现次数。")
