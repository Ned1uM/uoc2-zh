"""Regression checks for the stock E1 window and literal bindings."""

import json
import os
from pathlib import Path
import unittest

import e1_css


GAME = Path(os.environ.get("UOC2_GAME", "E:/Steam/steamapps/common/Unity of Command 2"))


@unittest.skipUnless((GAME / e1_css.YML / "briefing.yml").is_file(), "Requires stock Build 25892462")
class StockCSS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls, cls.bindings, cls.stats = e1_css.collect(GAME, {
            "id_scenario_briefing", "id_video_preset_space", "id_ok", "id_orders", "id_edit_pp_turn",
            "id_super_tooltip_card_text_example", "stock_box_not_found",
        })

    def test_native_width_and_font(self):
        for key, width in (("briefing#situation", 666), ("campaign_sidebar_game#situation", 414),
                           ("briefing#dispatch", 666)):
            item = self.controls[key]
            self.assertEqual((item["family"], item["weight"], item["size"], item["px"], item["width"], item["wrap"]),
                             ("LiberationSerif", "normal", 14, 21, width, "native_multiline"))
            self.assertEqual([item["scales"][str(scale)]["px"] for scale in (100, 150, 200)], [14, 21, 28])
            self.assertEqual(item["natural_wrap_width"], width)
            self.assertIsNone(item["available_width"])
        hq = self.controls["hq_sheet#hq_name"]
        self.assertEqual((hq["family"], hq["weight"], hq["px"], hq["wrap"]),
                         ("LiberationSerif", "bold", 30, "single_line"))
        self.assertEqual(hq["px"], self.controls["hq_sheet#hq_name/text"]["px"])
        self.assertIsNone(hq["width"])
        self.assertIsNone(hq["available_width"])
        self.assertFalse(hq["language_override_chi"])

    def test_route_and_chinese_overlay(self):
        opts = self.controls["options_video#preset_menu"]
        self.assertTrue(opts["language_override_chi"])
        self.assertTrue(opts["css_files"][-1].endswith("/options_chi.css"))
        theater = self.controls["tooltip_theater#tooltip_text"]
        self.assertTrue(theater["css_files"][-1].endswith("/tooltip_hq_action.css"))
        self.assertIn("TheaterCtrl._theater_tooltip", theater["css_route_source"])
        local = self.controls["tutorial_scripted#main_text"]
        campaign = self.controls["tutorial_scripted#main_text@campaign"]
        self.assertEqual((local["width"], campaign["width"]), (345, 285))
        self.assertTrue(local["language_override_chi"])
        self.assertFalse(campaign["language_override_chi"])
        self.assertEqual(local["languages_150"]["eng"].get("width", local["width"]), 345)
        content = self.controls["tutorial_scripted#content"]
        self.assertEqual((content["height"], content["languages_150"]["eng"]["height"]), (765, 630))
        self.assertEqual(self.controls["game_enroute_menu#enroute_item"]["px"], 22)
        self.assertIsNone(self.controls["game_enroute_menu#enroute_item"]["width"])

    def test_control_ids_and_bindings(self):
        lookup = {(key, control): source for key, control, source, _ in self.bindings}
        self.assertEqual(lookup["id_scenario_briefing", "briefing#scenario_name_desc"],
                         "_packages/base/config/ui/yml/briefing.yml:19")
        self.assertEqual(lookup["id_video_preset_space", "options_video#@1.0.0.0"],
                         "_packages/base/config/ui/yml/options_video.yml:20")
        self.assertTrue(any(key == "id_ok" for key, _, _, _ in self.bindings))
        self.assertTrue(all(control in self.controls for _, control, _, _ in self.bindings))
        self.assertFalse(any(key == "stock_box_not_found" for key, _, _, _ in self.bindings))
        self.assertFalse(any(control.startswith("tutorial_scripted#") for _, control, _, _ in self.bindings))
        for key in ("campaign_sidebar_game#objective_desc", "campaign_sidebar_game#objective_desc_strategic_objectives_list",
                    "campaign_sidebar_front#objective_desc", "campaign_sidebar_strategic#objective_desc",
                    "campaign_hqs#label_subgroup", "campaign_hqs#hq_button"):
            self.assertIn("lib/uoc2/main_screen/campaign_ctrl.pyc:", self.controls[key]["source"])

    def test_inventory_has_explicit_gaps_and_serializes(self):
        self.assertEqual(self.stats["stock_window_yml"], 115)
        self.assertEqual(self.stats["stock_css"], 93)
        self.assertFalse(self.stats["live_game_tested"])
        self.assertIn("_packages/base/config/ui/yml/card_menu.yml", self.stats["gaps"])
        self.assertIsNone(self.controls["card_menu#content"]["family"])
        self.assertTrue(json.dumps([self.controls, self.bindings, self.stats], ensure_ascii=False))

    def test_reviewed_routes_and_generated_hq_menu_labels(self):
        routes = self.stats["routes"]
        self.assertFalse(any(route["confidence"] == "same_stem_candidate" for route in routes.values()))
        for stem, caller in (("message", "MessageCtrl._drop_message"), ("defeat", "_show_end_game_dialog"),
                             ("transient_message", "TransientCtrl.message"), ("gamebar", "_show_gamebar"),
                             ("tooltip_enroute_hq", "slot_enroute_menu_tooltip")):
            self.assertIn(caller, routes[stem]["source"])
        for token in ("allies", "axis", "brass", "neutral", "soviet"):
            for label, size, px, style in (("titlebar_label_1", 13, 19, "normal"),
                                           ("titlebar_label_2", 13, 19, "italic"),
                                           ("label_subgroup", 12, 18, "normal")):
                key = f"hq_menu_titled_{token}#{label}"
                with self.subTest(key=key):
                    item = self.controls[key]
                    self.assertEqual((item["size"], item["px"], item["font_style"], item["width"]),
                                     (size, px, style, None))
                    self.assertEqual(item["classes"], ["brass"] if token == "brass" else [])
                    self.assertEqual(self.controls[key + "/text"]["font_style"], style)
        self.assertEqual(self.controls["add_menu#unit_types_item"]["px"], 15)


if __name__ == "__main__":
    unittest.main()
