"""Check that the published research evidence describes one offline prototype only."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

import d3_a2 as run
from d3_metrics import GENERAL, LONG, POPOV

HERE = Path(__file__).resolve().parent
SCALES = {"100": 152, "150": 228, "200": 304}


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.detail = json.loads((HERE / "a2.json").read_bytes())
        cls.mount = json.loads((HERE / "regression.json").read_bytes())
        with (HERE / "titles.csv").open(encoding="utf-8-sig", newline="") as table:
            cls.rows = list(csv.DictReader(table))

    def test_immutable_pair_and_bound_output(self):
        d, m = self.detail, self.mount
        self.assertEqual((d["base_version"], d["stable"]), ("v1.5.3", "v1.1.0"))
        self.assertFalse(d["installed"] or d["released"] or d["live_game_tested"] or m["live_game_tested"])
        self.assertEqual(d["reference_scale"], 150)
        self.assertTrue(d["ignore_system_ui_scaling"])
        self.assertEqual(set(d["artifacts_sha256"]), {
            "titles.csv", "comparison.png", "proportions.png", "all-titles.png",
            "hq_sheet_chi.css", "regression.json"})
        for name, wanted in d["artifacts_sha256"].items():
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), wanted)
        self.assertNotRegex(json.dumps([d, m]), r"[A-Za-z]:[/\\]")
        for part in ("mount", "detail"):
            with self.assertRaisesRegex(ValueError, "full replay"):
                run.run(None, None, None, part, True)

    def test_only_overflow_changes_and_no_missing_pixels(self):
        adjusted = {r["名称"] for r in self.rows if r["匹配"] == "整名"}
        self.assertEqual(adjusted, self.detail["designs"].keys())
        self.assertEqual((len(self.rows), len({r["名称"] for r in self.rows}), len(adjusted)), (288, 288, 35))
        self.assertEqual(sum(int(r["出场记录"]) for r in self.rows), 2028)
        self.assertEqual(sum(int(r["出场记录"]) for r in self.rows if r["名称"] in adjusted), 164)
        for s, width in SCALES.items():
            stat = self.detail["raster"]["scales"][s]
            self.assertEqual((stat["normal_equal"], stat["new_clips"], stat["switch_draws"]), (253, 0, 140))
            self.assertEqual(stat["padded"], ["爱琴海司令部"])
            for row in self.rows:
                a, b = (int(row[s+"%"+key]) for key in ("原宽", "现宽"))
                self.assertLessEqual(b, width)
                self.assertEqual(width-b, int(row[s+"%余宽"]))
                self.assertEqual(a > width, row["名称"] in adjusted)
                self.assertEqual(a > width, row[s+"%原字模SHA256"] != row[s+"%现字模SHA256"])
                if a <= width:
                    self.assertEqual(a, b)
        for name, old, new in ((LONG, (203, 16), (226, 22)), (POPOV, (217, 20), (225, 26))):
            for key, pair in (("alpha1", old), ("alpha2", new)):
                item = self.detail["trials"][key][name]
                self.assertEqual((item["width"], item["ink_height"]), pair)

    def test_pointer_shadow_and_legacy_defects(self):
        report = self.detail["geometry"]
        self.assertEqual((report["generals"], report["unique_pairs"], report["empty_deployments"]), (270, 487, 139))
        self.assertEqual(report["selected_margin"], 0)
        for entry in report["scales"].values():
            cp = entry["cp"]
            self.assertEqual((cp["display_pairs"], cp["state_triples"], cp["cropped_or_covered"]), (55, 170, 0))
            self.assertEqual(entry["title_clipped_or_covered"], 0)
            self.assertEqual(entry["unchanged_spacing"]["horizontal_cut"], [GENERAL])
            self.assertEqual(entry["margin_minus_3_trial"]["covered_names"], 0)
        row = report["scales"]["150"]
        unchanged = row["unchanged_spacing"]
        self.assertEqual(unchanged["examples"][GENERAL]["clipped_width"], 10)
        self.assertEqual(unchanged["examples"]["波波夫"]["covered_128"], 24)
        self.assertEqual(unchanged["pointer"]["title_to_general"], 0)
        self.assertEqual(row["margin_minus_3_trial"]["pointer"]["title_to_general"], 228)

    def test_bonus_replay_and_rollback(self):
        d, m = self.detail, self.mount
        bonus = d["raster"]["bonus"]
        self.assertEqual((bonus["names"], bonus["name_states"], bonus["extra_padded"]), (855, 5130, 48))
        self.assertEqual(bonus["same_target_names"], [])
        for entry in bonus["replay"].values():
            self.assertTrue(entry["identical"])
            self.assertEqual((entry["name_states"], entry["extra_padded"]), (1710, 16))
        states = m["states"]
        self.assertEqual(len(states), 6)
        for before, after in (("base", "base_restored"), ("d1_d2", "d1_d2_restored"),
                              ("d1_d2_d3", "d1_d2_d3_remounted")):
            self.assertEqual(states[before], states[after])
        self.assertNotEqual(d["font"]["source_sha256"], d["font"]["derived_sha256"])
        self.assertEqual(states["d1_d2_d3"]["shared_font_sha256"], d["font"]["derived_sha256"])
        self.assertEqual(states["d1_d2_restored"]["shared_font_sha256"], d["font"]["source_sha256"])
        self.assertIsNone(states["d1_d2_restored"]["hq_sheet_chi_sha256"])
        self.assertIsNone(states["base_restored"]["shared_font_sha256"])
        mounted = m["replays"]["d1_d2_d3"]
        self.assertEqual(mounted, m["replays"]["d1_d2_restored"])
        self.assertEqual(mounted["scales"].keys(), SCALES.keys())
        for scale in mounted["scales"].values():
            self.assertEqual((scale["titles"], scale["pairs"]), (5412, 10631))
            self.assertEqual((scale["objective_headers"], scale["score_headers"]), (269, 269))
            self.assertEqual((scale["objective_click_rectangles"], scale["legend_highlights"]), (240, 292))

    def test_separate_paths_and_archive_estimate(self):
        views = self.detail["other_views"]
        self.assertFalse(views["screen_and_mouse_verified"])
        self.assertEqual(views["original"]["selector"]["samples_150"]["NW"]["width"], 80)
        self.assertEqual(views["original"]["enroute"]["missing_full"], 20)
        for short, long in views["tooltip_wrap"]["scales"].values():
            self.assertEqual(short["lines"], [short["text"]])
            self.assertEqual(long["lines"][-1], "）")
        b = self.detail["sizes"]
        self.assertFalse(b["archive_created"])
        self.assertEqual(b["projected_zip_delta"], b["derived_deflate9"] - b["source_deflate9"]
                         + b["css_deflate9"] + b["css_headers"])
        self.assertEqual(b["projected_zip"], b["stable_zip"] + b["projected_zip_delta"])
