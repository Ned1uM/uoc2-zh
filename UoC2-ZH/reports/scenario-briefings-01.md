# 关卡简报与形势说明复核

从 Gemini 第二批验收后的 15,161 条记录继续处理未派工的长文本，由主代理对照英中原文、具体关卡目标、已审地图名称、司令部名称和术语逐项直审。

| 分组 | 验收 | 实际改译 | 待裁决 |
|---|---:|---:|---:|
| [教程及短简报](../reviews/R_SCENARIO_BRIEF01.jsonl) | 29 | 8 | 0 |
| [西线任务简报](../reviews/R_SCENARIO_WEST_DISPATCH01.jsonl) | 27 | 5 | 0 |
| [西线形势说明](../reviews/R_SCENARIO_WEST_SITUATION01.jsonl) | 34 | 10 | 0 |
| [本体及东线任务简报](../reviews/R_SCENARIO_BASE_DISPATCH01.jsonl) | 40 | 8 | 1 |
| [本体及东线其余简报](../reviews/R_SCENARIO_BASE_RES01.jsonl) | 55 | 16 | 0 |
| [巴拉顿与莫斯科](../reviews/R_SCENARIO_BALATON_MOSCOW01.jsonl) | 29 | 6 | 0 |
| [顿河战役](../reviews/R_SCENARIO_DON01.jsonl) | 17 | 6 | 0 |
| 合计 | 231 | 59 | 1 |

关键修订包括防御点目标名称、在途司令部部署、机降师、英联邦部队、可战兵力点、莱茵河对岸桥头堡，以及战役简报中的行动方向、军制和条件语义。巴黎装甲战的 Char 称呼需另查对应装备，当时暂留待裁决，后来已核对并保留英文 Char 称号。

格式、复核分片及既有定向回归检查通过。累计 15,392/16,805（91.59%），距最终节点 1,413 条。当时 Gemini 第三批 602 条仍等待原始回稿。后续用户指定 Codex 直审并完成集中合并，详见 [最终验收](v1.5.0-acceptance.md)。
