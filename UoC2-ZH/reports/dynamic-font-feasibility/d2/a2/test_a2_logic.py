"""Pure checks for the Alpha 2 layout and reporting logic. No native renderer."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), str(HERE.parent), *sys.path]):
    import a2_type as layout
    from a2_readability import evaluate


SHORT = " （第 7 回合）"
LONG = " （第 14 回合）"


def row(panel, name, suffix="", value="", strike=False):
    return dict(panel=panel, name=name, suffix=suffix, value=value, strike=strike)


class Widths:
    """Only full deadline labels get the simulated new spacing."""
    def __init__(self, title_width):
        self.title_width = title_width

    def width(self, style, px, text, strike=False):
        if text == "地名":
            return self.title_width - (40 if style.startswith("old_") else 0)
        if text in (SHORT, LONG):
            return {SHORT: 65, LONG: 80}[text] + {"turn": 0, "time": 5, "Bold": 40, "Regular": 45}[style]
        return {"": 0, " (50)": 35, "-/50": 42}[text]


class BudgetTests(unittest.TestCase):
    def test_primary_can_recover_exact_source_width(self):
        room = layout.budget("primary", 150) - layout.reserve("primary", 150)
        raster = Widths(room - 65)
        sample = row("primary", "地名", SHORT)
        self.assertLess(layout.gap(raster, sample, 150, "original"), 0)
        for edition in ("a1", "a2"):
            self.assertEqual(layout.gap(raster, sample, 150, edition), layout.reserve("primary", 150))
        self.assertEqual(layout.select(raster, [sample])["primary"], {})

    def test_tightest_deadline_binds_across_states_but_not_fields(self):
        room = layout.budget("primary", 150) - layout.reserve("primary", 150)
        raster = Widths(room - 50)
        rows = [row("primary", "地名", SHORT), row("primary", "地名", LONG),
                row("primary", "地名", strike=True), row("score", "地名", value="-/50")]
        for group in (rows, rows[::-1]):
            targets = layout.select(raster, group)
            self.assertEqual(targets["primary"], {"地名": room - 80})
            self.assertEqual(targets["score"], {})

    def test_score_uses_its_own_deadline_and_keeps_parenthesized_value(self):
        raster = Widths(260)
        before = row("score", "地名", LONG, "-/50")
        at = row("score", "地名", " (50)", "-/50")
        self.assertTrue(layout.a2_suffix.TURN.fullmatch(LONG))
        for value in (at["suffix"], at["value"]):
            self.assertIsNone(layout.a2_suffix.TURN.fullmatch(value))
        area = layout.budget("score", 150)
        self.assertEqual(layout.gap(raster, before, 150, "a2"), area - 260 - 85 - 42)
        for edition in ("original", "a2"):
            self.assertEqual(layout.gap(raster, at, 150, edition), area - 260 - 35 - 42)
        targets = layout.select(raster, [before, at])
        self.assertEqual(targets["score"]["地名"], area - 85 - 42 - layout.reserve("score", 150))


class Masks:
    """An exact width restoration need not restore the ink mask."""
    def stats(self, style, px, text, strike=False):
        if style in ("Bold", "Regular"):
            return 100, 20, b"original"
        if style.startswith("old_"):
            return (74 if text in "甲乙" else 75), 18, b"old"
        return {"甲": (100, 20, b"original"), "乙": (100, 20, b"different"),
                "丙": (74, 17, b"smaller"), "丁": (75, 18, b"old")}[text]


class ReadabilityTests(unittest.TestCase):
    def test_exact_threshold_recovery_and_separate_ink_hash(self):
        rows = [row("primary", name) for name in "甲甲乙丙丁"]
        titles = evaluate(Masks(), rows)["titles"]
        self.assertEqual(titles["width"], dict(wider=2, same=1, narrower=1))
        self.assertEqual(titles["row_width"], dict(wider=3, same=1, narrower=1))
        self.assertEqual(titles["ink_height"], dict(taller=2, same=1, shorter=1))
        self.assertEqual(titles["original_width_restored"], 2)
        self.assertEqual(titles["original_pixels_restored"], 1)
        self.assertEqual((titles["a1"]["below_75"], titles["a2"]["below_75"]), (2, 1))
        self.assertEqual(titles["a2"]["narrowest"]["name"], "丙")

    def test_deduplication_is_local_to_field_and_excludes_strikes(self):
        rows = [row("primary", "甲"), row("primary", "甲", strike=True), row("score", "甲"),
                row("description", "丙"), row("description", "乙", strike=True)]
        result = evaluate(Masks(), rows)
        self.assertEqual(result, evaluate(Masks(), reversed(rows)))
        self.assertEqual(result["titles"]["names"], 2)
        self.assertEqual(result["titles"]["rows"], 2)
        self.assertEqual(result["panels"]["description"]["names"], 1)
        self.assertEqual(result["strike_only"]["names"], 1)


if __name__ == "__main__":
    unittest.main()
