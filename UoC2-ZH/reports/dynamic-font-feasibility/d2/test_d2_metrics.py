"""Offline layout invariants, independent of the game, fonts and SDL."""
import unittest

import d2_metrics as metrics


def row(panel, name, suffix="", value="", **other):
    return dict(panel=panel, name=name, suffix=suffix, value=value, **other)


class SampleRaster:
    """Synthetic one-row masks exercise the real ink and hash checks."""
    stats = metrics.Raster.stats

    def __init__(self, widths):
        self.widths = widths
        self.altered = None

    def width(self, style, px, text, strike=False):
        return self.widths.get((style, text), self.widths.get(text, len(text)))

    def bitmap(self, style, px, text, strike=False):
        shade = 254 if (style, text, strike) == self.altered else 255
        return (bytes([shade]) * self.width(style, px, text, strike),)

    def missing(self, style, px, characters):
        return []


class LayoutTest(unittest.TestCase):
    def test_score_charges_both_side_fields_even_after_substitution(self):
        sample = row("score", "布拉格", " (50)", "-/50")
        raster = SampleRaster({"布拉格": 70, ("score", "布拉格"): 52,
                               ("Regular", " (50)"): 37, ("Regular", "-/50"): 46})
        room = metrics.budget("score", 150) - 37 - 46
        self.assertEqual(metrics.gap(raster, sample, 150, False), room - 70)
        self.assertEqual(metrics.gap(raster, sample, 150, True), room - 52)

    def test_bonus_description_is_not_inline_and_keeps_its_own_strike(self):
        sample = row("bonus", "守城", description="最迟第7回合占领并守住",
                     strike=False, strike_description=True)
        name, desc = metrics.split_descriptions([sample])
        self.assertFalse(name["strike"])
        self.assertTrue(desc["strike"])
        self.assertEqual(desc["panel"], "description")
        raster = SampleRaster({"守城": 40, ("Regular", sample["description"]): 300})
        self.assertEqual(metrics.gap(raster, name, 150, False), metrics.budget("bonus", 150) - 40)
        self.assertEqual(metrics.gap(raster, desc, 150, False), metrics.budget("description", 150) - 300)
        with self.assertRaises(ValueError):
            metrics.side_text(raster, dict(desc, value="-/20"), 150)

    def test_tightest_deadline_wins_only_in_its_panel_in_any_order(self):
        room = metrics.budget("primary", 150) - metrics.reserve("primary", 150)
        raster = SampleRaster({"长名称": room + 1, "临界": room - 40,
                               ("Bold", " （第 9 回合）"): 40, ("Bold", " （第 10 回合）"): 55})
        rows = [row("primary", "长名称", " （第 9 回合）"),
                row("primary", "长名称", " （第 10 回合）"),
                row("primary", "临界", " （第 9 回合）"), row("score", "长名称")]
        for order in (rows, rows[::-1]):
            result = metrics.targets(raster, order)
            self.assertEqual(result["primary"], {"长名称": room - 55})
            self.assertEqual(result["score"], {})

    def test_no_space_left_is_an_error_not_an_impossible_font_request(self):
        raster = SampleRaster({"-/50": metrics.budget("score", 150)})
        with self.assertRaises(ValueError):
            metrics.targets(raster, [row("score", "塔曼", value="-/50")])

    def test_coverage_detects_equal_size_pixel_changes_and_missed_width(self):
        name = "超长目标"
        rows = [row("primary", name), row("primary", "塔曼", strike=True)]
        width = metrics.budget("primary", 150)
        raster = SampleRaster({name: width, ("primary", name): width // 2})
        selected = metrics.targets(raster, rows)
        metrics.coverage(raster, rows, selected, ["50"])
        for changed in (("primary", "塔曼", True), ("primary", "50", False),
                        ("primary", name + "乙", False), ("primary", " " + name, False),
                        ("score", name, False)):
            with self.subTest(changed=changed):
                raster.altered = changed
                with self.assertRaisesRegex(ValueError, "Non-target pixels changed"):
                    metrics.coverage(raster, rows, selected, ["50", name])
        raster.altered = None
        del raster.widths["primary", name]
        with self.assertRaisesRegex(ValueError, "Width target missed"):
            metrics.coverage(raster, rows, selected, [])


if __name__ == "__main__":
    unittest.main()
