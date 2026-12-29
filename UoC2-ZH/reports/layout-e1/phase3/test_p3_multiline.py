"""Verify the native stock multiline comparison, with no window or video process."""

import unittest
from collections import Counter
from types import SimpleNamespace

from p3_multiline import collect
from p3_multi_bullets import _series
from p3_multi_native import Native
from p3_shared import GAME, open_env


@unittest.skipUnless((GAME / "bin/win64/SDL2_ttf.dll").is_file(), "Requires stock Build 25892462")
class MultilineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open_env() as env:
            cls.rows, cls.stats = collect(env)

    def search(self, key, control=None, scale=150):
        return [r for r in self.rows if key in r.get("keys", [r["key"]]) and r["scale"] == scale
                and (control is None or r["control"] == control)]

    def test_true_range_arguments_across_three_scales(self):
        for scale, width in ((100, 170), (150, 255), (200, 340)):
            samples = self.search("id_range_trucks", "tooltip_enroute_hq#text_range", scale)
            self.assertEqual(len(samples), 5)
            kasserine, = [r for r in samples if r["args"] == [10, 2]]
            text = kasserine["metrics"]
            self.assertEqual(kasserine["case_id"], 181)
            self.assertEqual(kasserine["path"], "id_range_trucks")
            self.assertEqual(text["base"]["lines"][-1], "）")
            self.assertTrue(text["base"]["tail"])
            self.assertEqual((text["base"]["limit"], text["base"]["line_limit"], text["base"]["clipped"]),
                             (width, None, False))
            self.assertEqual(len(text["en"]["lines"]), 1)
            self.assertGreaterEqual(len(text["official"]["lines"]), 2)
            self.assertFalse(text["official"]["tail"])

    def test_source_newlines_and_english_overlay(self):
        dispatch, = self.search("id_dispatch_s_wintergewitter_small_c_stalingrad_p_base", "briefing#dispatch")
        prof = dispatch["metrics"]
        self.assertIn("\n", prof["base"]["text"])
        self.assertEqual((prof["en"]["limit"], prof["base"]["limit"]), (666, 666))
        self.assertEqual(len(prof["en"]["lines"]), 8)
        self.assertIn("斯大林格", prof["base"]["lines"][3])
        situation = self.search("id_situation_s_wintergewitter_small_c_stalingrad_p_base")
        self.assertEqual({r["control"]: r["metrics"]["en"]["limit"] for r in situation},
                         {"briefing#situation": 666, "campaign_sidebar_game#situation": 414,
                          "main_dialog_new_game#situation": 414})
        tutorial, = self.search("id_t_tutorial_6_turn_1_main_1_1", "tutorial_scripted#main_text")
        english, chinese = (tutorial["metrics"][name] for name in ("en", "base"))
        self.assertFalse(any(path.endswith("_chi.css") for path in english["css_files"]))
        self.assertTrue(any(path.endswith("tutorial_scripted_chi.css") for path in chinese["css_files"]))
        self.assertTrue(english["font_file"].endswith("LiberationSerif-Regular.ttf"))
        self.assertTrue(chinese["font_file"].endswith("NotoSerifCJKsc-Regular.otf"))
        self.assertEqual((english["line_limit"], chinese["line_limit"]), (None, None))

    def test_theater_presentation_is_the_combined_text(self):
        cases = self.search("idp_super_tooltip_theater_uses_total", "tooltip_theater#details_2_text")
        example = next(r for r in cases if r["args"] == [2, 2])
        self.assertIn("idp_super_tooltip_theater_uses_turn", example["keys"])
        self.assertNotIn("case_id", example)
        profiles = example["metrics"]
        self.assertIn("本关还可使用", profiles["base"]["text"])
        self.assertIn("uses left in scenario", profiles["en"]["text"])
        self.assertEqual((profiles["base"]["limit"], len(profiles["base"]["lines"])), (300, 2))
        self.assertFalse(any(r.get("case_id") for r in cases))

    def test_dynamic_bullets_use_the_real_slots_and_consecutive_rows(self):
        rows = [r for r in self.rows if r["control"].endswith("#bullet")]
        self.assertEqual(len(rows), 747)
        self.assertEqual(Counter(r["control"] for r in rows if r["scale"] == 150), {
            "tooltip_legend#bullet": 147, "tooltip_hq_action#bullet": 42,
            "tooltip_hq_menu_spec#bullet": 34, "tooltip_theater#bullet": 18, "tooltip_sheet#bullet": 8,
        })
        legend_slots = set()
        for row in rows:
            expected = (290 if row["control"] == "tooltip_legend#bullet" else 200) * row["scale"] // 100
            self.assertEqual(set(row["metrics"]), {"en", "official", "base", "enhanced"})
            self.assertEqual(row["evidence"], "replay")
            for metric in row["metrics"].values():
                self.assertEqual((metric["limit"], metric["line_limit"]), (expected, None))
                self.assertFalse(metric["tail"] or metric["clipped"] or metric["advance_overrun"])
            if row["control"] == "tooltip_legend#bullet":
                slot = row["key"].split("_bullet_")[1].split("_")[0]
                self.assertIn(f"#bullet_{slot}_div > multiline.bullet", row["source"])
                legend_slots.add(slot)
            if row["control"] == "tooltip_theater#bullet":
                english = row["metrics"]["en"]
                self.assertTrue(any(p.endswith("/tooltip_hq_action.css") for p in english["css_files"]))
                self.assertTrue(english["font_file"].endswith("LiberationSerif-Regular.ttf"))
        self.assertEqual(legend_slots, {"1", "2", "3"})
        self.assertEqual(self.stats["bullet_replay"]["instances"], 51)

        words = {"prefix_bullet_2_1": "一", "prefix_bullet_2_3": "三"}
        env = SimpleNamespace(tr=lambda key, _: words.get(key))
        self.assertEqual(list(_series(env, "base", "prefix", "bullet_2_div")), [("prefix_bullet_2_1", "一")])

    def test_reminder_contains_the_complete_localized_notice(self):
        rows = [r for r in self.rows if r["control"] == "reminder#item_notification"]
        self.assertEqual(len(rows), 15)
        self.assertFalse(any(row["key"].startswith("id_hq_name_brief_") for row in rows))
        for row in rows:
            self.assertIn("#content > div.reminder_superdiv > multiline", row["source"])
            self.assertEqual({(m["limit"], m["line_limit"]) for m in row["metrics"].values()},
                             {(444 * row["scale"] // 100, None)})
            self.assertEqual(set(row["metrics"]), {"en", "official", "base", "enhanced"})
        example, = self.search("id_hq_engineering_level_3_notification", "reminder#item_notification")
        self.assertEqual((example["case_id"], example["evidence"]), (142, "model"))
        self.assertIn("West Front, Bryansk Front", example["metrics"]["en"]["text"])
        self.assertIn("西方面军, 布良斯克方面军", example["metrics"]["official"]["text"])
        self.assertIn("西方方面军, 布良斯克方面军", example["metrics"]["base"]["text"])
        self.assertEqual([len(example["metrics"][p]["lines"]) for p in ("en", "official", "base", "enhanced")],
                         [4, 3, 3, 3])

    def test_adjustments_require_a_complete_list(self):
        for control in ("briefing#kia","briefing#adjustment"):
            one,two = self.search("id_stavka",control)
            self.assertEqual((one["evidence"],two["evidence"]),("model","model"))
            self.assertEqual(len(two["member_keys"]),2)
            for p in ("en","official","base","enhanced"):
                self.assertTrue(two["metrics"][p]["text"].startswith(one["metrics"][p]["text"][:-1]+", "))
                self.assertEqual(two["metrics"][p]["limit"],666)
            self.assertTrue(two["metrics"]["base"]["text"].endswith("近卫第14步兵军, 第14步兵军."))

    def test_only_an_explicit_cap_cuts_lines(self):
        example, = self.search("id_dispatch_s_road_to_stalingrad_c_stalingrad_p_base", "briefing#dispatch")
        metric = example["metrics"]["base"]
        self.assertGreater(max(metric["raw_widths"]), metric["limit"])
        self.assertLessEqual(metric["used"], metric["limit"])
        self.assertTrue(metric["trailing_space_overrun"])
        self.assertFalse(metric["clipped"])
        with open_env() as env:
            native = Native(env)
            args = (env.tr("id_range_trucks", "base", 10, 2), "assets/fonts/NotoSerifCJKsc-Regular.otf",
                    21, (0, 0, 0, 0), 255, 255)
            natural = native.calculate(*args, None, None, None)
            fixed = native.calculate(*args, 1, None, None)
            self.assertEqual((natural["line_limit"], fixed["line_limit"]), (None, 1))
            self.assertFalse(natural["clipped"])
            self.assertTrue(fixed["clip_fixed_lines"])
            self.assertFalse(fixed["tail"])


if __name__ == "__main__":
    unittest.main()
