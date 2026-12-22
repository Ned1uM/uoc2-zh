"""Check the joint choice against the roster, accepted experiments and mixed font."""
import csv
import json
import unittest

import d1_combined as joint


class CombinedTests(unittest.TestCase):
    def test_mapping(self):
        old, aliases, tighter, repairs, _ = joint.choices()
        self.assertEqual(len(aliases), 22)
        self.assertEqual(len(tighter), 40)
        self.assertEqual(set(repairs), {11640, 15343})
        self.assertFalse(set(old) & set(aliases))
        self.assertTrue(set(tighter) < set(old))
        self.assertNotIn(13257, tighter)
        self.assertIn(10375, tighter)
        self.assertFalse(set(aliases) & {15938, 15939})

    def test_clearance_bounds(self):
        # The border and subtitle allow three placements, the portrait excludes both shifts.
        art = joint.p.Obstacle({9: 10, 10: 4, 11: 10}, {8: 15})
        heading = joint.p.Heading({10: 8}, {8: 12})
        self.assertEqual(joint.allowed_shifts(art, heading, 7, 2), [0])
        self.assertEqual(joint.allowed_shifts(art, heading, 7, 3), [])

    def test_cohorts_and_evidence(self):
        here = joint.HERE
        old, aliases, tighter, repairs, _ = joint.choices()
        first = json.loads((here / "d1-combined.json").read_bytes())
        final = json.loads((here / "d1-acceptance.json").read_bytes())
        replay = json.loads((here / "d1-replay.json").read_bytes())
        initial = json.loads((here / "d1-initial.json").read_bytes())
        mixed = json.loads((here / "d1-mixed-spacing.json").read_bytes())
        self.assertEqual(initial["selected"], final["initials"])
        self.assertEqual(mixed["approved"], final["mixed_spacing"])
        self.assertEqual(set(final["initials"]), {"15938", "15939"})
        self.assertEqual(len(final["mixed_spacing"]), 8)
        self.assertEqual(set(first["changes"]), set(map(str, aliases | tighter | repairs)))
        added = set(final["initials"]) | set(final["mixed_spacing"])
        self.assertEqual(set(first["failures"]) - added, set(final["failures"]))
        self.assertEqual(set(first["changes"]) | added, set(final["changes"]))
        self.assertEqual(final["aliases"], len(aliases) + len(initial["selected"]))
        self.assertEqual(final["registered"], len(old) + final["aliases"])
        self.assertEqual(final["boundary_rasters"], 840)
        for run in (first, final):
            for file, digest in (run["inputs"] | run.get("images", {})).items():
                self.assertEqual(joint.replay.sha((here / file).read_bytes()), digest)
            self.assertFalse(run["live"])
            self.assertTrue(run["restored"])
            self.assertEqual(run["restored_raster_sha256"], replay["expanded_raster_sha256"])
            self.assertEqual(run["margins"], [2, 3])
            self.assertEqual(run["scales"], [100, 150])
            self.assertEqual(run["anchor"], 18)

    def test_no_regression_by_type(self):
        rows = (joint.HERE / "d1-profiles-failed.csv").read_text("utf8").splitlines()
        groups = {(r["n"], r["type"]): r["group"] for r in csv.DictReader(rows)}
        for run, failed in (("combined", 64), ("acceptance", 54)):
            record = json.loads((joint.HERE / f"d1-{run}.json").read_bytes())
            counts = record["counts"]
            self.assertEqual(counts["titles_pass"], 5392 - failed)
            self.assertEqual(len(record["failures"]), failed)
            self.assertEqual(set(record["failures"]), {n for n, _ in groups} - record["changes"].keys())
            self.assertTrue(all(joint.p.fits(r["clearance"]) for r in record["changes"].values()))
            missed = {"direct": 0, "segment": 0}
            for n, row in record["failures"].items():
                self.assertTrue(row["types"])
                for kind, gaps in row["types"].items():
                    self.assertFalse(joint.p.fits(gaps))
                    missed[groups[n, kind]] += 1
                self.assertEqual(len(row["max_hits"]), 2)
                for total, strong in row["max_hits"]:
                    self.assertGreaterEqual(total, strong)
                    self.assertGreaterEqual(strong, 0)
            self.assertEqual(record["recovered_pairs"], len(groups) - sum(missed.values()))
            for group, total in (("direct", 9357), ("segment", 1185)):
                self.assertEqual(total, counts[group + "_pairs"])
                self.assertEqual(total - missed[group], counts[group + "_pass"])

    def test_residual_table(self):
        import d1_acceptance as acceptance
        here = joint.HERE
        final = json.loads((here / "d1-acceptance.json").read_bytes())
        raw = (here / "d1-remaining.csv").read_bytes()
        self.assertEqual(joint.replay.sha(raw), final["remaining_sha256"])
        rows = list(csv.DictReader(raw.decode().splitlines()))
        self.assertEqual(len(rows), 54)
        self.assertEqual({r["n"] for r in rows}, set(final["failures"]))
        self.assertEqual(sum(int(r["failed_types"]) for r in rows), 84)
        self.assertEqual(sum(max(int(r["body_hits_100"]), int(r["body_hits_150"])) > 0
                             for r in rows), 42)
        self.assertEqual(sum(min(int(r["trial_gap_100"]), int(r["trial_gap_150"])) >= 0
                             for r in rows), 13)
        self.assertTrue(all(int(r["trial_gap_100"]) < 2 or int(r["trial_gap_150"]) < 3
                            for r in rows))
        records = {int(n): v for n, v in final["failures"].items()}
        self.assertEqual(acceptance.remaining({"failures": records}), raw)
        self.assertEqual([n for n,row in records.items() if all(row["translations"])], [12354])

    def test_examples(self):
        final = json.loads((joint.HERE / "d1-acceptance.json").read_bytes())
        examples = final["examples"]
        seven = (joint.HERE / "d1-profiles-seven.csv").read_text("utf8").splitlines()
        cases = list(csv.DictReader(seven))
        self.assertEqual(len(cases), 13)
        self.assertFalse(set(final["failures"]) & {r["n"] for r in cases})
        self.assertEqual([g[0] for g in examples["10375"]["before"]["gaps"]], [-5, -6])
        self.assertEqual([g[0] for g in examples["10375"]["after"]["gaps"]], [3, 6])
        for n,ex in examples.items():
            self.assertEqual(joint.p.fits(ex["after"]["gaps"]), n not in final["failures"])

    def test_restore_raster(self):
        entry = ((75, "abc"), (92, "def"))
        self.assertEqual(joint.replay.raster_line(15, entry),
                         joint.replay.raster_line(15, json.loads(json.dumps(entry))))


if __name__ == "__main__":
    unittest.main()
