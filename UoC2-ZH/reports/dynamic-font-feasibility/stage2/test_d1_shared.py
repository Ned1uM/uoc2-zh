"""Portable consistency checks for recorded Shared Sheet geometry."""
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / "d1-shared.json").read_text("utf8"))


class SharedArchiveTest(unittest.TestCase):
    def test_layout_origin_and_matrix(self):
        self.assertEqual(DATA["layout_sha256"], hashlib.sha256((HERE / "d1-layout.json").read_bytes()).hexdigest())
        self.assertEqual(len(DATA["cases"]), 6)
        self.assertEqual({(row["scale_percent"], row["extra_css_width"]) for row in DATA["cases"]},
                         {(scale, extra) for scale in (100, 150) for extra in (0, 48, 80)})

    def test_combat_fixed_badge_moves_across_variable_side_divider(self):
        for row in DATA["cases"]:
            combat = row["combat"]
            split_x = row["content_origin"] + row["inner_width"] // 2
            self.assertEqual(combat["defence_loss_hit"][0], split_x)
            self.assertEqual(combat["attack_loss_hit"][0] + combat["attack_loss_hit"][2], split_x)
            self.assertEqual(combat["suppression_center_in_attack_hit"], row["extra_css_width"] == 80)
        for scale in (100, 150):
            by_extra = {row["extra_css_width"]: row["combat"] for row in DATA["cases"] if row["scale_percent"] == scale}
            overlap = {extra: case["opaque_number_overlap"]["2:2 + 3"]["shared_ink_pixels_alpha_ge_128"]
                       for extra, case in by_extra.items()}
            self.assertEqual(overlap[0], 0)
            self.assertGreater(overlap[48], 0)
            self.assertGreater(overlap[80], 0)
            self.assertEqual(by_extra[0]["suppressed_anchor"], by_extra[80]["suppressed_anchor"])

    def test_fixed_and_elastic_ui_bounds_are_split(self):
        for scale in (100, 150):
            sizes = {row["extra_css_width"]: row for row in DATA["cases"] if row["scale_percent"] == scale}
            initial = sizes[0]
            for additional, row in sizes.items():
                d = additional * scale // 100
                unit = row["unit"]
                self.assertEqual(unit["title_right"], initial["unit"]["title_right"] + d)
                self.assertEqual(unit["steps_divider_x2"], initial["unit"]["steps_divider_x2"])
                self.assertEqual(unit["steps_row_x2"], initial["unit"]["steps_row_x2"] + d)
                self.assertEqual(unit["first_values_draw_and_hit_rect"], initial["unit"]["first_values_draw_and_hit_rect"])
                self.assertEqual(unit["first_single_specialist_draw_and_hit_rect"], initial["unit"]["first_single_specialist_draw_and_hit_rect"])
                self.assertEqual(row["objective"]["primary_highlight_and_hit_rect"][2], row["inner_width"])
                self.assertEqual(row["score"]["row_right"], initial["score"]["row_right"] + d)
                self.assertEqual(row["legend"]["terrain_half_width"], initial["legend"]["terrain_half_width"] + d // 2)
                bg = row["window_background"]
                self.assertGreaterEqual(bg["metal_source_paint_width"], bg["metal_clip_width"])


if __name__ == "__main__":
    unittest.main()
