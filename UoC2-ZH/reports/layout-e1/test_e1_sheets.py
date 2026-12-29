"""核对直接绘制控件及有歧义的路径，只读本地资源。"""
import json
import unittest

import e1_inputs as inputs
import e1_sheets
import e1_css


class Sheets(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw, enhanced = inputs.load_packages()
        cls.keys = set(inputs.lines_and_values(raw)[1])
        cls.controls, cls.rows, cls.stats = e1_sheets.collect(inputs.GAME, cls.keys, enhanced)

    def hits(self, key):
        return {row[1] for row in self.rows if row[0] == key and len(row) == 4}

    def test_evidence(self):
        json.dumps([self.controls, self.rows, self.stats], ensure_ascii=False, allow_nan=False)
        self.assertEqual(len(self.rows), len(set(self.rows)))
        for key, cid, source, condition, *level in self.rows:
            self.assertIn(key, self.keys)
            self.assertTrue(source and condition)
            self.assertIn(level, ([], ["candidate"]))
            if cid.startswith(("map:", "sheet:")):
                self.assertIn(cid, self.controls)
        for record in self.controls.values():
            self.assertLessEqual({"family", "weight", "size", "px", "width", "wrap", "source", "note"},
                                 record.keys())

    def test_unit_type_picker(self):
        # 单独回放编辑器使用的 add_menu，其缩放开关与 entity_add_menu 不同。
        game = inputs.GAME
        rt = e1_css._native(game)
        raw = (game/e1_css.YML/"add_menu.yml").read_bytes()
        record = e1_css._record(rt.yaml, rt.yaml.safe_load(raw), rt.yaml.compose(raw))
        e1_css._synthetic(record, "add_menu", "scenario_editor/ctrl.pyc:1004")
        _, styles, _ = e1_css._cascade(rt, record, "add_menu", "", "add_menu", "chi", 150)
        item = styles["add_menu#unit_types_item"]
        self.assertEqual((item["px"], item["scale_applied"], item["weight"]), (15, 100, "normal"))
        self.assertIsNone(item["width"])
        self.assertEqual(len({r[0] for r in self.rows if r[1] == "add_menu#unit_types_item"}), 150)

    def test_roster_and_canvas(self):
        brief = "id_unit_name_brief_FjR__singlequote_Barenthin_singlequote_"
        full = "id_unit_name_full_Fallschirmj_ger_minus_Regiment__singlequote_Barenthin_singlequote_"
        self.assertIn("sheet:unit#unit_font", self.hits(brief))
        self.assertFalse(self.hits(full))
        self.assertIn(full, self.stats["unit"]["full_keys"])
        self.assertEqual(self.stats["unit"]["type_keys"], 150)
        self.assertEqual(self.stats["unit"]["roster_keys"], 6399)
        self.assertIn("sheet:unit#unit_type_font", self.hits("id_aus_inf_41_brief"))
        main = self.controls["sheet:unit#unit_font"]
        hover = self.controls["sheet:enroute_unit#unit_font"]
        self.assertEqual((main["px"], main["anchor"], main["enhanced"]["anchor"]), (33, [355, 42], [355, 24]))
        self.assertEqual((hover["px"], hover["anchor"], hover["enhanced"]["anchor"]), (44, [472, 56], [472, 32]))
        self.assertEqual(hover["outer_window"], [480, 682])
        self.assertEqual(hover["image"], [480, 735])
        self.assertIsNone(main["width"])

    def test_objective_map_and_score(self):
        obj = self.hits("id_objective_name_brief_Krasnogvardeysk")
        self.assertLessEqual({"sheet:objective#objective_font", "sheet:objective#bonus_name_font",
                              "sheet:score#objective_font", "map:city#objective"}, obj)
        self.assertNotIn("map:city#label", obj)
        self.assertIn("map:city#label", self.hits("id_cities_label_Krasnogvardeysk"))
        self.assertNotIn("map:city#label", self.hits("id_cities_label_Aberystwyth"))
        self.assertFalse(self.hits("id_super_tooltip_milestone_moscow_we_bring_you_bread"))
        self.assertEqual(self.stats["objectives"]["english_prefix_rows"], 26)
        for panel, width, enhanced in (("objective", 255, 267), ("score", 337, 349)):
            item = self.controls[f"sheet:{panel}#objective_font"]
            self.assertEqual((item["width"], item["enhanced"]["width"]), (width, enhanced))
            self.assertIsNone(item["available_width"])
            head = self.controls[f"sheet:{panel}#title_font"]
            self.assertEqual((head["px"], head["small_px"], head["threshold"]), (37, 27, 307))
        self.assertIsNone(self.controls["map:city#label"]["px"])

    def test_combat_external_and_internal_strings(self):
        key = "id_combat_sheet_defender_armor_bonus"
        row, = [r for r in self.rows if r[0] == key]
        self.assertEqual(row[1], "sheet:combat#info_font")
        self.assertIn("entr", row[3])
        self.assertIn("fort", row[3])
        self.assertIn("1319", row[2])
        for key in ("entr", "fort"):
            self.assertFalse(any("defender_armor_bonus" in r[3] for r in self.rows
                                 if r[0] == "id_combat_sheet_" + key))
        self.assertFalse(self.hits("id_combat_sheet_regular"))
        self.assertEqual(self.hits("id_combat_sheet_no_attacks_across_impassable"), {"sheet:combat#condition"})
        self.assertNotIn("sheet:combat#condition", self.hits("id_combat_sheet_combat"))


if __name__ == "__main__":
    unittest.main()
