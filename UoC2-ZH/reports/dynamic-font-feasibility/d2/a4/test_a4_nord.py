"""Nordland score plan and mounted-mask invariants without a game install."""
import unittest

import a4_nord as nord


TEXT = 'Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师'


class PlanTests(unittest.TestCase):
    def test_only_the_complete_mixed_title_is_eligible(self):
        self.assertEqual(nord.SCORE, TEXT)
        for other in (TEXT[8:], TEXT[:8], TEXT[:-1], TEXT + "乙", "甲" + TEXT,
                      " " + TEXT, TEXT + " ", TEXT.replace("11", "1"), TEXT.lower()):
            with self.subTest(text=other), self.assertRaises(ValueError):
                list(nord.plan(other, tuple(other), 284))
        for wrong in (TEXT[:-1], TEXT + "乙"):
            with self.assertRaises(ValueError):
                list(nord.plan(TEXT, tuple(wrong), 284))

    def test_fixed_plan_does_not_shrink_when_the_available_space_is_wrong(self):
        exact = list(nord.plan(TEXT, tuple(TEXT), 282))
        self.assertEqual(exact, list(nord.plan(TEXT, tuple(TEXT), 284)))
        for space in (272, 281, 282.0, None):
            with self.assertRaises(ValueError):
                list(nord.plan(TEXT, tuple(TEXT), space))

    def test_glyph_order_sizes_and_positive_advances(self):
        run = tuple(range(len(TEXT)))
        specs = list(nord.plan(TEXT, run, 284))
        self.assertEqual(tuple(glyph for glyph, *_ in specs), run)
        # Unmodified 1.001 advances. The two 1 glyphs have different tracking.
        source = dict(zip("Destroy 1", (790, 573, 497, 386, 497, 621, 582, 251, 584), strict=True))
        advances = []
        for ch, (_, x, y, tracking) in zip(TEXT, specs, strict=True):
            expected = (52, 74) if ch in "Destroy " else (56, 74) if ch in "1“”" else (61, 82)
            self.assertEqual((x, y), expected)
            advances.append((source.get(ch, 1000) * x + 50) // 100 - tracking)
        self.assertGreater(min(advances), 0)
        self.assertEqual(sum(advances), 12792)


class Masks:
    """Small stand-in for SDL_ttf's one opaque strikethrough scanline."""
    def __init__(self, fault=None):
        self.fault = fault

    def bitmap(self, style, px, text, strike=False):
        assert text == TEXT
        index = (15, 22, 30).index(px)
        width = ((185, 271, 369) if style == "old_score" else (191, 282, 383))[index]
        fault = self.fault if style == "score" and px == 22 else None
        if fault == "width":
            width += 1
        mask = [bytes(width), b"\x80"*width, b"\x80"*width, b"\x80"*width, bytes(width)]
        if fault == "ink":
            mask[0] = b"\x01"*width
        if strike:
            mask[1 if fault == "shift" else 2] = b"\xff"*width
            if fault == "broken":
                mask[2] = mask[2][:-1] + b"\x00"
        return mask


class VerificationTests(unittest.TestCase):
    def test_exact_title_width_top_bottom_and_strike(self):
        report = nord.verify(Masks())
        self.assertEqual(set(report), {"100", "150", "200"})
        self.assertEqual(report["150"]["a4_width_px"], 282)
        for fault in ("width", "ink", "shift", "broken"):
            with self.subTest(fault=fault), self.assertRaises(ValueError):
                nord.verify(Masks(fault))
