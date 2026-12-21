"""Reconcile the 48 omitted raw values without loading the game."""
from collections import Counter
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class Fallback(unittest.TestCase):
    def test_titles_and_inheritance(self):
        record = json.loads((HERE / "d1-fallback.json").read_text("utf8"))
        manifest = json.loads((HERE / "d1-real-samples.json").read_text("utf8"))
        self.assertFalse(record["live_game"])
        self.assertEqual(len(record["fields"]), sum(manifest["corpus"]["excluded_field_values"].values()))
        self.assertEqual(record["excluded_key_matches_global_eng_chi_or_directory_locale"], 0)
        self.assertEqual(record["localization_files_scanned"], {"chi": 1, "eng": 39, "directory_locale": 437})
        seen, missing, literal, translated, referenced = set(), set(), set(), set(), set()
        counts = Counter()
        for raw, detail in record["fields"].items():
            for case in detail["occurrences"]:
                entry = case["source"], case["unit_id"]
                self.assertNotIn(entry, seen)
                seen.add(entry)
                lookup = case["effective_lookup_key"]
                result = case["production_lookup_result"]
                counts[case["static_lookup_class"]] += 1
                if case["has_type"]:
                    self.assertEqual(raw, lookup)
                    if case["static_scenario_or_card_references"]:
                        referenced.add(raw)
                else:
                    self.assertEqual(entry[0].split(".usc/")[0] + ".usc/units.yml", case["definition"])
                if case["project_ids"]:
                    self.assertFalse(case["has_type"])
                    self.assertNotEqual(lookup, raw)
                    self.assertFalse(result.startswith("ERR:"))
                    translated.add(result)
                elif lookup.startswith("id_"):
                    self.assertEqual(result, "ERR: " + lookup)
                    missing.add(result)
                else:
                    self.assertRegex(result, r"^unit_[0-9]+$")
                    self.assertEqual(result, raw)
                    literal.add(result)
        self.assertEqual(counts, record["classification"]["occurrences_by_class"])
        self.assertEqual((len(seen), len(translated), len(literal), len(missing)), (62, 21, 22, 5))
        self.assertEqual(referenced, {"unit_468"})


if __name__ == "__main__":
    unittest.main()
