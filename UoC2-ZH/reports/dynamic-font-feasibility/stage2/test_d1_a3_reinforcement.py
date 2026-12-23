"""Portable viewport tests and an opt-in native tooltip geometry check."""

import argparse
import json
import sys
import unittest

import d1_a3_reinforcement as reinforcement
import d1_clearance as gap


class ViewportTest(unittest.TestCase):
    def test_stock_bottom_cut_keeps_source_width(self):
        visible = reinforcement._source_visible_bound((0, 0, 320, 455), (0, 0, 320, 490), (640, 980))
        self.assertEqual(visible, [0, 0, 640, 910])

    def test_fractional_crop_rounds_to_contained_source_pixels(self):
        visible = reinforcement._source_visible_bound((0, 0, 480, 682), (0, 0, 480, 735), (640, 980))
        self.assertEqual(visible, [0, 0, 640, 909])
        visible = reinforcement._source_visible_bound((0, 0, 59, 39), (-1, -2, 60, 42), (80, 56))
        self.assertEqual(visible, [2, 3, 80, 54])

    def test_disjoint_viewport_is_not_a_valid_clip(self):
        with self.assertRaisesRegex(RuntimeError, "do not intersect"):
            reinforcement._source_visible_bound((0, 0, 10, 10), (10, 0, 30, 30), (30, 30))


class NativeTooltipTest(unittest.TestCase):
    enabled = False

    def test_native_menu_scale_renderer_anchors_and_visible_title_strip(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462")
        import d1_paint as paint

        with paint.runtime() as rt:
            data = reinforcement.proof(rt)
            layouts = reinforcement.layouts(rt)
        self.assertEqual(data, json.loads(json.dumps(data)))
        self.assertFalse(data["live_game_tested"])
        self.assertFalse(data["screen_placement_tested"])
        self.assertEqual(set(layouts), {100, 150, 200})
        original = gap.dimensions()
        for scale in (100, 150):
            self.assertEqual(layouts[scale], original[scale, 0])
        for case, menu_scale, window, image, clip_bottom in zip(
            data["cases"], (2, 4/3), ([0, 0, 320, 455], [0, 0, 480, 682]),
            ([0, 0, 320, 490], [0, 0, 480, 735]), (910, 909), strict=True,
        ):
            self.assertAlmostEqual(case["menu"]["tooltip_scale"], menu_scale)
            internal = case["internal"]
            self.assertEqual(internal, layouts[200])
            self.assertEqual(internal["window_size"], [640, 980])
            self.assertEqual((internal["shadow"], internal["border"], internal["waist"]), (70, 2, 24))
            self.assertEqual(internal["title_anchor_after_shadow"], [472, 56])
            self.assertEqual(internal["title_anchor_on_surface"], [542, 126])
            self.assertEqual(internal["title_font_size_px"], 44)
            self.assertEqual(internal["subtitle_anchor_after_shadow"], [472, 96])
            self.assertEqual(internal["subtitle_font_size_px"], 32)
            outer = case["outer"]
            self.assertEqual(outer["window_rect"], window)
            self.assertEqual(outer["image_rect"], image)
            self.assertEqual(outer["image_visible_source_bounds"], [0, 0, 640, clip_bottom])
            self.assertEqual(outer["title_strip_source_bounds"], [72, 72, 568, 210])
            self.assertTrue(outer["viewport_covers_title_strip"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    args, rest = parser.parse_known_args()
    NativeTooltipTest.enabled = args.native
    unittest.main(argv=[sys.argv[0], *rest])
