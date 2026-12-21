"""Pixel geometry tests, no game data required."""
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import unittest

from d1_clearance import rows, overlap, right_gap, bottom_gap, choose


class Geometry(unittest.TestCase):
    def test_stride_threshold_and_negative_origin(self):
        data = bytes([0, 0, 0, 1, 0, 0, 0, 63, 0, 0, 0, 255] * 2)
        self.assertEqual(rows(data, 2, 2, 12, -2, 3, 1), {3: {-2,-1}, 4: {-2,-1}})
        self.assertEqual(rows(data, 2, 2, 12, -2, 3, 63), {3: {-1}, 4: {-1}})
        self.assertEqual(rows(data, 2, 2, 12, -2, 3, 64), {})
        with self.assertRaises(RuntimeError):
            rows(data, 2, 2, 12, -2, 3, 0)

    def test_overlap_differs_from_separation(self):
        art = {0: {0, 1, 4}, 1: {7}, 3: {1}}
        name = {0: {2, 3}, 1: {7}, 2: {0}}
        self.assertEqual(overlap(art, name), 1)
        self.assertEqual(right_gap(art, name), -3)
        self.assertEqual(right_gap(art, {0: {5}}), 0)
        self.assertEqual(right_gap(art, {0: {7}}), 2)
        self.assertIsNone(right_gap(art, {5: {7}}))
        self.assertEqual(bottom_gap({0: {3}, 4: {4}}, {3: {3}, 5: {4}}), 0)
        self.assertIsNone(bottom_gap({0: {3}}, {0: {4}}))

    def test_choose_both_scales_including_safety_margin(self):
        gaps = {"control": (-10, 3), "narrow": (2, 2), "extra": (2, 3)}
        self.assertEqual(choose(gaps, (2, 3)), "extra")
        self.assertEqual(choose(gaps, (2, 2)), "narrow")
        self.assertIsNone(choose(gaps, (3, 3)))


class RecordedClearance(unittest.TestCase):
    def test_archive(self):
        root = Path(__file__).resolve().parent
        record = json.loads((root / "d1-clearance.json").read_text("utf8"))
        data = root / "d1-clearance.csv"
        self.assertEqual(hashlib.sha256(data.read_bytes()).hexdigest(), record["csv_sha256"])
        layout = root / "d1-layout.json"
        self.assertEqual(hashlib.sha256(layout.read_bytes()).hexdigest(), record["layout_sha256"])
        self.assertFalse(record["live"])
        with data.open(encoding="utf8", newline="") as stream:
            records = list(csv.DictReader(stream))
        rows = {(r["n"], r["family"], r["tier"], int(r["scale"]), int(r["plus"])): r for r in records}
        self.assertEqual(len(rows), 7*11*2*3)
        self.assertEqual(len(rows), len(records))
        for key, entry in rows.items():
            n, family, tier, scale, extra = key
            original = rows[n, family, tier, scale, 0]
            for field in ("right_gap", "strong_gap", "panel_left_margin"):
                self.assertEqual(int(entry[field]), int(original[field]) + extra*scale//100)
            self.assertEqual(entry["subtitle_hits"], original["subtitle_hits"])
            self.assertEqual(entry["rect_width"], entry["drawn_width"])
            self.assertLessEqual(int(entry["strong_hits"]), int(entry["body_hits"]))
            self.assertLessEqual(int(entry["body_hits"]), int(entry["with_shadow_hits"]))
            self.assertEqual(int(entry["subtitle_core_hits"]), 0)
            if int(entry["right_gap"]) >= 0:
                self.assertEqual(int(entry["with_shadow_hits"]), 0)
        for row in record["counts"]:
            for name in ("strong_hits", "body_hits", "with_shadow_hits", "subtitle_hits",
                         "subtitle_body_hits", "subtitle_core_hits", "subtitle_art_hits"):
                matches = {n for (n, family, tier, scale, plus), r in rows.items()
                           if (family, tier, plus) == (row["family"], row["tier"], row["plus"])
                           and int(r[name])}
                self.assertEqual(len(matches), row[name])
        available = Counter((row["family"], row["plus"]) for row in record["choices"] if row["first_buffered"])
        self.assertEqual(available["upright", 0], 1)
        self.assertEqual(available["smiley", 0], 2)
        self.assertEqual(available["smiley", 48], 7)


if __name__ == "__main__":
    unittest.main()
