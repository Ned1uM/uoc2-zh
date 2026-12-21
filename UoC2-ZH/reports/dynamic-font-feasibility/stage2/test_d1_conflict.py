"""Portable consistency checks for the recorded native Windows conflict matrix."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
ARCHIVE = json.loads((HERE / "d1-conflict.json").read_text("utf8"))


class ConflictEvidenceTest(unittest.TestCase):
    def test_missing_asset_is_masked_only_by_previous_handle(self):
        data = ARCHIVE["n1_missing_file"]
        self.assertEqual(data["after_lookup"]["filename"], data["before"]["selected"]["filename"])
        self.assertIsNone(data["after_lookup"]["path"])
        self.assertIsNone(data["after_lookup"]["sha256"])
        self.assertIn("/missing/", data["missing_unit_sources"][-1])
        self.assertTrue(data["old_handle_still_used"])
        self.assertEqual(data["old_handle_after_missing"], data["before"]["opened"])
        self.assertEqual(data["old_handle_open_fingerprint"], data["before"]["opened"]["sha256"])
        self.assertIn("NoneType", data["fresh_error"])
        self.assertEqual(data["preflight_reject"], ["missing_resolved_path"])
        self.assertEqual(data["removed_package_new_instance"], ARCHIVE["clean"])

    def test_same_filename_keeps_yaml_and_changes_opened_fingerprint(self):
        target, rival = ARCHIVE["n2_same_relative_path"]
        self.assertEqual(target["source_roots_high_to_low"], list(reversed(rival["source_roots_high_to_low"])))
        for field in ("family", "unit_sources_merge_order"):
            self.assertEqual(target[field], rival[field])
        self.assertEqual(target["selected"]["filename"], rival["selected"]["filename"])
        self.assertNotEqual(target["opened"]["sha256"], rival["opened"]["sha256"])
        self.assertNotEqual(target["opened"]["width"], rival["opened"]["width"])
        self.assertEqual(target["preflight_reject"], [])
        self.assertEqual(rival["preflight_reject"], ["unexpected_path", "unexpected_sha256"])

    def test_two_yaml_conflicts_have_distinct_merge_shapes(self):
        cases = ARCHIVE["n3_configuration_priority"]
        target, rival = cases["two_patches"]
        self.assertEqual(target["unit_sources_merge_order"][0], rival["unit_sources_merge_order"][0])
        self.assertEqual(target["unit_sources_merge_order"][1:], list(reversed(rival["unit_sources_merge_order"][1:])))
        self.assertNotEqual(target["family"], rival["family"])
        high_target, high_full = cases["full_yaml"]
        self.assertEqual(high_target["unit_sources_merge_order"][:-1], high_full["unit_sources_merge_order"])
        self.assertTrue(high_full["unit_sources_merge_order"][0].endswith("/unit.yml"))
        self.assertEqual(high_full["opened"], ARCHIVE["clean"]["opened"])
        self.assertEqual(cases["all_removed"], ARCHIVE["clean"])

    def test_companion_only_changes_its_own_colours(self):
        matrix = ARCHIVE["t08_companion_controls"]
        self.assertEqual(set(matrix), {"chi", "eng", "jpn", "kor", "rus", "ger"})
        for lang, row in matrix.items():
            with self.subTest(lang=lang):
                self.assertEqual(row["styles_checked"], 31)
                self.assertEqual(row["enhancement_visible"], lang == "chi")
                self.assertEqual(row["changed_fonts_vs_companion"], ["unit.unit_font"] if lang == "chi" else [])
                base, companion, enhanced = (row[key] for key in ("baseline", "companion_only", "gated"))
                self.assertEqual(base["controls_sha256"], companion["controls_sha256"])
                self.assertEqual(companion["controls_sha256"], enhanced["controls_sha256"])
                for field in ("unit_type_color", "objective_subtitle_color"):
                    self.assertNotEqual(base[field], companion[field])
                    self.assertEqual(companion[field], enhanced[field])
                self.assertEqual(companion["opened"], row["enhancement_removed"])
                self.assertEqual(base["opened"], row["both_removed"])
                self.assertEqual(companion["opened"] == enhanced["opened"], lang != "chi")


if __name__ == "__main__":
    unittest.main()
