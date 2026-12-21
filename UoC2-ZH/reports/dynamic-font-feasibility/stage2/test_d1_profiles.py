"""Numerical checks for row and column occupancy. No original art required."""
from collections import Counter
import csv
import hashlib
import json
import unittest
import d1_profiles as p


class ProfileTests(unittest.TestCase):
    def test_selects_one_tier_across_both_scales_and_all_types(self):
        ordinary = ((3, 2, 4), (4, 3, 6))
        upgrade = ((2, 2, 3), (2, 4, 6))
        self.assertTrue(p.fits(ordinary))
        self.assertFalse(p.fits(upgrade))
        self.assertFalse(p.fits(p.worst([ordinary, upgrade])))
        self.assertEqual(p.worst([ordinary, upgrade]), ((2, 2, 3), (2, 3, 6)))
        with self.assertRaises(ValueError):
            p.worst([])
        with self.assertRaises(ValueError):
            p.fits(((5, 2, 8),))

    def test_profile_extracts_real_edges_and_ignores_stride_padding(self):
        class Image:
            def flush(self): pass
            def get_width(self): return 3
            def get_height(self): return 3
            def get_stride(self): return 16
            def get_data(self):
                return b"".join(bytes([0,0,0,a]) for a in (0,0,0,255, 0,1,0,255, 2,3,0,255))
        canvas = (Image(), -1, 7)
        self.assertEqual(p.profile(canvas), p.Heading({8: 0, 9: -1}, {-1: 9, 0: 9}))
        self.assertEqual(p.profile(canvas, True), {-1: 9, 0: 8})

    def test_sparse_profiles_and_pairing(self):
        a = p.Obstacle({8: 7, 9: 6}, {10: 19, 12: 20})
        b = p.Obstacle({8: 8, 10: 7}, {9: 15, 12: 18})
        combined = p.combine([a, b])
        self.assertEqual(combined, p.Obstacle({8: 8, 9: 6, 10: 7}, {9: 15, 10: 19, 12: 18}))
        name = p.Heading({8: 10, 9: 9}, {9: 9, 10: 8})
        self.assertEqual(p.distances(combined, name, 0, 1), (1, 7, 5))
        self.assertEqual(p.distances(combined, name, 1, 1), (1, 8, 4))
        self.assertEqual(p.distances(combined, name, -1, 1), (0, 6, 6))

    def test_union_is_exact_per_component_worst_case(self):
        from random import Random
        rng = Random(405)
        for _ in range(50):
            cases = [p.Obstacle({k: rng.randrange(10) for k in range(10)},
                                {k: rng.randrange(8, 16) for k in range(6, 12)}) for _ in range(5)]
            name = p.Heading({k: rng.randrange(6,12) for k in range(2, 7)},
                             {k: rng.randrange(2,7) for k in range(6,12)})
            actual = p.distances(p.combine(cases), name, 0, 1)
            target = tuple(map(min,zip(*(p.distances(row, name, 0, 1) for row in cases))))
            self.assertEqual(actual, target)


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((p.HERE / "d1-profiles.json").read_bytes())
        cls.counts = cls.report["counts"]
        cls.tables = {}
        for key in ("selected", "failed", "seven"):
            with (p.HERE / f"d1-profiles-{key}.csv").open(encoding="utf8", newline="") as f:
                cls.tables[key] = list(csv.DictReader(f))
        cls.choices = {int(row["n"]): row for row in cls.tables["selected"]}

    @staticmethod
    def margins(row):
        return tuple(tuple(int(row[f"{axis}_{scale}"]) for axis in ("portrait", "top", "subtitle"))
                     for scale in (100, 150))

    def test_digests_and_tiers(self):
        report = self.report
        for key, digest in {**report["csv_sha256"], "d1-roster.json": report["roster_sha256"]}.items():
            self.assertEqual(hashlib.sha256((p.HERE / key).read_bytes()).hexdigest(), digest)
        self.assertFalse(report["live"])
        self.assertTrue(report["restored"])
        self.assertEqual(report["order"], list(p.ORDER))
        self.assertEqual(report["margins"], [2, 3])
        self.assertEqual(report["anchor"], p.ANCHOR)
        self.assertEqual(report["titles"], 5392)
        self.assertEqual(len(self.tables["selected"]), len(self.choices))
        tiers = Counter(row["tier"] for row in self.choices.values())
        tiers["control"] += 5392 - len(self.choices)
        self.assertEqual(tiers, report["tiers"])
        self.assertEqual(5392 - tiers["control"], self.counts["titles_changed"])
        audit = json.loads((p.HERE / "d1-profile-neighbors.json").read_bytes())
        self.assertEqual(audit["selection_sha256"], report["csv_sha256"]["d1-profiles-selected.csv"])
        self.assertEqual(audit["tight_titles"], self.counts["titles_tight"])
        self.assertEqual(audit["tight_titles"], sum(v for k,v in tiers.items() if k.endswith("tight")))
        for entry in audit["sizes"].values():
            self.assertEqual(entry["neighbors"], 1019)
            self.assertEqual(entry["crossing_8x"], 0)

    def test_reconcile_failures(self):
        direct, conditional, resources = p.read_roster()
        self.assertEqual(len(resources), self.report["portrait_files"])
        self.assertEqual(len(direct), 5392)
        self.assertEqual(sum(len(types | conditional.get(n, set())) > 1 for n, types in direct.items()),
                         self.counts["titles_multitype"])
        failed = self.tables["failed"]
        keys = {(int(row["n"]), row["type"]) for row in failed}
        self.assertEqual(len(keys), len(failed))
        self.assertEqual(set(row["group"] for row in failed), {"direct", "segment"})
        for group, roster, total in (("direct", direct, 9357), ("segment", conditional, 1185)):
            rows = [row for row in failed if row["group"] == group]
            self.assertEqual(sum(map(len, roster.values())), total)
            self.assertEqual(total, self.counts[group+"_pairs"])
            self.assertEqual(total-len(rows), self.counts[group+"_pass"])
            negative = sum(min(map(min, self.margins(row))) < 0 for row in rows)
            self.assertEqual(total-negative, self.counts[group+"_clear"])
            for row in rows:
                n = int(row["n"])
                self.assertIn(row["type"], roster[n])
                self.assertEqual(row["tier"], self.choices[n]["tier"])
                self.assertFalse(p.fits(self.margins(row)))
                for gaps, worst in zip(self.margins(row), self.margins(self.choices[n])):
                    self.assertTrue(all(a >= b for a,b in zip(gaps, worst)))
        titles = {n for n, _ in keys}
        self.assertEqual(titles, {n for n,r in self.choices.items() if not p.fits(self.margins(r))})
        self.assertEqual(5392-len(titles), self.counts["titles_pass"])
        self.assertEqual(5392-sum(min(map(min, self.margins(self.choices[n]))) < 0 for n in titles),
                         self.counts["titles_clear"])

    def test_historical_cases(self):
        direct, conditional, _ = p.read_roster()
        rows = self.tables["seven"]
        self.assertEqual(len(rows), 13)
        self.assertEqual({int(r["historical_n"]) for r in rows}, set(p.gap.EXAMPLES))
        self.assertEqual([(r["historical_n"], r["type"]) for r in rows if not p.fits(self.margins(r))],
                         [("10379", "ita_mot_dlc6")])
        for n in {int(row["n"]) for row in rows}:
            cohort = [r for r in rows if int(r["n"]) == n]
            self.assertEqual({r["type"] for r in cohort}, direct[n] | conditional.get(n, set()))
            self.assertEqual({r["tier"] for r in cohort}, {self.choices[n]["tier"]})
            self.assertEqual(p.worst(list(map(self.margins, cohort))), self.margins(self.choices[n]))


if __name__ == "__main__":
    unittest.main()
