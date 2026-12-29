"""Replay the verified stock-window fixtures without initializing video."""

import json
import re
import unittest

from p2_shared import GAME, open_env
from p2_windows import collect


@unittest.skipUnless((GAME / "bin/win64/SDL2_ttf.dll").is_file(), "Requires stock Build 25892462")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open_env() as env:
            cls.rows, cls.stats = collect(env)
            cls.controls = set(env.controls)
            cls.bindings = {(r["key"], r["control"]) for r in env.bindings if r["confidence"] == "确认"}

    def values(self, control, scale):
        return [r for r in self.rows if (r["control"], r["scale"]) == (control, scale)]

    def test_three_scale_multiline_assignment(self):
        for control, expected in (
            ("briefing#situation", (444, 666, 888)),
            ("campaign_sidebar_game#situation", (276, 414, 552)),
            ("tutorial_scripted#main_text", (230, 345, 460)),
            ("tutorial_scripted#main_text@campaign", (190, 285, 380)),
            ("tooltip_super#super_text", (200, 300, 400)),
        ):
            for scale, width in zip((100, 150, 200), expected, strict=True):
                with self.subTest(control=control, scale=scale):
                    row, = self.values(control, scale)
                    self.assertEqual((row["evidence"], row["width"], row["initial_width"], row["row_width"]),
                                     ("replay", width, width, width))
                    self.assertLessEqual(max(row["line_widths"]), width)
                    self.assertEqual(row["scale_applied"], scale)
        local, = self.values("tutorial_scripted#main_text", 150)
        campaign, = self.values("tutorial_scripted#main_text@campaign", 150)
        self.assertIn("tutorial_scripted_chi.css", local["source"])
        self.assertNotIn("tutorial_scripted_chi.css", campaign["source"])

    def test_range_line_reservation(self):
        for scale, width in ((100, 170), (150, 255), (200, 340)):
            rows = {tuple(r["args"]): r for r in self.values("tooltip_enroute_hq#text_range", scale) if "args" in r}
            self.assertEqual(set(rows), {(5, 1),(5, 2),(8, 1),(10, 2),(11, 3)})
            self.assertEqual(sum(row["occurrences"] for row in rows.values()),72)
            one, two = rows[8, 1], rows[10, 2]
            self.assertIn("fox.usc/scenarios/kasserine/hqs.yml#1", two["source"])
            self.assertEqual(two["run_px"],{100:171,150:256,200:342}[scale])
            self.assertEqual(rows[11, 3]["lines"][-1],"）")
            self.assertEqual((one["width"], two["width"], one["line_limit"], two["line_limit"]), (width, width, 1, 2))
            self.assertEqual(two["lines"][-1], "）")
            self.assertFalse(one["clipped_lines"] or two["clipped_lines"])

    def test_real_image_and_dynamic_menu_columns(self):
        rows = {r["state"]: r for r in self.values("game_enroute_menu#enroute_item", 150)}
        short = rows["部队增援列表／单条短名"]
        mixed = rows["部队增援列表／短名与长名同列"]
        self.assertEqual(short["adjacent_boxes"]["img"][2:], [54, 36])
        self.assertEqual((short["row_width"], short["allocated_width"], short["non_overlap_width"]), (300, 228, 222))
        self.assertGreater(mixed["row_width"], short["row_width"])
        self.assertGreater(mixed["non_overlap_width"], short["non_overlap_width"])
        empty, filled = self.values("hq_menu#force_pool_item", 150)
        self.assertNotIn("shortcut", empty["adjacent_boxes"])
        self.assertEqual(filled["shortcut_sample"], "¢24")
        self.assertEqual(filled["adjacent_boxes"]["shortcut"][2], 60)
        self.assertGreater(filled["row_width"], empty["row_width"])
        for row in self.rows:
            if row["evidence"] == "model":
                self.assertIsNone(row["width"])

    def test_record_contract_and_provenance(self):
        self.assertGreaterEqual(self.stats["controls"], 80)
        self.assertFalse(self.stats["live_game_tested"])
        self.assertTrue(self.stats["png_ihdr_sha256"])
        for row in self.rows:
            self.assertIn(row["control"], self.controls)
            self.assertIn(row["scale"], (100, 150, 200))
            self.assertTrue(row["source"] and row["state"])
            if row.get("key"):
                self.assertIn((row["key"], row["control"]), self.bindings)
            if row["width"] is not None:
                self.assertEqual(type(row["width"]), int)
                self.assertLessEqual(row["width"], row["row_width"])
        document = json.dumps([self.rows, self.stats], ensure_ascii=False)
        self.assertIsNone(re.search(r"[A-Za-z]:[/\\]", document))


if __name__ == "__main__":
    unittest.main()
