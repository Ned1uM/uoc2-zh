"""Offline checks of case selection, font choice and unscaled column placement."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import a4_board as board


def samples():
    for scene in board.HEADERS[:2]:
        yield dict(scenario=scene, scene=scene, variant="", panel="score", difficulty="classic",
                   name="其他", phase="opening")
    for case, suffix, value in zip(board.SCORES, ("", "", " （第 12 回合）"), ("-/20", "20/20", "-/20")):
        scene, name, phase = case
        yield dict(scenario=scene, scene=scene, variant="", panel="score", difficulty="classic",
                   name=name, phase=phase, strike=phase == "captured", strike_value=False,
                   strike_suffix=False, suffix=suffix, value=value)


class Raster:
    def __init__(self):
        self.calls = []

    def width(self, style, px, title):
        return 306 if title == "short" else 307

    def bitmap(self, style, px, title, strike=False):
        self.calls.append((style, px, title, strike))
        w = {board.TALLINN: 271 if style == "old_score" else 282,
             board.SCORES[2][1]: 178, "-/20": 38, " （第 12 回合）": 112}.get(title, 55)
        return (b"\xff" * w,)

    def render(self, field, style, scale, text, strike):
        mask = self.bitmap(style, 15*scale//100, text, strike)
        return len(mask[0]), -10 if field == "score" else -11, 0, mask


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(board.a4_strike, "_render", Raster.render))

    def test_keep_classic_base_scenario_and_focus_order(self):
        rows = list(samples())
        rows.extend([dict(rows[2], variant="other"), dict(rows[2], difficulty="easy"),
                     dict(rows[2], panel="bonus")])
        titles, scores = board.examples(reversed(rows))
        self.assertEqual(titles, list(board.HEADERS))
        self.assertEqual(scores, rows[2:5])
        self.assertEqual([r["value"] for r in scores], ["-/20", "20/20", "-/20"])

    def test_cannot_substitute_failure_or_unstruck_text_for_completion(self):
        rows = list(samples())
        for change in (dict(phase="failed"), dict(strike=False), dict(strike_value=True)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                board.examples([*rows[:3], dict(rows[3], **change), rows[4]])
        with self.assertRaises(ValueError):
            board.examples([*rows, rows[3]])

    def test_header_size_switch_at_exact_native_threshold(self):
        raster = Raster()
        self.assertEqual(board.header_mask(raster, "Bold", "short", 307)[0], 37)
        self.assertEqual(board.header_mask(raster, "header", "long", 307)[0], 27)
        self.assertEqual(raster.calls, [("Bold", 37, "short", False), ("header", 27, "long", False)])

    def test_strike_only_on_name_and_right_aligned_values(self):
        completed = list(samples())[3]
        for prefix, anchor in (("old_", (18, 355)), ("", (12, 361))):
            raster = Raster()
            runs = board.score_runs(raster, completed, anchor, prefix)
            self.assertEqual([(x, y, tone) for x, y, _, tone in runs],
                             [(anchor[0], -10, board.NAME), (anchor[1]-55, -11, board.POINTS)])
            self.assertEqual(raster.calls, [(prefix+"score", 22, board.TALLINN, True),
                                            (prefix+"time", 22, "20/20", False)])

    def test_deadline_starts_after_name_and_overlap_is_rejected(self):
        row = list(samples())[4]
        raster = Raster()
        runs = board.score_runs(raster, row, (12, 361), "")
        self.assertEqual([(x, y, tone) for x, y, _, tone in runs],
                         [(12, -10, board.NAME), (190, -11, board.TURN), (323, -11, board.POINTS)])
        self.assertIn(("time", 22, row["suffix"], False), raster.calls)
        with self.assertRaisesRegex(ValueError, "overlaps"):
            board.score_runs(raster, row, (12, 339), "")


if __name__ == "__main__":
    unittest.main()
