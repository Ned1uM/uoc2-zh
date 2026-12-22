"""Regression checks for the old title mix and the 27 unaffiliated Latin outputs."""
import json
import unittest

import d1_replay as replay


class ReplayTests(unittest.TestCase):
    def test_distinct_fallback_groups(self):
        words, translated = replay.fallback_words()
        self.assertEqual(len(translated), 21)
        self.assertEqual(len(words), 27)
        self.assertEqual(words["unit_468"], "literal")
        self.assertEqual(sum(v == "literal" for v in words.values()), 22)
        self.assertEqual(sum(t.startswith("ERR: ") for t in words), 5)
        self.assertFalse(set(words).intersection(translated))

    def test_replay_receipts(self):
        record = json.loads((replay.HERE / "d1-replay.json").read_bytes())
        expected, _, failed = replay.baseline()
        for name, digest in record["inputs"].items():
            self.assertEqual(replay.sha((replay.HERE / name).read_bytes()), digest)
        self.assertEqual(expected["mixed_raster_sha256"], record["raster_sha256"])
        self.assertEqual(set(record["new_failures"]), {"11640", "15343"})
        self.assertFalse(record["recovered"])
        self.assertEqual(set(map(int, record["original"])), failed | {11640, 15343})
        self.assertEqual(record["original"].keys(), record["extended"].keys())
        self.assertEqual(record["width_changed"], 0)
        self.assertEqual(record["raster_changed"], 1518)
        self.assertEqual(record["added"], ":efgnrst")
        words = record["fallback"]
        self.assertEqual({t: r["group"] for t, r in words.items()}, replay.fallback_words()[0])
        for entry in words.values():
            self.assertEqual(len(entry["pixels"]), 2)
            self.assertEqual(len(entry["left"]), 2)
            self.assertTrue(all(v < 0 for v in entry["left"]) if entry["group"] == "diagnostic"
                            else all(v > 0 for v in entry["left"]))
        self.assertEqual(words["unit_468"]["widths"], [74, 110])
        self.assertFalse(record["live"])
        self.assertTrue(record["control_restored"])

    def test_frozen_selection(self):
        reference, selected, failures = replay.baseline()
        self.assertEqual(reference["titles"], 5392)
        self.assertEqual(len(selected), 1563)
        self.assertEqual(len(failures), 126)
        self.assertEqual(len(failures - set(selected)), 24)
        self.assertNotIn("control", selected.values())
        self.assertNotIn("extra16", selected.values())
        self.assertEqual(selected[10375], "extra18")
        self.assertEqual(selected[13257], "extra18tight")


if __name__ == "__main__":
    unittest.main()
