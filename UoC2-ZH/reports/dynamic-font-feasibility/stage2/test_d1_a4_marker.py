"""Checks for Alpha 4's single, tightly bounded no-emblem exception."""

import argparse
from copy import deepcopy
import json
from types import SimpleNamespace as NS
import unittest

import d1_a4_marker as marker


class MarkerContractTest(unittest.TestCase):
    def setUp(self):
        self.data = NS(titles={11236: marker.TITLE}, direct={11236: {marker.KIND}}, conditional={},
                       aliases={11236: 11236})
        self.words = {marker.KEY: marker.TITLE}

    def test_single_title_and_type(self):
        marker._check_title(self.data, self.words)

    def test_new_localization_key_fails(self):
        with self.assertRaisesRegex(RuntimeError, "Another localization key"):
            marker._check_title(self.data, {**self.words, "new_key": marker.TITLE})

    def test_new_alias_or_type_pair_fails(self):
        for field, override in (("aliases", {11236: 11236, 11237: 11236}),
                                ("aliases", {}),
                                ("direct", {11236: {marker.KIND, "foreign_type"}}),
                                ("conditional", {11236: {"foreign_type"}})):
            values = {**vars(self.data), field: override}
            with self.subTest(field=field), self.assertRaisesRegex(RuntimeError, "aliases and type pairs"):
                marker._check_title(NS(**values), self.words)

    def test_renumbered_or_retyped_record_fails(self):
        marker._check_record({"id": 11, "name_brief": marker.KEY}, 11, "Nordwind")
        for row in ({"id": 12}, {"id": 11, "type": "different"}, {"id": 11, "name_brief": "different"}):
            with self.subTest(row=row), self.assertRaisesRegex(RuntimeError, "changed"):
                marker._check_record(row, 11, "Nordwind")


class NativeMarkerTest(unittest.TestCase):
    enabled = False

    def test_stock_proof_grants_exception_only_to_11236(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462 and v1.5.1")
        import d1_a3_reinforcement as menu
        import d1_paint as paint
        import d1_roster as roster
        import d1_serif_fit as fit

        with paint.runtime() as rt, paint.scratch_space() as work:
            snapshot = rt.p.ROOT / "UoC2-ZH/translation_status.json"
            entries = {row["n"]: row["text"] for row in json.loads(snapshot.read_bytes())["entries"]}
            titles = {n: entries[n] for n in roster.load_pairs()}
            data = fit.load(rt, work, titles, layouts=menu.layouts(rt))
            before = deepcopy((data.titles, data.direct, data.conditional, data.aliases))
            result = marker.proof(rt, data)
            self.assertEqual((data.titles, data.direct, data.conditional, data.aliases), before)
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(result["inactive_markers"], [11236])
        self.assertFalse(result["third_party_and_player_renames_checked"])
        self.assertEqual({row["source"]: row["unit_id"] for row in result["contexts"]},
                         {source: unit_id for source, (unit_id, _) in marker.ROOTS.items()})
        self.assertEqual([row["deployment_records"] for row in result["contexts"]], [1, 16, 16])
        self.assertEqual([row["checked_segment_tables"] for row in result["contexts"]], [0, 0, 10])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    args, rest = parser.parse_known_args()
    NativeMarkerTest.enabled = args.native
    unittest.main(argv=[__file__, *rest])
