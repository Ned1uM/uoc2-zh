"""Representative in-memory replay checks for the D2 corpus."""
from pathlib import Path
import unittest

from d2_cases import DEFAULT_ARCHIVE, DEFAULT_GAME, cases, load_dictionary


class CasesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = cases(DEFAULT_GAME, load_dictionary(DEFAULT_ARCHIVE))

    def row(self, panel, scenario, objective, difficulty="classic", phase="opening", variant=""):
        return next(row for row in self.rows
                    if (row["panel"], row["scenario"], row["objective"], row["difficulty"],
                        row["phase"], row["variant"]) ==
                    (panel, scenario, objective, difficulty, phase, variant))

    def test_primary_deadline_varies_by_difficulty(self):
        versions = [self.row("primary", "leningrad_novgorod", 1, level)
                    for level in ("classic", "normal", "easy")]
        self.assertEqual([row["suffix"] for row in versions],
                         [" （第 2 回合）", " （第 3 回合）", " （第 4 回合）"])
        self.assertTrue(all(row["value"] == "" and row["description"] == "" for row in versions))

    def test_bonus_description_is_a_different_line(self):
        row = self.row("bonus", "lyuban_offensive", 4, "easy")
        self.assertEqual(row["description"], "最迟第14回合占领并守住")
        self.assertEqual((row["suffix"], row["value"]), ("", ""))
        closed = self.row("bonus", "lyuban_offensive", 4, phase="failed")
        self.assertTrue(closed["strike"] and closed["strike_description"])

    def test_score_expiration_and_capture_keep_value_separate(self):
        row = self.row("score", "leningrad_novgorod", 1, phase="deadline")
        self.assertEqual((row["suffix"], row["value"]), (" (50)", "-/50"))
        closed = self.row("score", "leningrad_novgorod", 1, phase="captured")
        self.assertEqual((closed["suffix"], closed["value"]), ("", "50/50"))
        self.assertTrue(closed["strike"])
        self.assertFalse(closed["strike_suffix"] or closed["strike_value"])

    def test_score_uses_native_english_literals(self):
        destroy = self.row("score", "colmar_pocket", 4)
        keep = self.row("score", "portugal", 9)
        self.assertEqual(destroy["name"], "Destroy 第106装甲旅")
        self.assertEqual(keep["name"], "Keep 拯救意大利！ Alive")
        self.assertEqual((destroy["suffix"], destroy["value"]), ("", "-/20"))

    def test_failed_bonus_shows_zero_and_strikes_only_the_name_on_score_sheet(self):
        pending = self.row("score", "lyuban_offensive", 4)
        failed = self.row("score", "lyuban_offensive", 4, phase="failed")
        self.assertTrue(pending["suffix"])
        self.assertEqual(pending["value"], "-/20")
        self.assertEqual((failed["suffix"], failed["value"]), ("", "0/20"))
        self.assertTrue(failed["strike"])
        self.assertFalse(failed["strike_suffix"] or failed["strike_value"])

    def test_all_objective_tables_have_a_visible_sample(self):
        self.assertEqual(len({row["source"] for row in self.rows}), 2093)
        files = {row["source"].split("#")[0] for row in self.rows}
        self.assertEqual(len(files), 337)
        self.assertTrue(all(Path(name).name == "objectives.yml" for name in files))

    def test_synthetic_thresholds_keep_count_when_description_is_struck(self):
        below = self.row("bonus", "prague_moravia", 8, phase="near_limit")
        met = self.row("bonus", "prague_moravia", 8, phase="captured")
        lost = self.row("bonus", "prague_moravia", 7, phase="failed")
        self.assertEqual(below["description"], "战俘数至少 135（当前：134）")
        self.assertEqual(met["description"], "战俘数至少 135（当前：135）")
        self.assertEqual(lost["description"], "摧毁数量少于 3（当前：3）")
        self.assertFalse(below["strike_description"])
        self.assertTrue(met["strike_description"] and lost["strike_description"])

    def test_extra_description_samples_keep_parameter_order(self):
        from d2_cases import description_samples

        samples = description_samples(load_dictionary(DEFAULT_ARCHIVE))
        self.assertEqual(len(samples), 18)
        self.assertIn("战俘数至少 135（当前：108）", samples["id_sheet_prisoners"])
        self.assertIn("配属分队损失少于 24 支（当前：10）", samples["id_sheet_loss_max_spec"])
        self.assertIn("最迟第12回合占领，守至第24回合", samples["id_sheet_take_by_hold_turns"])


if __name__ == "__main__":
    unittest.main()
