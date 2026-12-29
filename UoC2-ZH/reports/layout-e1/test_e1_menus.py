"""Check menu bindings from stock resources at the E1 entry point."""
import sys
import unittest

import e1_css
import e1_inputs
import e1_menus


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and e1_inputs.GAME.is_dir(),
                     "Requires the local Build 25892462")
class Menus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        index, _ = e1_inputs.read_trace()
        keys = set(index["keys"])
        if len(keys) != 16796:
            raise AssertionError("Expected top-level v1.5.3 keys")
        controls, _, _ = e1_css.collect(e1_inputs.GAME, keys)
        cls.extra, rows, cls.stats = e1_menus.collect(e1_inputs.GAME, keys, controls)
        cls.used = {(key, widget) for key, widget, _, _ in rows}
        if any(index["keys"][key]["module"] != "menus" for key, _ in cls.used):
            raise AssertionError("An out-of-scope key was included")

    def test_hotkeys_follow_the_16_action_page_boundary(self):
        for name, page in (("supply_view", 1), ("enemy_supply_view", 2), ("ai_hints_view", 3)):
            self.assertIn(("id_hotkey_"+name, f"options_controls{page}#hotkey_action_label"), self.used)
        self.assertNotIn(("id_hotkey_enemy_supply_view", "options_controls1#hotkey_action_label"), self.used)
        self.assertEqual(self.stats["hotkey_keys"], 41)

    def test_dropdown_item_and_selected_label_are_separate(self):
        for key, control in (("id_chi", "options_general#language_menu"),
                             ("id_protanope", "options_general#colorblind_menu"),
                             ("id_fxaa", "options_video#smoothing_menu")):
            self.assertIn((key, control), self.used)
            self.assertIn((key, "options_menu#setting_item"), self.used)

    def test_sections_and_dialogs_target_the_display_slot(self):
        for key, control in (("id_subgroup_continue_autosaves", "main_screen_selector#group_caption"),
                             ("id_credits_russian", "main_screen_selector#contributor_role"),
                             ("id_faction_turn_axis", "hotseat_turn_dialog#turn"),
                             ("id_wrn_aspect_ratio", "warning_dialog#label"),
                             ("id_skipped_scenarios_south", "warning_dialog#label"),
                             ("id_restart_segment", "dialog_confirm#confirmation_text")):
            self.assertIn((key, control), self.used)
        self.assertTrue(all(value["px"] > 0 and value["wrap"] == "single_line" for value in self.extra.values()))


if __name__ == "__main__":
    unittest.main()
