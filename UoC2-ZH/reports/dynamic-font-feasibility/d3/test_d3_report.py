"""Cross-check the measured cases and evidence boundaries of D3 Alpha 1."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

from d3_metrics import GENERAL, POPOV, LONG, rule

HERE = Path(__file__).resolve().parent


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / "d3.json").read_bytes())
        with (HERE / "d3-widths.csv").open(encoding="utf-8-sig", newline="") as file:
            cls.rows = list(csv.DictReader(file))

    def test_nonrelease(self):
        r = self.data
        self.assertFalse(r["live_game_tested"] or r["selective_mounted"] or r["released"])
        self.assertEqual((HERE / "hq_sheet_chi.css").read_bytes(), rule(14))
        self.assertEqual(sha256(rule(14)).hexdigest(), r["css"]["css_sha256"])
        self.assertTrue(r["cold_load"]["d1_d2_unchanged"] and r["cold_load"]["d3_withdrawn"])
        for path, h in r["artifacts_sha256"].items():
            self.assertEqual(sha256((HERE / path).read_bytes()).hexdigest(), h)

    def test_coverage(self):
        titles = [r for r in self.rows if r["控件"] == "司令部"]
        generals = [r for r in self.rows if r["控件"] == "将领"]
        self.assertEqual((len(titles), len(generals)), (288, 270))
        self.assertEqual(sum(int(r["关卡及变体次数"]) for r in titles), 2028)
        self.assertEqual(sum(int(r["关卡及变体次数"]) for r in generals), 2028 - 139)
        self.assertEqual([r["显示名"] for r in generals if int(r["原样150%水平裁去宽"])], [GENERAL])
        self.assertEqual([r["显示名"] for r in titles if int(r["实验150%水平裁去宽"])], [LONG])

    def test_title_cost(self):
        for s, width in (("100", 152), ("150", 228), ("200", 304)):
            item = self.data["scales"][s]
            self.assertEqual(item["width"], width)
            for size, count in ((20, 35), (14, 1), (11, 0)):
                row = item["labels"][str(size)]
                self.assertEqual(row["title"]["horizontal_ink_loss"], count)
                self.assertEqual(row["cp"]["display_pairs"], 55)
                self.assertEqual(row["cp"]["ink_at_edge_or_separator"], {})
        labels = self.data["scales"]["150"]["labels"]
        self.assertEqual(labels["20"]["examples"][POPOV]["lost_width"], 89)
        self.assertEqual(labels["14"]["examples"][LONG]["lost_width"], 57)
        self.assertEqual(labels["14"]["general_examples"][GENERAL]["lost_width"], 10)

    def test_heading_and_general(self):
        self.assertEqual(len(self.data["references"]["id_hq_name_brief_2nd_Baltic"]["appearances"]), 7)
        self.assertFalse(self.data["references"]["id_hq_name_brief_2_dot__Baltic_Front"]["appearances"])
        for step in self.data["spacing"]["scales"].values():
            self.assertGreater(step["adjusted"]["min_divider_gap"], 0)
            self.assertGreater(step["adjusted"]["min_ink_row_gap"], 0)
        self.assertEqual(self.data["spacing"]["scales"]["150"]["shift"], -4)
        self.assertEqual(self.data["css"]["changed_nodes"], ["hq_name", "hq_name/text"])

    def test_separate_windows(self):
        other = self.data["other_views"]
        self.assertEqual(other["selector"]["over_three"], [])
        case = other["enroute"]["initial_examples"]["kasserine"]
        self.assertEqual((case["brief"], case["full"], case["super_brief"]), ("德国非洲军", "非洲军", "DAK"))
        for short, long in self.data["tooltip_wrap"]["scales"].values():
            self.assertEqual(short["lines"], [short["text"]])
            self.assertEqual(long["lines"], [long["text"][:-1], "）"])
        self.assertFalse(self.data["tooltip_wrap"]["whole_window_verified"])

    def test_memory_only_trial(self):
        trial = self.data["carriers"]["replacement_experiment"]
        self.assertEqual(trial["bytes"]["deflate9_delta"], 5041)
        self.assertEqual(set(trial["sizes"]["30"]["titles"]), {POPOV, LONG})
        self.assertEqual(set(trial["bonus_replay"]), {"14", "21", "28"})
        for scale in trial["bonus_replay"].values():
            self.assertEqual(scale["name_states"], 1710)
            self.assertTrue(scale["identical"])
        self.assertEqual(self.data["cold_load"]["candidate_zip_sha256"],
                         self.data["carriers"]["candidate_zip_sha256"])


if __name__ == "__main__":
    unittest.main()
