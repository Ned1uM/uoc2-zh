"""Build 25892462 固定英文的离线路线回归。用 Python 3.14 运行。"""

import unittest

import routes


class FixedEnglishRoutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = routes.collect(routes.d2.DEFAULT_GAME, routes.d2.DEFAULT_ARCHIVE)

    def test_checked_in_csv_matches_live_inputs(self):
        self.assertEqual(routes.REPORT.read_bytes(), routes.serialize(self.rows).encode("utf8"))

    def test_stock_scope_and_unique_strings(self):
        rows = [r for r in self.rows if r["model"] in routes.ENGLISH_MODELS]
        self.assertEqual(len(rows), 26)
        self.assertEqual(len({r["path"] for r in rows}), 20)
        self.assertEqual(len({r["source"] for r in rows}), 24)
        self.assertEqual(sum(r["model"] == "unit_survive" for r in rows), 3)
        self.assertEqual({r["face"] for r in rows}, {"Score"})
        self.assertTrue(all(not r["primary"] and 1 <= r["rank"] <= 8 for r in self.rows))

    def test_real_examples_keep_separate_source_instances(self):
        samples = {
            "科尔马包围圈": ("allies", 4, 23, 4, "Destroy 第106装甲旅", 2),
            "战斧行动": ("allies", 8, 107, 7, "Keep 第6皇家坦克团 Alive", 1),
            "塔林-采西斯战役": ("soviet", 7, 82, 7, "Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师", 1),
        }
        for scene, (*expected, count) in samples.items():
            with self.subTest(scene=scene):
                matches = [r for r in self.rows if r["scene"] == scene]
                self.assertEqual(len(matches), count)
                self.assertEqual(len({r["path"] for r in matches}), count)
                for row in matches:
                    self.assertEqual([row[k] for k in ("faction", "number", "line", "rank", "source")], expected)

    def test_kurland_is_a_distinct_bonus_and_score_route(self):
        rows = [r for r in self.rows if r["key"] == routes.RAW_LABEL]
        self.assertEqual({r["face"]: r["font_slot"] for r in rows}, {
            "Bonus": "objective.bonus_name_font", "Score": "score.objective_font",
        })
        for row in rows:
            self.assertEqual((row["number"], row["line"], row["faction"], row["model"], row["rank"]),
                             (5, 76, "soviet", "prisoners", 6))
            self.assertEqual(row["source"], routes.RAW_LABEL)
            self.assertEqual(set(row["placements"].split()), {
                f"{variant}/{level}=6" for variant in ("base", "jugla") for level in routes.DIFFICULTIES
            })

    def test_out_of_scope_primary_and_localized_prisoner_names(self):
        primary = {"name_brief": "id_unit", "primary": True, "model": {"type": "unit_kill"}}
        prisoners = {"name_brief": "id_prisoners", "primary": False, "model": {"type": "prisoners"}}
        self.assertEqual(routes.fixed_faces(primary), ())
        self.assertEqual(routes.fixed_faces(prisoners), ())


if __name__ == "__main__":
    unittest.main()
