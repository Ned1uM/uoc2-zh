"""Tests for a common unit-only anchor across both UI scales."""
import hashlib
import json
from pathlib import Path
import unittest
import d1_position as pos


class PairedSelection(unittest.TestCase):
    def test_no_double_rounding_for_odd_anchor(self):
        self.assertEqual(pos.anchor_for(25, 150), 37)
        self.assertEqual(pos.anchor_for(25, 100), 25)
        self.assertEqual(pos.anchor_for(28, 150), 42)

    def test_half_to_even_depends_on_target_position(self):
        self.assertEqual(pos.y_shift(28, 27, 17, 26), 0)
        self.assertEqual(pos.y_shift(28, 25, 17, 26), -2)
        self.assertEqual(pos.y_shift(28, 25, 18, 22), -3)

    def test_require_space_on_each_side_at_each_scale(self):
        wide = [(2, 2, 2), (3, 3, 3)]
        narrow = [(2, 2, 2), (2, 3, 3)]
        self.assertTrue(pos.acceptable(wide))
        self.assertFalse(pos.acceptable(narrow))
        self.assertFalse(pos.acceptable([(2,1,2), (3,3,3)]))
        self.assertFalse(pos.acceptable([(2,2,2), (3,3,-1)]))
        with self.assertRaises(ValueError):
            pos.acceptable([(2,2,2)])

    def test_one_row_clearance_does_not_hide_overlapping_columns(self):
        art = {18: {1, 2, 3}, 19: {8}, 20: {2, 3}}
        title = {20: {9, 10}, 21: {8, 9}}
        sub = {23: {8, 9}, 24: {10}}
        self.assertEqual(pos.clearance(art, title, sub, -2, 0), (-1, 18, 3))
        self.assertEqual(pos.clearance(art, title, sub, -1, 0), (0, 19, 2))
        self.assertEqual(pos.clearance(art, title, sub, 0, 0), (5, 20, 1))


class Positions(unittest.TestCase):
    def test_archived_combinations(self):
        folder = Path(__file__).resolve().parent
        stored = json.loads((folder / "d1-position.json").read_text("utf8"))
        self.assertEqual(stored["inputs_sha256"], hashlib.sha256((folder / "d1-clearance.json").read_bytes()).hexdigest())
        self.assertFalse(stored["live"])
        self.assertTrue(stored["controls_restored"] and stored["fixed_window"])
        self.assertEqual(stored["tiers"], list(pos.LEVELS))
        for family, result in stored["families"].items():
            rows = result["design"]
            self.assertEqual([row["y"] for row in rows], list(pos.ANCHORS))
            best = max(rows, key=lambda row: (pos.score(row["selected"]), row["y"]))
            self.assertEqual((best["selected"], best["y"]), (result["selected"], result["anchor"]))
            self.assertEqual((best["y"], best["pass_excluding_16"]), {"smiley": (18, 6), "upright": (24, 1)}[family])
            for n, choices in result["per_title_gaps"].items():
                valid = [tier for tier in pos.LEVELS if pos.acceptable(choices[tier])]
                self.assertEqual(result["selected"][n], (valid or [None])[0])
            self.assertEqual(len(result["measured"]), 14)
            for row in result["measured"]:
                n = str(row["n"])
                self.assertNotEqual(row["trial"], "extra16")
                tiers = result["per_title_gaps"][n]
                self.assertEqual(row["distances"], tiers[row["trial"]][row["scale"] == 150])
                if result["selected"][n] not in (None, "extra16"):
                    self.assertEqual(row["portrait_hits"] + row["subtitle_hits"], 0)


if __name__ == "__main__":
    unittest.main()
