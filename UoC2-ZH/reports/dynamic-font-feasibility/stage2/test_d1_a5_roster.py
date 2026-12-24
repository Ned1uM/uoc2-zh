"""Regression checks for the Alpha 5 exact-key roster union."""
from hashlib import sha256
import json
import sys
from pathlib import Path
from types import SimpleNamespace
import unittest

import d1_a5_roster as roster


def archived_review():
    return json.loads(Path(__file__).with_name("d1-a5.json").read_bytes())["review"]


class RosterTest(unittest.TestCase):
    def test_equal_old_translation_does_not_transfer_the_other_keys_types(self):
        previous = SimpleNamespace(
            titles={101: "同名", 103: "已有"},
            aliases={101: 101, 102: 101, 103: 103, 104: 103},
            direct={101: {"a", "b"}, 103: {"c"}},
            conditional={101: {"b2", "a2"}},
            resources={kind: None for kind in ("a", "b", "c", "a2", "b2", "c2")},
        )
        white = {
            101: dict(key="key_a", old="同名", text="全称"),
            103: dict(key="key_c", old="已有", text="全称"),
            104: dict(key="key_d", old="已有", text="同名"),
        }
        exact = {
            "key_a": ({"a"}, {"a2"}),
            "key_c": ({"c"}, {"c2"}),
            "key_d": ({"c2"}, set()),
        }
        expanded, mapping = roster._expand_white(previous, white, exact)
        self.assertEqual(expanded.titles, {101: "同名", 103: "已有", 20101: "全称"})
        self.assertEqual(expanded.direct[20101], {"a", "c"})
        self.assertEqual(expanded.conditional[20101], {"a2", "c2"})
        self.assertEqual(expanded.direct[101], {"a", "b", "c2"})
        self.assertEqual(expanded.conditional[101], {"a2", "b2"})
        self.assertEqual(expanded.direct[103], {"c", "c2"})
        self.assertNotIn(103, expanded.conditional)
        self.assertEqual([item["test_n"] for item in mapping.values()], [20101, 20101, 101])
        self.assertEqual(expanded.aliases, previous.aliases | {20101: 20101})
        self.assertEqual(previous.direct, {101: {"a", "b"}, 103: {"c"}})
        self.assertEqual(previous.conditional, {101: {"b2", "a2"}})

    def test_variant_unit_lists_compose_with_their_actual_container(self):
        scenario = Path("scenario")
        variant = scenario / "variants/one"
        files = {
            scenario / "units.yml": [{"id": 1}, {"id": 2}, {"id": 3}],
            scenario / "enroute_units.yml": [{"unit": {"id": 4}}, {"unit": {"id": 5}}],
            scenario / "prepositioned_assets.yml": [{"id": 11, "unit": {"id": 6}}, {"id": 12, "unit": {"id": 7}}],
            variant / "units.yml": [{"id": 1, "type": "different"}],
            variant / "enroute_units.yml": [{"unit": {"id": 8}}],
            variant / "prepositioned_assets.yml": [{"id": 13, "unit": {"id": 9}}, {"id": 14, "hq": {"id": 3}}],
            variant / "deleted_entities.yml": {"units": [2], "pp_assets": [12]},
        }
        self.assertEqual(roster._variant_records(files.get, scenario, variant, "units.yml"),
                         [{"id": 1, "type": "different"}, {"id": 3}])
        self.assertEqual(roster._variant_records(files.get, scenario, variant, "enroute_units.yml"),
                         [{"id": 8}])
        self.assertEqual(roster._variant_records(files.get, scenario, variant, "prepositioned_assets.yml"),
                         [{"id": 9}, {"id": 6}])

    def test_review_is_pinned_and_stress_is_separate(self):
        # A source archive or single-branch checkout need not contain the review branch.
        report = archived_review()
        white, blue, evidence = report["white"], report["blue"], report["sources"]
        self.assertEqual((len(white), len(blue)), (317, 12))
        self.assertEqual(white["11235"]["text"], "党卫军第17“古兹·冯·伯利辛根”装甲掷弹兵师")
        self.assertEqual(blue["2987"]["text"], "大德意志装甲部队")
        self.assertEqual(roster.STRESS, {2987: "“大德意志”装甲掷弹兵"})
        self.assertEqual((evidence["v151_commit"], evidence["v152_review_commit"]), (roster.BASE, roster.REVIEW))
        self.assertEqual(evidence["v152_review_commit"], "888df9ddcd3b5049d672e726089633488e3f677e")
        self.assertEqual(evidence["v152_review_csv_sha256"],
                         "2b266b0df7d236c87546b6119b66b2159ca0a918ed1f28adad6aeebc5b877924")


class NativeRosterTest(unittest.TestCase):
    enabled = False

    def test_full_context_preserves_legacy_types_and_paints_blue_stress(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462")
        import d1_a3_reinforcement as menu
        import d1_paint as paint
        import d1_population as population
        import d1_profiles as profiles
        import d1_serif_fit as fit

        with paint.runtime() as rt, paint.scratch_space() as work:
            titles, _ = population.population()
            data = fit.load(rt, work, {item.n: item.text for item in titles}, layouts=menu.layouts(rt))
            expanded, meta = roster.augment(rt, work, data)
            archived = archived_review()
            self.assertEqual(json.loads(json.dumps(meta)), {key: archived[key] for key in meta})
            self.assertEqual(meta["counts"]["union_titles"], 5642)
            self.assertEqual(meta["counts"]["affected_subtitle_types"], 43)
            self.assertEqual(meta["checks"]["revised_keys_with_scenario_records"], 296)
            self.assertEqual(meta["checks"]["revised_keys_catalogue_only"], 21)
            self.assertEqual(meta["checks"]["revised_inferred_with_no_segment_date"], 0)
            # Independent static oracle: unit_contexts_152.py at the pinned review commit.
            pairs = {row["key"]: sorted(set(row["direct"]) | set(row["conditional"]))
                     for row in meta["white"].values()}
            self.assertEqual((len(pairs), sum(map(len, pairs.values()))), (317, 412))
            self.assertEqual(sha256(json.dumps(pairs, sort_keys=True).encode("utf8")).hexdigest(),
                             "7a7cf85720418ea1f8e1843526447c1cded2fc82a831c63c47945c26e17027fe")
            self.assertEqual(meta["checks"]["legacy_direct_pairs"], 9357)
            self.assertEqual(meta["checks"]["legacy_conditional_pairs"], 1185)
            self.assertEqual(meta["checks"]["revised_keys_with_additional_conditional"], 6)
            self.assertEqual(profiles.types_for(expanded, 11236), ("ss_pzgr_42", "ss_wpzgr_dlc10"))
            self.assertEqual(profiles.types_for(data, 11236), ("ss_pzgr_42",))
            collision = meta["white"]["11235"]
            self.assertEqual((collision["test_n"], collision["direct"], collision["conditional"]),
                             (11236, ["ss_wpzgr_dlc10"], []))
            self.assertTrue(all(expanded.titles[n] == text for n, text in data.titles.items()))
            self.assertTrue(all(set(profiles.types_for(data, n)) <= set(profiles.types_for(expanded, n))
                                for n in data.titles))
            variants = meta["blue"]["2987"]["variants"]
            self.assertEqual([item["text"] for item in variants],
                             ["大德意志", "大德意志装甲部队", "“大德意志”装甲掷弹兵"])
            expected_counts = {
                "2919": 1, "2976": 2, "2987": 3, "3754": 6, "3851": 2, "3898": 2,
                "3924": 2, "3935": 16, "4029": 5, "4115": 2, "4122": 1, "4136": 1,
            }
            self.assertEqual({n: len(row["types"]) for n, row in meta["blue"].items()}, expected_counts)
            self.assertNotIn("sov_a_tank_dlc7", meta["blue"]["3935"]["types"])
            self.assertNotIn("ita_mot_40", meta["blue"]["4115"]["types"])
            for row in meta["blue"].values():
                for kind in row["types"]:
                    for scale in (100, 150, 200):
                        legacy = data.portraits[kind, scale]
                        merged = expanded.portraits[kind, scale]
                        self.assertEqual(legacy.right, merged.right)
                        self.assertTrue(all(merged.top[x] <= top for x, top in legacy.top.items()))
                        bounds = [item["scales"][str(scale)][kind]["bounds"] for item in row["variants"]]
                        self.assertEqual(min(merged.top.values()), min(bound[1] for bound in bounds))
                        self.assertEqual(expanded.get((kind,), scale), merged)
            json.dumps(meta, ensure_ascii=False)


if __name__ == "__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        NativeRosterTest.enabled = True
    unittest.main()
