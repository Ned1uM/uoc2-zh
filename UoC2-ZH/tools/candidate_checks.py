"""Regression probes against decoded game strings, keyed by frozen row number."""
from project_status import require

# Representative values distinguish strict bounds, deadlines and argument order.
CASES = {
    4984: ((3,), "损失 3"),
    4985: ((2,), "受压制 2"),
    9891: ((4,), "存活至第 4 回合"),
    9893: ((5,), "在第 5 回合前消灭单位"),
    9894: ((9, 2), "兵力点损失少于 9 个（当前：2）"),
    9895: ((8, 3), "配属分队损失少于 8 支（当前：3）"),
    9896: ((7, 1), "俘获 7 人（当前：1）"),
    9900: ((4,), "守至第 4 回合"),
    9904: ((4,), "最迟第4回合占领并守住"),
    9905: ((4,), "最迟第4回合占领，守住1回合"),
    9906: ((4, 7), "最迟第4回合占领，守至第7回合"),
    9907: ((4,), "最迟第4回合占领"),
    9981: ((25, 10), "攻方受压制概率：1点 25%，2点 10%"),
    9985: ((30, 15), "守方受压制概率：1点 30%，2点 15%"),
    9986: ((2, "测试"), "守方受压制 2 点：100%（测试）"),
    9991: ((20,), "守方堑壕／堡垒降级概率：20%"),
    9992: ((2, 35), "守方堑壕／堡垒降级：2 × 35%"),
    9993: ((45,), "守方城市成废墟概率：45%"),
    9994: ((40,), "守方固定工事成废墟概率：40%"),
    9996: ((2,), "守方堑壕／堡垒降低 2 级"),
}
LINKS = [(5573, 9148), (6412, 9012), (6043, 9186)]
PHRASES = [(6736, "主要补给线"), (7877, "无须全部"), (7877, "第 2 回合开始"),
           (5609, "包围圈"), (4994, "遭围困")]


def regression(text):
    for n, (args, wanted) in CASES.items():
        require(text[n].format(*args) == wanted, f"参数或语义回归 {n}")
    for n, linked in LINKS:
        require(text[n].strip() and text[n].strip() in text[linked], f"名称不一致 {n}/{linked}")
    for n, phrase in PHRASES:
        require(phrase in text[n], f"关键措辞变化 {n}")
