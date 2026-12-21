"""Portable checks of the official roster and conditional type archive."""
import json
from pathlib import Path
import unittest

import d1_roster

HERE = Path(__file__).resolve().parent
DATA = json.loads(d1_roster.ARCHIVE.read_text("utf8"))


class RosterArchiveTest(unittest.TestCase):
    def test_explicit_titles_and_aliases_share_the_expected_keys(self):
        pairs, aliases = d1_roster.load_pairs(), d1_roster.load_aliases()
        self.assertEqual(len(pairs), 5392)
        self.assertEqual(sum(map(len, pairs.values())), 9357)
        self.assertEqual(len(aliases), 1007)
        self.assertFalse(pairs.keys() & aliases.keys())
        self.assertTrue(set(aliases.values()) <= pairs.keys())
        self.assertEqual(aliases[10379], 10375)
        self.assertEqual(pairs[10375], {"ita_inf_42", "ita_mot_dlc6"})
        samples = json.loads((HERE / "d1-real-samples.json").read_text("utf8"))
        self.assertEqual(DATA["corpus_digest"], samples["corpus"]["input_manifest_digest_sha256"])
        self.assertTrue({item["n"] for item in samples["samples"]} <= pairs.keys())

    def test_resources_cover_explicit_and_conditional_types(self):
        pairs, conditional = d1_roster.load_pairs(), d1_roster.load_segment_pairs()
        resources = d1_roster.load_type_resources()
        self.assertEqual(set().union(*pairs.values(), *conditional.values()), resources.keys())
        self.assertEqual(len(resources), 589)
        for unit_type, summary in resources.items():
            with self.subTest(unit_type=unit_type):
                self.assertEqual(len(summary["definitions"]), 1)
                self.assertTrue(summary["definitions"][0]["zh_subtitle"])
                for side in ("L", "R"):
                    locations = summary["portraits"][side]
                    self.assertTrue(locations)
                    self.assertTrue(all(path.endswith(f"/unit/{unit_type}/sheet_{side}.png") for path in locations))

    def test_conditional_candidates_remain_separate_from_explicit(self):
        pairs, conditional = d1_roster.load_pairs(), d1_roster.load_segment_pairs()
        self.assertEqual(len(conditional), 883)
        self.assertEqual(sum(map(len, conditional.values())), 1185)
        self.assertTrue(all(not (pairs[n] & additions) for n, additions in conditional.items()))
        self.assertEqual(pairs[12409], {"ger_mot_dlc4"})
        self.assertEqual(conditional[12409], {"ger_wmot_dlc4"})
        examples = DATA["progression_not_applied_to_pairs"]["conditional_pairs_examples"]
        for n, additions in conditional.items():
            evidence = examples[str(n)]
            self.assertEqual(additions, evidence.keys())
            self.assertTrue(all(row["from_type"] in pairs[n] and row["segment"].endswith("/data.yml")
                                and row["rule"] in {"base_type", "unit_id", "dated_history"}
                                for row in evidence.values()))


if __name__ == "__main__":
    unittest.main()
