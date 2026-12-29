"""Validate the static routing against the local game and the formal ZIP."""
from collections import Counter
import json
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "localization-trace"))
import e1_dynamic as sut
import probe
import yaml


class Contracts(unittest.TestCase):
    def test_only_contiguous_bullets_are_reachable(self):
        self.assertEqual(list(sut._numbered({"bullet_1", "bullet_3"}, "bullet_")), ["bullet_1"])

    def test_dynamic_values_and_other_calls_do_not_become_direct_bindings(self):
        def setup(ctrl, app, name):
            ctrl.set_widget_value("menu.title", app.locale.get("id_title", 2))
            ctrl.set_widget_value("menu.heading", "id_heading")
            ctrl.set_widget_value(name, "id_not_known")
            ctrl.set_widget_value("menu.count", app.other.get("id_not_locale"))
        self.assertEqual([(name, key) for name, key, _ in sut._assignments(setup.__code__)],
                         [("menu.title", "id_title"), ("menu.heading", "id_heading")])


ARCHIVE = HERE.parents[1] / "release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and ARCHIVE.is_file() and probe.GAME.is_dir(),
                     "Requires the local game and base package")
class StockRouting(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ZipFile(ARCHIVE) as bundle:
            keys = set(yaml.load(bundle.read(probe.MEMBER), Loader=yaml.CSafeLoader))
        if len(keys) != 16796:
            raise AssertionError("Expected the v1.5.3 top-level dictionary keys")
        controls = {}

        def add(stem, node):
            if isinstance(node, dict):
                if isinstance(node.get("name"), str):
                    controls[stem+"#"+node["name"]] = {}
                for child in node.get("children") or ():
                    add(stem, child)

        for file in sorted((probe.GAME / "_packages/base/config/ui/yml").glob("*.yml")):
            add(file.stem, yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader))
        cls.extra, cls.rows, cls.stats = sut.collect(probe.GAME, keys, controls)
        cls.bound = {(key, physical) for key, physical, *_ in (r for r in cls.rows if len(r) == 4)}

    def test_registered_and_runtime_tooltips_use_display_targets(self):
        for key, control in (
                ("id_super_tooltip_options_general_vsync", "tooltip_super#super_text"),
                ("id_super_tooltip_milestone_moscow_we_bring_you_bread", "tooltip_milestone#super_text"),
                ("id_super_tooltip_sheet_items_shift_naval_guns", "tooltip_sheet#super_text"),
                ("id_ach_VICTORY_IN_THE_WEST_name", "main_screen_selector#achievement_name"),
                ("id_ach_VICTORY_IN_THE_WEST_description", "tooltip_super#super_text"),
                ("id_super_tooltip_difficulty_bullet_hq_range", "tooltip_difficulty#bullet"),
        ):
            with self.subTest(key=key):
                self.assertIn((key, control), self.bound)
        self.assertFalse(any(widget == "options_general#vsync" and key.endswith("_vsync")
                             for key, widget in self.bound if key.startswith("id_super_tooltip_")))

    def test_menus_and_notifications(self):
        for key, control in (("id_save", "game_main_menu#menu_item"),
                             ("id_equipment_armor", "hq_menu#force_pool_item"),
                             ("id_equipment_type_armor", "transient_message#text_content"),
                             ("idp_n_turns_caps", "transient_message#text_content")):
            with self.subTest(key=key):
                self.assertIn((key, control), self.bound)

    def test_candidates_have_a_distinct_status_and_schema_serializes(self):
        counts = Counter(len(row) for row in self.rows)
        self.assertEqual(counts[4], self.stats["confirmed_bindings"])
        self.assertEqual(counts[5], self.stats["candidate_bindings"])
        self.assertGreater(counts[5], 0)
        self.assertTrue(all(row[-1] == "candidate" for row in self.rows if len(row) == 5))
        self.assertEqual(self.extra["tooltip_legend#bullet"]["width"], 435)
        json.dumps((self.extra, self.rows, self.stats), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
