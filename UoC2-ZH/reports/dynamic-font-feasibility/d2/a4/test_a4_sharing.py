"""Portable, equal-width mask counterexamples for the shared header face."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import a4_sharing as sharing


COMMON = "新罗西斯克"
WORDS = {"id_sheet_map_legend": "地图图例", "id_sheet_no_name": "无名称"}
TITLES = [{"name": name} for name in (sharing.TARGET, COMMON, COMMON, "北风行动")]
ROWS = [dict(panel=panel, name=COMMON if panel != "description" else "占领并坚守", strike=strike)
        for panel in sharing.FIELDS for strike in (False, True)]


class Masks:
    def __init__(self):
        self.files = {"header": "score.ttf", "score": "score.ttf"}
        self.changes = {}

    def bitmap(self, style, px, text, strike=False):
        # All accidental changes returned by the tests preserve the advance.
        regular = style in ("old_description", "description", "Regular")
        active = style in ("score", "header") and text == sharing.TARGET
        mask = b"a" if active else b"RR" if regular else b"aa"
        return (self.changes.get((style, px, text, strike), mask),)

    def missing(self, style, px, chars):
        return []


class SharingTests(unittest.TestCase):
    def setUp(self):
        self.raster = Masks()
        digest = sharing._digest({COMMON, "北风行动"})
        guard = patch.object(sharing, "PROTECTED_SHA256", digest)
        guard.start()
        self.addCleanup(guard.stop)

    def verify(self):
        return sharing.verify(self.raster, ROWS, TITLES, WORDS)

    def test_both_header_sizes_and_body_strike_states(self):
        report = self.verify()
        self.assertEqual(report["unique_names"], 3)
        self.assertEqual(report["changed_names"], [sharing.TARGET])
        self.assertEqual(report["body_overlap"]["score"], dict(common_names=1, variants_per_scale=2))
        self.assertEqual(report["body_overlap"]["description"]["common_names"], 0)
        for scale, large, small in (("100", 25, 18), ("150", 37, 27), ("200", 50, 36)):
            headers = report["scales"][scale]["headers"]
            self.assertEqual([headers[k]["px"] for k in ("25", "18")], [large, small])
            self.assertEqual(headers["18"]["protected"], 2)

    def test_reject_equal_width_mask_drift(self):
        for key, error in (
            (("old_score", 27, COMMON, False), "Alpha 3 score"),
            (("old_description", 37, COMMON, False), "Alpha 3 description"),
            (("bonus", 36, sharing.TARGET, False), "Unexpected bonus"),
            (("score", 30, COMMON, True), "Changed homonym"),
            (("old_primary", 16, COMMON, False), "Changed homonym"),
            (("header", 25, COMMON, False), "Header and score differ"),
            (("score", 22, " " + sharing.TARGET, True), "substring"),
        ):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, error):
                self.raster.changes = {key: b"ab"}
                self.verify()

    def test_miss_and_partial_activation_in_both_aliases(self):
        for text in (sharing.TARGET, COMMON, *WORDS.values(), *sharing.NEIGHBORS):
            self.raster.changes = {(style, 18, text, False): b"aa" if text == sharing.TARGET else b"ab"
                                   for style in ("header", "score")}
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "protected|Unexpected header"):
                self.verify()

    def test_wrong_inputs_fail_before_rendering(self):
        with self.assertRaisesRegex(ValueError, "stock header names"):
            sharing.verify(self.raster, ROWS, TITLES[:-1] + [dict(name="南风行动")], WORDS)
        with self.assertRaisesRegex(ValueError, "collides"):
            sharing.verify(self.raster, ROWS + [dict(panel="score", name=sharing.TARGET)], TITLES, WORDS)
        with self.assertRaisesRegex(ValueError, "legend"):
            sharing.verify(self.raster, ROWS, TITLES, {"id_sheet_no_name": "无名称"})
        self.raster.files["header"] = "wrong.ttf"
        with self.assertRaisesRegex(ValueError, "share the mounted"):
            self.verify()


if __name__ == "__main__":
    unittest.main()
