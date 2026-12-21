"""Portable assertions for the recorded native Sheet layout matrix."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ROWS = json.loads((HERE / "d1-layout.json").read_text("utf8"))["cases"]


class LayoutArchiveTest(unittest.TestCase):
    def test_has_the_complete_language_scale_and_width_matrix(self):
        keys = [(row["language"], row["extra_width_css_px"], row["requested_scale_percent"],
                 row["native_sheet_scaling_enabled"]) for row in ROWS]
        self.assertEqual(len(keys), 27)
        self.assertEqual(set(keys), {(language, extra, scale, enabled)
                                     for language in ("chi", "eng", "jpn") for extra in (0, 48, 80)
                                     for scale, enabled in ((100, True), (150, True), (150, False))})

    def test_only_chinese_selects_the_language_override(self):
        for row in ROWS:
            language, extra = row["language"], row["extra_width_css_px"]
            factor = row["effective_scale_percent"] / 100
            expected = row["requested_scale_percent"] if row["native_sheet_scaling_enabled"] else 100
            self.assertEqual(row["effective_scale_percent"], expected)
            includes_override = language == "chi" and extra > 0
            files = row["css_files"]
            self.assertEqual(len(files), 2 if includes_override else 1)
            if includes_override:
                self.assertTrue(files[-1].endswith("/sheet_chi.css"))
            self.assertEqual(row["content_rect"]["width"], int((250 + (extra if includes_override else 0)) * factor))
            self.assertEqual(row["title_font_size_px"], int(22 * factor))
            self.assertEqual(row["title_font_family_yaml"], "LiberationSerif")

    def test_native_box_and_title_anchor_are_in_consistent_spaces(self):
        for row in ROWS:
            box = row["content_rect"]
            shadow, border, waist = (row[name] for name in ("shadow", "border", "waist"))
            self.assertEqual(row["window_size"], [box["width"] + 2 * shadow, box["height"] + 2 * shadow])
            self.assertEqual(row["inner_width"], box["width"] - 2 * border)
            local_x, local_y = row["title_anchor_after_shadow"]
            self.assertEqual(local_x, row["inner_width"] - waist)
            self.assertEqual(row["title_anchor_on_surface"], [local_x + shadow, local_y + shadow])


if __name__ == "__main__":
    unittest.main()
