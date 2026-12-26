"""Stock examples and phase boundaries for the D3 detail corpus."""
import unittest

from d3_roster import DEFAULT_ARCHIVE, DEFAULT_GAME, _initial_cp, collect


class RosterTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.summary = collect(DEFAULT_GAME, DEFAULT_ARCHIVE)

    def test_popov_detail_uses_short_name_and_shows_three_points(self):
        row = next(r for r in self.rows if r["scenario"] == "leningrad_novgorod" and r["hq_id"] == 27)
        self.assertEqual(row["name"], "波罗的海沿岸第2方面军")
        self.assertEqual(row["name_key"], "id_hq_name_brief_2nd_Baltic")
        self.assertEqual((row["brief"], row["full"], row["general"], row["cp"], row["max_cp"]),
                         (row["name"], "", "波波夫", 3, 3))
        self.assertEqual(row["cp_total_text"], "/3")
        self.assertIn("id_hq_name_brief_2_dot__Baltic_Front", row["same_name_keys"])

    def test_full_key_wins_even_when_both_translate_identically(self):
        row = next(r for r in self.rows if r["scenario"] == "wacht_im_nordrhein" and not r["variant"]
                   and r["brief_key"] == "id_hq_name_brief_AOK_7")
        self.assertEqual(row["brief"], row["full"])
        self.assertEqual(row["name_key"], "id_hq_name_full_7_dot__Armee")

    def test_variant_preserves_the_source_of_an_inherited_hq(self):
        row = next(r for r in self.rows if r["scenario"] == "wacht_im_nordrhein" and r["variant"] == "rheine"
                   and r["hq_id"] == 20)
        self.assertTrue(row["source"].endswith("/wacht_im_nordrhein/hqs.yml#20"))
        self.assertTrue(row["inherited"])

    def test_catalogue_does_not_claim_deployment_points(self):
        catalogue = [r for r in self.rows if r["kind"] == "catalogue"]
        self.assertEqual(len(catalogue), 665)
        self.assertTrue(all(r["cp"] is None and r["max_cp"] is None and not r["general"] for r in catalogue))

    def test_inventory_covers_all_stock_scenario_and_variant_sources(self):
        self.assertEqual(self.summary["inventory"]["hq_tables"], 358)
        self.assertEqual(self.summary["inventory"]["scenarios"], 303)
        self.assertEqual(self.summary["inventory"]["variants"], 108)
        self.assertEqual(self.summary["inventory"]["source_hq_records"], 2133)
        self.assertEqual(len({r["source"] for r in self.rows}), 2133)
        self.assertGreater(self.summary["inventory"]["effective_variant_rows"], 38)

    def test_unused_catalogue_diagnostics_do_not_hide_missing_deployment(self):
        self.assertEqual(self.summary["missing"]["localized_names"],
                         ["id_hq_name_brief_Evil_HQ", "id_hq_name_brief_HQ", "id_hq_name_full_7_dot__Armeekorps"])
        self.assertEqual(self.summary["missing"]["deployed_localized_names"], [])
        self.assertEqual(len(self.summary["scenario_brief_disagreements"]), 3)

    def test_only_the_initial_cp_uses_the_static_supply_sample(self):
        template = {"max_cp": 7}
        self.assertEqual(_initial_cp(dict(supply=2), template), (5, 5, 7, "template"))
        self.assertEqual(_initial_cp(dict(supply=0, max_cp=8), template), (0, 0, 8, "scenario"))
        self.assertEqual(_initial_cp(dict(supply=3, max_cp=8, cp=2), template), (2, 8, 8, "scenario"))


if __name__ == "__main__":
    unittest.main()
