"""Small constructed masks for negative controls. No game or fonts required."""
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

import a4_strike as strike


PLAIN = (b"\0\x01\0", b"\x10\0\0", b"\0\xf0\0")
STRUCK = (PLAIN[0], b"\xff" * 3, PLAIN[2])


def run(mask, width=3, skip=0, top=-1):
    return width, top, skip, mask


def sample(**changes):
    return dict(panel="score", name="地名", phase="opening", value="-/20", turn=1, deadline=4,
                suffix=" （第 4 回合）", strike=False, strike_value=False, strike_suffix=False,
                strike_description=False) | changes


class MaskTest(unittest.TestCase):
    def test_half_open_bounds_include_faint_pixels(self):
        line = strike._line(run(PLAIN), run(STRUCK))
        self.assertEqual(line["body_bounds"], [0, -1, 2, 2])
        self.assertEqual((line["line_y"], line["line_width"]), (0, 3))
        self.assertEqual((line["alpha_above"], line["alpha_below"], line["alpha_under_line"]),
                         (1, 240, 16))

    def test_no_line_hole_in_line_or_change_outside_line(self):
        for mask in (PLAIN, (PLAIN[0], b"\xff\xfe\xff", PLAIN[2]),
                     (PLAIN[0], b"\xff\xff\0", PLAIN[2]), (b"\0" * 3, *STRUCK[1:])):
            with self.subTest(mask=mask), self.assertRaisesRegex(ValueError, "broken strike"):
                strike._line(run(PLAIN), run(mask))

    def test_strike_must_cross_ink_and_leave_body_on_both_sides(self):
        for y in range(3):
            empty = list(PLAIN)
            empty[y] = b"\0" * 3
            marked = (empty[0], STRUCK[1], empty[2])
            with self.subTest(y=y), self.assertRaisesRegex(ValueError, "cross"):
                strike._line(run(empty), run(marked))

    def test_strike_cannot_change_geometry(self):
        for change in (dict(width=4), dict(top=0), dict(skip=1)):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "geometry"):
                strike._line(run(PLAIN), run(STRUCK, **change))

    def test_tail_allowed_only_for_identical_prefixed_original(self):
        original = [run(mask, width=4, skip=1) for mask in (PLAIN, STRUCK)]
        with patch.object(strike, "_render", side_effect=original * 2):
            self.assertEqual(strike._pair(None, "score", 150, "索契")["line_width"], 3)
        for options in (dict(width=4), dict(width=5, skip=1), dict(width=4, skip=2)):
            current = [run(mask, **options) for mask in (PLAIN, STRUCK)]
            with (self.subTest(options=options), patch.object(strike, "_render", side_effect=original+current),
                  self.assertRaisesRegex(ValueError, "exception")):
                strike._pair(None, "score", 150, "索契")

    def test_native_alignment_and_negative_bearing(self):
        calls = []

        def bitmap(style, px, text, on):
            calls.append((style, px, text, on))
            return tuple(b"\0\0" + row for row in PLAIN)

        raster = NS(rt=NS(ttf=NS(TTF_FontAscent=lambda h: 26)), _font=lambda *args: None,
                    width=lambda *args: 4, bitmap=bitmap)
        metrics = {"A": (0, 17, 0), "索": (-1, 20, 0), " ": (0, 0, 3)}
        with patch.object(strike, "_metrics", side_effect=lambda t, h, ch: metrics[ch]):
            self.assertEqual(strike._render(raster, "score", "score", 150, "索契", False),
                             run(PLAIN, width=4, skip=2, top=-10))
            self.assertEqual(calls, [("score", 22, " 索契", False)])
            raster.bitmap = lambda *args: (b"\1\0\0",)
            with self.assertRaisesRegex(ValueError, "clips"):
                strike._render(raster, "score", "score", 150, "索契", False)


class RowTest(unittest.TestCase):
    def test_native_and_forced_states_are_separate(self):
        for row in (sample(), sample(phase="deadline", turn=4, suffix=" (20)"),
                    sample(phase="captured", strike=True, value="20/20", suffix=""),
                    sample(phase="failed", strike=True, value="0/20", suffix="")):
            strike._state(row)
        for row in (sample(strike=True), sample(strike_suffix=True), sample(strike_value=True),
                    sample(phase="captured", strike=True, value="20/20"),
                    sample(phase="failed", strike=True, value="-/20", suffix=""),
                    sample(phase="opening", suffix=" (20)")):
            with self.subTest(row=row), self.assertRaises(ValueError):
                strike._state(row)
        with self.assertRaisesRegex(ValueError, "Incomplete stock"):
            strike.verify(None, [sample()])

    def test_score_frame_uses_pitch_and_cannot_hide_overflow(self):
        for k, frame in ((100, [232, -5, 15]), (150, [349, -7, 23]), (200, [464, -10, 30])):
            self.assertEqual(strike._frame("score", k), frame)
            w, t, b = frame
            strike._fit(frame, w, [0, t, w, b])
            for box in ([-1, t, w, b], [0, t-1, w, b], [0, t, w+1, b], [0, t, w, b+1]):
                with self.subTest(box=box), self.assertRaisesRegex(ValueError, "outside row"):
                    strike._fit(frame, w, box)

    def test_deadline_follows_advance_and_value_stays_at_right(self):
        line = strike._line(run(PLAIN), run(STRUCK))

        def side(field, text):
            self.assertEqual(field, "time")
            return (4, [1, 0, 4, 1]) if text == "-/20" else (5, [1, 0, 5, 1])

        for on, gap in ((False, 2), (True, 1)):
            result = {}
            strike._place(sample(), [13, -5, 15], line, side, on, result)
            self.assertEqual(result, dict(rows=1, name_turn=gap, turn_value=2))
        bad = lambda field, text: (4, [0, 0, 4, 1])
        strike._place(sample(), [13, -5, 15], line, bad, False, {})
        with self.assertRaisesRegex(ValueError, "name_turn"):
            strike._place(sample(), [13, -5, 15], line, bad, True, {})
        with self.assertRaisesRegex(ValueError, "name_value"):
            strike._place(sample(suffix=""), [7, -5, 15], line, bad, True, {})


if __name__ == "__main__":
    unittest.main()
