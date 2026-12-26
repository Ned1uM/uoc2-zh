"""Offline Alpha 4 regression checks using single-scanline masks."""
import csv
from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import a4_report as report


TURN = " （第 7 回合）"
POINTS = " (20)"
NORD = report.NORDLAND
# Source title, A3 title, A4 title, full score, opening score.
ADVANCES = {15: (350, 185, 191, 37, 25), 22: (513, 271, 282, 55, 38), 30: (700, 369, 383, 75, 52)}


def row(panel, name, suffix="", value="", strike=False):
    return dict(panel=panel, name=name, suffix=suffix, value=value, strike=strike, strike_value=False,
                strike_suffix=False, scene="塔林", turn=1, difficulty="classic",
                phase="captured" if strike else "opening", state="已完成" if strike else "开局")


ROWS = [row("primary", "主", TURN), row("bonus", "附"), row("description", "说明"),
        row("score", "计", TURN, "-/20"), row("score", "计", POINTS, "-/20"),
        row("score", NORD, "", "-/20"), row("score", NORD, "", "20/20", True)]
EXTRA = [row("description", "当前 999")] * 2
SELECTED = {p: {r["name"]: 300 for r in ROWS+EXTRA if r["panel"] == p} for p in report.FIELDS}


class Masks:
    def __init__(self, mutate=None, added=0, left=3):
        self.mutate, self.added, self.left = mutate, added, left

    def width(self, style, px, text, strike=False):
        original = style in ("Bold", "Regular")
        if text == TURN:
            return 20 if original else 15
        if text == POINTS:
            return 10
        if text == NORD and style in ("Bold", "score", "old_score"):
            source, old, current, _, _ = ADVANCES[px]
            return {"Bold": source, "old_score": old, "score": current + self.added}[style]
        if text in ("20/20", "-/20"):
            return ADVANCES[px][3 if text == "20/20" else 4]
        return 100 if original else 80

    def bitmap(self, style, px, text, strike=False):
        width = self.width(style, px, text, strike)
        left = self.left if text in (TURN, POINTS) else 0
        alpha = 2 if self.mutate == (style, px, text, strike) else 1
        return (bytes(left) + bytes([alpha]) * (width-left),)

    def missing(self, style, px, chars):
        return []

    def padded(self, style, px, text):
        return False

    def stats(self, style, px, text, strike):
        return self.width(style, px, text, strike), 1, b""


def baseline():
    def ink(width):
        return dict(width=width, ink_height=1, ink_pixels=width, alpha_sum=width)

    target = dict(panel="score", name=NORD, source=ink(513), a3=ink(271),
                  states=[dict(scene=r["scene"], phase=r["phase"], state=r["state"],
                               strike=r["strike"], rows=1) for r in ROWS if r["name"] == NORD])
    prior = dict(widths={}, nordland={"score": {}}, extremes={"samples": [target]})
    for panel, rules in SELECTED.items():
        detail = prior["widths"][panel] = dict(selected_names=len(rules),
                                               stock_rules=2 if panel == "score" else 1, scales={})
        for scale, px, original, objective, score in (
                ("100", 15, 169, 177, 224), ("150", 22, 255, 267, 337), ("200", 30, 338, 354, 448)):
            source, old, _, value, _ = ADVANCES[px]
            prior["nordland"]["score"][scale] = dict(a3={"width_px": old}, score_value_px=value,
                                                       remaining_px=score-old-value)
            if panel == "score":
                count, original, area, before, after = 4, score, score, source+value, old+value
            elif panel == "primary":
                count, area, before, after = 1, objective, 120, 95
            else:
                count, area, before, after = 1, objective, 100, 80
            detail["scales"][scale] = dict(rows=count, original_budget=original, budget=area,
                                           minimum_gap_before=original-before, minimum_gap_after=area-after,
                                           overflow_before=2 if panel == "score" else 0, overflow_after=0)
            if panel == "description":
                detail.setdefault("supplement", {})[scale] = dict(detail["scales"][scale], rows=2)
    return prior


class ReportTest(unittest.TestCase):
    def test_all_panels_and_generated_rows(self):
        widths, raw = report.analyze(Masks(), ROWS, EXTRA, SELECTED, baseline())
        rows = list(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
        self.assertEqual(len(rows), 18)
        self.assertEqual(sum(r["正文像素变化"] == "是" for r in rows), 6)
        for scale, budget, free in (("100", 232, 4), ("150", 349, 12), ("200", 464, 6)):
            score = widths["score"]["scales"][scale]
            self.assertEqual((score["budget"], score["minimum_gap_after"]), (budget, free))
            self.assertEqual((score["changed_rows"], score["changed_body_variants"]), (2, 2))
            self.assertEqual((score["identical_suffix_variants"], score["identical_value_variants"]), (2, 2))
            extra = widths["description"]["supplement"][scale]
            self.assertEqual((extra["rows"], extra["identical_body_variants"]), (2, 1))
        focus = widths["score"]["scales"]["150"]["nordland"]
        self.assertEqual((focus["a4"]["width"], focus["width_change_px"], focus["widest_value_px"]), (282, 11, 55))
        timed = next(r for r in rows if r["缩放"] == "150%" and r["正文"] == "计")
        self.assertEqual([int(timed[k]) for k in ("A4正文宽", "A4后缀宽", "A4分值宽", "A4总宽", "A4余量")],
                         [80, 15, 38, 133, 216])

    def test_same_width_pixel_drift_including_sides_and_generated_counts(self):
        for mutation in (("primary", 24, "主", False), ("bonus", 14, "附", False),
                         ("old_description", 28, "当前 999", False), ("score", 15, "计", False),
                         ("turn", 18, TURN, False), ("time", 30, TURN, False),
                         ("time", 15, POINTS, False), ("time", 22, "20/20", False)):
            with self.subTest(mutation=mutation), self.assertRaisesRegex(ValueError, "pixel change"):
                report.analyze(Masks(mutation), ROWS, EXTRA, SELECTED, baseline())
        rows = [dict(r, strike=True) if r["panel"] == "bonus" else r for r in ROWS]
        with self.assertRaisesRegex(ValueError, "strike=True"):
            report.analyze(Masks(("bonus", 21, "附", True)), rows, EXTRA, SELECTED, baseline())

    def test_reject_incomplete_replays_and_false_baselines(self):
        prior = baseline()
        prior["widths"]["score"]["scales"]["200"]["minimum_gap_after"] += 1
        with self.assertRaisesRegex(ValueError, "reconstructed A3"):
            report.analyze(Masks(), ROWS, EXTRA, SELECTED, prior)
        with self.assertRaisesRegex(ValueError, "supplement"):
            report.analyze(Masks(), ROWS, EXTRA[:1], SELECTED, baseline())
        with self.assertRaisesRegex(ValueError, "adjacent"):
            report.analyze(Masks(), ROWS[:-1]+[dict(ROWS[-1], strike_value=True)], EXTRA, SELECTED, baseline())
        with self.assertRaisesRegex(ValueError, "reference pixels"):
            report.analyze(Masks(("old_score", 22, NORD, False)), ROWS, EXTRA, SELECTED, baseline())

    def test_only_the_complete_score_run_can_change(self):
        for style, text in (("bonus", NORD), ("score", NORD+"乙"), ("score", NORD.removeprefix("Destroy "))):
            with self.subTest(style=style, text=text), self.assertRaisesRegex(ValueError, "pixel change"):
                report._run(Masks((style, 22, text, False)), style, "Bold", 22, text)

    def test_full_score_including_strike_is_binding(self):
        with self.assertRaisesRegex(ValueError, "Nordland margin at 100%"):
            report.analyze(Masks(added=2), ROWS, EXTRA, SELECTED, baseline())
        with self.assertRaisesRegex(ValueError, "Overflow"):
            report.analyze(Masks(added=13), ROWS, EXTRA, SELECTED, baseline())

    def test_placed_gaps_use_new_padding_and_historical_floors(self):
        gaps = report.verify_gaps(Masks(), ROWS)
        self.assertEqual(len(gaps["150"]), 6)
        self.assertEqual(gaps["150"]["score_name_value"]["minimum"], 12)
        self.assertEqual(report.a3_gaps.budget("score", 150), 337)
        with self.assertRaisesRegex(ValueError, "score_name_turn"):
            report.verify_gaps(Masks(left=2), ROWS)


if __name__ == "__main__":
    unittest.main()
