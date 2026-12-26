"""Small alpha masks for the Tallinn checks. No fonts or game files required."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import a4_ink as ink


class Masks:
    files = {"old_score": 0.3, "score": 0.4}

    def __init__(self, changed=None):
        self.changed = changed

    @staticmethod
    def outlines(step, text):
        return [(step*i+0.05, step*(i+1)-0.05) for i in range(len(text))]

    def bitmap(self, style, px, text, strike=False):
        if style.endswith("time"):
            if strike:
                raise AssertionError("The score value has no strike")
            return (b"\0" + b"\x01" * len(text) + b"\0\0",)
        if text != ink.TITLE:
            # The whole text can have its own layout, e.g. the ff in Buffs.
            return (b"\x80" if self.changed == (style, text, strike) else b"\xff",)
        step = self.files[style]
        row = bytearray(round(len(text)*step*px))
        for i in ink.VISIBLE:
            lo, hi = self.outlines(step, text)[i]
            a, b = round(lo*px), round(hi*px)
            row[a:b] = b"\xff" * (b-a)
        return (bytes(row), b"\xff" * len(row) if strike else bytes(len(row)))


class InkTests(unittest.TestCase):
    def test_three_scales_and_independent_right_anchor(self):
        with patch.object(ink.a3_nord, "_outlines", Masks.outlines):
            report = ink.verify(Masks())
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(report["reference_scale"], 150)
        for scale, a, b in (("100", 224, 232), ("150", 337, 349), ("200", 448, 464)):
            pair = report["scales"][scale]
            self.assertEqual((pair["a3"]["budget_px"], pair["a4"]["budget_px"]), (a, b))
            self.assertEqual(sum(pair["controls"].values()), 82)
            self.assertEqual(len(pair["a4"]["edges"]), 26)
            self.assertIn("y 肃", pair["a4"]["edges"])
        state = report["scales"]["150"]["a4"]["states"]
        self.assertFalse(state["-/20"]["strike"])
        for value in ("20/20", "0/20"):
            row = state[value]
            self.assertTrue(row["strike"])
            self.assertEqual((row["frame_left_px"], row["frame_right_px"]), (11, 15))
            self.assertEqual(row["ink_gap_px"], row["remaining_px"] + 1)

    def test_han_measure_excludes_prefix_digits_and_quotes(self):
        layout = Masks.outlines(0.4, ink.TITLE)
        row = bytearray(8 * len(ink.TITLE))
        for i in ink.VISIBLE:
            row[8*i+3:8*i+5] = b"\x7f\x80" if i in ink.HAN else b"\xff\xff"
        faint = bytes(min(1, v) for v in row)
        body = ink._body((faint, bytes(row)), layout, 20)
        han = body["han"]
        self.assertEqual((han["ink_height_px"], han["strong_rows"]), (2, 1))
        self.assertEqual((han["alpha_sum"], han["outline_width_px"]), (16*257, 16*6))
        self.assertEqual(han["strong_columns"], 16)
        self.assertEqual(han["strong_columns_by_character"], dict.fromkeys("肃清党卫军第北欧志愿装甲掷弹兵师", 1))

    def test_contact_uses_weakest_of_three_dividers_and_includes_threshold(self):
        layout = Masks.outlines(0.4, ink.TITLE)
        center = 8 * ink.TITLE.index("欧")
        for alpha in (127, 128):
            row = bytearray(8 * len(ink.TITLE))
            row[center-2:center+2] = bytes([alpha, 255, 255, 255])
            body = ink._body((bytes(row),), layout, 20)
            self.assertEqual(body["edges"]["北欧"]["bridge_alpha"], alpha)
            self.assertEqual(body["strong_contacts"], ["北欧"] if alpha == 128 else [])

    def test_wider_line_alone_and_crowded_pairs_fail(self):
        mask = Masks()
        old, new = [ink._body(mask.bitmap(style, 22, ink.TITLE), mask.outlines(step, ink.TITLE), 22)
                    for style, step in mask.files.items()]
        ink._check(old, new, 150)
        for field in ("strong_columns", "outline_width_px", "alpha_sum"):
            bad = deepcopy(new)
            bad["han"][field] = old["han"][field]
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "stroke coverage"):
                ink._check(old, bad, 150)
        for field, value in (("bridge_alpha", 128), ("outline_gap_px", 0)):
            bad = deepcopy(new)
            bad["edges"]["掷弹"][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "掷弹"):
                ink._check(old, bad, 150)

    def test_one_changed_pixel_in_any_control_is_detected(self):
        for group, names in ink.CONTROLS.items():
            for name in names:
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, group):
                    ink._controls(Masks(("score", name, True)), 22)

    def test_blank_or_overflow_is_not_a_pass(self):
        with self.assertRaisesRegex(ValueError, "Empty"):
            ink._extent((bytes(12),))
        with self.assertRaisesRegex(ValueError, "clearance"):
            ink._placement(Masks(), 150, "", 45)


if __name__ == "__main__":
    unittest.main()
