"""Cross-check both D1-E records without any game installation or font files."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
TIERS = ("control", "narrow", "extra")


def read(name):
    return json.loads((HERE / name).read_text("utf8"))


class RealNames(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = read("d1-real-samples.json")
        cls.ttf = read("d1-real-summary.json")
        cls.otf = read("d1-upright-holdout.json")
        with (HERE / "d1-real-results.csv").open(encoding="utf8", newline="") as f:
            cls.rows = list(csv.DictReader(f))

    def test_manifest(self):
        self.assertEqual(self.ttf["sample_manifest_sha256"],
                         sha256((HERE / "d1-real-samples.json").read_bytes()).hexdigest())
        corpus = self.frozen["corpus"]
        self.assertEqual(self.ttf["corpus_digest"], corpus["input_manifest_digest_sha256"])
        self.assertEqual(corpus["matched_distinct_field_values"] + sum(corpus["excluded_field_values"].values()),
                         corpus["distinct_field_values"])
        self.assertEqual(sum(corpus["length_distribution"].values()), 5392)
        samples = self.frozen["samples"]
        self.assertEqual(len(samples), 73)
        self.assertEqual(len({s["text"] for s in samples}), 73)
        self.assertEqual(Counter(s["category"] for s in samples),
                         {k: b["target"] for k, b in self.frozen["selection"].items()})
        for sample in samples:
            self.assertTrue(sample["definition_source"].endswith("/units.yml"))
            self.assertFalse(set(sample["same_title_ids"]).intersection(self.frozen["previously_used_ids"]))
            self.assertEqual(self.otf["samples"][str(sample["n"])]["text"], sample["text"])
        self.assertEqual(len(self.rows), 146)
        self.assertEqual({(r["n"], r["px"]) for r in self.rows},
                         {(str(s["n"]), size) for s in samples for size in ("22", "33")})

    def test_independent_rasters(self):
        for row in self.rows:
            n, px = row["n"], row["px"]
            ref = self.otf["sizes"][px]["families"]["smiley"][n]
            self.assertEqual(ref["exact_matches"], [row["actual_pixel_tier"]])
            for key in (*TIERS, "contextual"):
                self.assertEqual(ref["width"][key], int(row[key+"_w"]))
            self.assertEqual(ref["context"]["pixels_sha256"], row["context_pixels_sha256"])
            self.assertEqual(row["actual_pixel_tier"], row["expected_length_tier"])
            self.assertFalse(row["noto_missing"] or row["smiley_missing"])

    def test_budget_classification(self):
        for px, limit in (("22", 232), ("33", 349)):
            size = self.otf["sizes"][px]
            for family, rows in size["families"].items():
                self.assertEqual(set(rows), set(self.otf["samples"]))
                for budget in (limit, limit-10):
                    counts = Counter()
                    for r in rows.values():
                        measured = r["context"]["width"]
                        eligible = [r["width"][k] for k in TIERS if r["width"][k] <= budget]
                        if measured <= budget:
                            counts["fits"] += 1
                            counts["overcompressed"] += measured < max(eligible)
                        elif eligible:
                            counts["needed_more_compression"] += 1
                        else:
                            counts["all_tiers_overflow"] += 1
                    self.assertEqual(counts, Counter(size["summary"][family][str(budget)]))
                    self.assertEqual(counts["fits"], {("22", 232): (45, 68), ("22", 222): (38, 65),
                                                      ("33", 349): (45, 68), ("33", 339): (40, 66)}
                                     [px, budget][family == "smiley"])

    def test_seven(self):
        archive = read("d1-upright.json")
        self.assertFalse(archive["live"])
        for px, size in archive["sizes"].items():
            self.assertEqual(size["png_sha256"],
                             sha256((HERE / f"d1-upright-{px}.png").read_bytes()).hexdigest())
            successes = Counter()
            self.assertEqual(len(size["titles"]), 7)
            for case in size["titles"].values():
                rows = case["rasters"]
                self.assertEqual(rows["contextual"], rows[case["tier"]])
                for key in ("contextual", "extra", "smiley_context"):
                    successes[key] += rows[key]["width"] <= size["budget"]
            self.assertEqual(successes, {"contextual": 2, "extra": 6, "smiley_context": 7})


if __name__ == "__main__":
    unittest.main()
