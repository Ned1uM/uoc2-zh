"""Tests for the D1 Serif sample geometry. No game files required."""
import json
import unittest

from d1_serif_geometry import Geometry


class TestSurface:
    def __init__(self, *alpha_rows):
        self._width = len(alpha_rows[0])
        self._height = len(alpha_rows)
        self._data = bytes(channel for row in alpha_rows for alpha in row for channel in (0, 0, 0, alpha))

    def get_width(self):
        return self._width

    def get_height(self):
        return self._height

    def get_stride(self):
        return 4 * self._width

    def get_data(self):
        return self._data

    def flush(self):
        pass


class SerifGeometry(unittest.TestCase):
    def setUp(self):
        self.geometry = Geometry(
            {100: dict(window_size=(16, 14), shadow=2, border=1, title_anchor_after_shadow=(10, 5))},
            {11865: {"type": "ger_pz_42"}},
            {("ger_pz_42", 100): {1: {3: {0, 1, 2, 3}}, 128: {3: {0, 1, 2}}}},
            {("ger_pz_42", 100): {6: {2, 3}}},
            {100: [{3: {0}}, {7: {0}}, {3: {1}}]},
        )

    def test_overlap_keeps_frame_and_model_separate(self):
        title = (TestSurface((64, 180, 31, 9), (0, 64, 20, 0)), 2, 3)
        body = (TestSurface((180, 31), (64, 0)), 2, 3)
        result = self.geometry.check(11865, 100, title, body)
        self.assertEqual(result["ink_bounds"], [2, 3, 6, 5])
        self.assertEqual([result[f"{side}_margin"] for side in ("left", "right", "top", "bottom")],
                         [1, 5, 2, 4])
        self.assertEqual(result["right_anchor_margin"], 4)
        self.assertEqual(result["subtitle_gap"], 1)
        self.assertEqual(result["marker_gap"], 0)
        self.assertEqual(result["model_gap"], -2)
        self.assertEqual(result["model_intrusion_px"], 2)
        self.assertEqual(result["model_with_shadow_hits"], 2)
        self.assertEqual(result["model_body_hits"], 2)
        self.assertEqual(result["model_strong_hits"], 1)
        self.assertEqual(result["body_pixels"], 3)
        self.assertAlmostEqual(result["model_body_hit_fraction"], 2 / 3)
        self.assertTrue(result["fits_without_model"])
        self.assertEqual(json.loads(json.dumps(result)), result)

    def test_crosses_left_edge_and_hits_an_emblem(self):
        canvas = (TestSurface((255, 255, 255)), 0, 3)
        result = self.geometry.check(11865, 100, canvas, canvas)
        self.assertEqual(result["left_margin"], -1)
        self.assertEqual(result["marker_gap"], -2)
        self.assertEqual(result["marker_hits"], 1)
        self.assertFalse(result["fits_without_model"])

    def test_crosses_title_right_anchor_but_stays_inside_frame(self):
        canvas = (TestSurface((170,)), 10, 2)
        result = self.geometry.check(11865, 100, canvas, canvas)
        self.assertEqual(result["right_margin"], 0)
        self.assertEqual(result["right_anchor_margin"], -1)
        self.assertIsNone(result["model_gap"])
        self.assertIsNone(result["marker_gap"])
        self.assertIsNone(result["subtitle_gap"])
        self.assertFalse(result["fits_without_model"])

    def test_subtitle_collision_fails_inside_frame(self):
        canvas = (TestSurface((255,)), 2, 6)
        result = self.geometry.check(11865, 100, canvas, canvas)
        self.assertEqual(result["subtitle_gap"], -1)
        self.assertEqual(result["subtitle_hits"], 1)
        self.assertFalse(result["fits_without_model"])

    def test_refuses_an_empty_body(self):
        canvas = TestSurface((180,))
        with self.assertRaisesRegex(RuntimeError, "Missing visible"):
            self.geometry.check(11865, 100, (canvas, 2, 3), (TestSurface((0,)), 2, 3))


if __name__ == "__main__":
    unittest.main()
