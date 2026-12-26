"""Adjacent ink boundary tests using one-row masks, without the game."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), str(HERE.parent / "a2"), *sys.path]):
    import a2_gaps
    import a3_gaps


TURN = " （第 7 回合）"
POINTS = " (50)"


def sample(panel, suffix):
    return dict(panel=panel, name="地名", suffix=suffix, value="-/50" if panel == "score" else "",
                strike=not suffix, strike_suffix=False, strike_value=False)


ROWS = [sample("primary", TURN), sample("score", TURN), sample("score", POINTS),
        sample("score", ""), sample("bonus", "")]


class Masks:
    """Make the four tightened gaps exactly meet their limits in the default case."""
    def __init__(self, shrink=None):
        self.shrink = shrink

    def width(self, style, px, text, strike=False):
        if style == "primary":
            return {16: 142, 24: 210, 32: 285}[px] + int(px == 24 and self.shrink == "primary_name_turn")
        if style == "turn":
            return {12: 34, 18: 51, 24: 68}[px]
        if style == "score":
            return {15: 135, 22: 202, 30: 270}[px]
        if text == "-/50":
            return {15: 25, 22: 35, 30: 50}[px]
        kind = "score_turn_value" if text == TURN else "score_points_value"
        return {15: 63, 22: 95, 30: 127}[px] + int(px == 22 and self.shrink == kind)

    def padded(self, style, px, text):
        return False

    def bitmap(self, style, px, text, strike):
        width = self.width(style, px, text, strike)
        left = 0
        if style == "time" and text == TURN:
            left = 2 - int(px == 22 and self.shrink == "score_name_turn")
        right = int(style == "score" and not strike)
        # Even a nearly transparent final column counts as ink.
        return (b"\0" * left + b"\1" * (width - left - right) + b"\0" * right,)


class InkGapsTest(unittest.TestCase):
    def test_only_objective_padding_changes(self):
        for scale, objective, score in ((100, 177, 224), (150, 267, 337), (200, 354, 448)):
            for panel in ("primary", "bonus", "description"):
                self.assertEqual(a3_gaps.budget(panel, scale), objective)
            self.assertEqual(a3_gaps.budget("score", scale), score)
        self.assertEqual(a2_gaps.budget("primary", 150), 255)

    def test_equal_to_floor_passes_with_all_six_pairs(self):
        results = a3_gaps.verify(Masks(), iter(ROWS))
        for scale, pairs in results.items():
            self.assertEqual(len(pairs), 6)
            self.assertTrue(all(item["rows"] == 1 for item in pairs.values()))
            if scale != "150":
                self.assertEqual(pairs["primary_name_turn"]["minimum"], 1)
                self.assertEqual(pairs["score_turn_value"]["minimum"], 1)
        for pair, floor in a3_gaps.LIMITS_150.items():
            stats = results["150"][pair]
            self.assertEqual((stats["minimum"], stats["required"]), (floor, floor))

    def test_one_pixel_below_each_floor_fails(self):
        for pair in ("primary_name_turn", "score_name_turn", "score_turn_value", "score_points_value"):
            with self.subTest(pair=pair), self.assertRaisesRegex(ValueError, pair):
                a3_gaps.verify(Masks(pair), ROWS)

    def test_missing_points_row_is_not_a_pass(self):
        with self.assertRaisesRegex(ValueError, "Missing adjacent fields"):
            a3_gaps.verify(Masks(), [r for r in ROWS if r["suffix"] != POINTS])


if __name__ == "__main__":
    unittest.main()
