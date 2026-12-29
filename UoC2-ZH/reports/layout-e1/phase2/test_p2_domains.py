"""Check E1 parameter corpus against native call shape and locale lookup."""

from collections import defaultdict
from datetime import date
import dis
import unittest

from p2_shared import open_env, probe
from p2_args import replay
from p2_domains import collect


class DomainsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        context = open_env()
        cls.env = context.__enter__()
        cls.addClassCleanup(context.__exit__, None, None, None)
        cls.cases, cls.stats = collect(cls.env)
        cls.by_key = defaultdict(list)
        for case in cls.cases:
            cls.by_key[case["key"]].append(case)

    def test_all_e1_parameter_keys_have_a_disposition(self):
        self.assertEqual((self.stats["keys"], self.stats["branches"]), (185, 240))
        expected = {row["key"] for row in self.env.rows.values() if row["params"]}
        self.assertEqual(set(self.by_key), expected)
        self.assertEqual(set(self.stats["unresolved"]), {
            "id_sheet_hold_until_turn", "id_sheet_take_hold_turns",
            "id_tactical_unit_name_brief", "id_tactical_unit_name_full",
        })
        for case in self.cases:
            self.assertTrue(case["source"] and case["state"])
            self.assertEqual(case["args"] is None, case["evidence"] == "unresolved")

    def test_adjusted_objective_deadlines_follow_real_visible_models(self):
        cases = [case for case in self.by_key["id_sheet_take_by"]
                 if "battle_for_bavaria/objectives.yml#8;" in case["source"]]
        self.assertEqual({case["args"][0] for case in cases}, {11, 14, 16})
        turns = self.by_key["id_sheet_turn"]
        self.assertTrue(all(case["args"][0] > 1 for case in turns))
        self.assertTrue(any("objective_sheet.pyc:186–190" in case["source"] for case in turns))
        self.assertTrue(any("score_sheet.pyc:138–142" in case["source"] for case in turns))
        self.assertTrue(all(len(case["args"]) == 1 for case in self.by_key["idp_n_turns"]))

    def test_coordinates_use_each_original_call_shape(self):
        library = self.env.game/"lib/uoc2/main_screen/ctrl.pyc"
        code = next(c for c in probe.codes(probe.read_code(library.read_bytes()))
                    if c.co_qualname == "MainScreenCtrl.slot_ok__main_dialog_new_scenario")
        for line in (674, 678):
            instructions = [ins.opname for ins in dis.get_instructions(code) if ins.positions.lineno == line]
            self.assertEqual(instructions.count("LIST_EXTEND"), 2)
            self.assertIn("CALL_FUNCTION_EX", instructions)
        invalid = self.by_key["id_wrn_invalid_scenario_uv"][0]
        self.assertEqual(invalid["args"], [5, 5, 503, 368])
        self.assertTrue(all(type(value) is int for value in invalid["args"]))
        other = self.by_key["id_playable_area_horizontal_line"][0]
        self.assertEqual(other["args"], [(100,100),(103,100)])
        self.assertTrue(all(type(value) is tuple for value in other["args"]))

    def test_known_native_conversion_and_nested_sources(self):
        self.assertTrue(all(type(case["args"][0]) is date for case in self.by_key["id_date"]))
        force_pool = self.by_key["id_n_steps_mechanized"][0]
        self.assertEqual([type(a) for a in force_pool["args"]], [str, int])
        self.assertEqual(force_pool["inner_keys"], {"0":"id_uk_name_brief"})
        combat = self.by_key["id_combat_sheet_defender_suppression_reason"][0]
        self.assertEqual(combat["args"][0], "1")
        self.assertEqual(self.by_key["id_combat_sheet_defender_suppression_odds"][0]["args"], [70,30])
        reorg = self.by_key["id_transient_message_reorg"]
        self.assertEqual([case["inner_args"]["3"] for case in reorg], [[1],[2]])
        self.assertTrue(all(case["inner_keys"]["3"] == "idp_n_turns_caps" for case in reorg))
        reminders = self.by_key["id_hq_engineering_level_3_notification"]
        self.assertEqual([len(case["joined_keys"]["0"]) for case in reminders], [1,2])

    def test_three_languages_replay_native_arguments(self):
        unused = {"id_combat_sheet_armor_capped", "id_combat_sheet_arty_capped", "id_combat_sheet_naval_defensive_fire"}
        for case in self.cases:
            if case["args"] is None:
                continue
            with self.subTest(key=case["key"], args=case["args"]):
                result = replay(self.env, case)
                expected = "unused" if case["key"] in unused else "ok"
                self.assertEqual({lang:detail["status"] for lang,detail in result["translations"].items()},
                                 {lang:expected for lang in ("text","official","en")})


if __name__ == "__main__":
    unittest.main()
