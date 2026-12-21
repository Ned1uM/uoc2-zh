"""Offline checks for the D1 title draw, independent of the game and fonts."""
import json
from pathlib import Path
import unittest

import d1_paint as paint


class PaintTests(unittest.TestCase):
    def test_bgra_rows_include_translucent_shadow_and_ignore_padding(self):
        pixels = b"\0" * 4 + bytes([0, 0, 0, 1]) + b"\xff" * 4
        pixels += bytes([30, 60, 90, 255]) + b"\0" * 4 + b"\xff" * 4
        ink = paint.ink_metrics(pixels, 2, 2, 12, (-1, 8))
        self.assertEqual(ink["bounds"], [-1, 8, 1, 10])
        self.assertEqual(ink["pixels"], 2)
        self.assertEqual(ink["alpha"], 256)
        tight = paint.ink_metrics(pixels[:8] + pixels[12:20], 2, 2, 8, (0, 0))
        self.assertEqual(ink["sha256"], tight["sha256"])

    def test_empty_surface_and_invalid_stride_rejected(self):
        for w, h, pitch in [(1, 1, 4), (2, 1, 4), (1, 3, 4)]:
            with self.assertRaises(RuntimeError):
                paint.ink_metrics(bytes(4), w, h, pitch, (0, 0))

    def test_half_open_budget(self):
        self.assertEqual(paint.margins([4, 10, 236, 42], 236, 232, [10, 42]), [0] * 4)
        self.assertEqual(paint.margins([3, 9, 237, 43], 236, 232, [10, 42]), [-1] * 4)
        self.assertEqual(paint.margins([7, 13, 235, 40], 236, 232, [10, 42]), [3, 3, 1, 2])


class ColdPaint(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((Path(__file__).parent / "d1-paint.json").read_text("utf8"))

    def test_roundtrip_and_controls(self):
        self.assertFalse(self.record["live"])
        for px, state in self.record["sizes"].items():
            self.assertEqual(state["baseline_sha256"], state["restored_sha256"])
            self.assertEqual(len(state["controls"]), 5)
            for case in state["titles"].values():
                self.assertEqual(len(case), 7)
                for result in case.values():
                    self.assertEqual(result["px"], int(px))
                    self.assertFalse(result["missing"])
                    self.assertEqual(result["rect"]["w"], result["raw_size"][0])
                    self.assertGreaterEqual(result["ink"]["pixels"], result["without_shadow"]["pixels"])
                    self.assertEqual(result["ink"]["bounds"][:3], result["without_shadow"]["bounds"][:3])

    def test_no_automatic_compensation_for_missing_character(self):
        for state in self.record["sizes"].values():
            for n, ch in (("10798", "装"), ("10379", "雅")):
                record = state["negative"][n]
                self.assertEqual(record["missing"], ch)
                self.assertTrue(record["same_as_unmapped"])
                self.assertNotEqual(record["ink"]["sha256"], state["titles"]["smiley"][n]["ink"]["sha256"])


if __name__ == "__main__":
    unittest.main()
