"""Title-level fixture checks for the 18-design refinement pilot."""
import csv
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class RefinedSpacingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((HERE / 'd1-refine.json').read_text('utf8'))

    def test_fixture_and_approved_rows(self):
        evidence = self.report
        self.assertEqual(evidence['sizes'], [22, 33])
        self.assertEqual(evidence['margins'], [2, 3])
        self.assertEqual(evidence['title_y'], 18)
        with (HERE / 'd1-profiles-failed.csv').open(encoding='utf8', newline='') as file:
            targets = {r['n'] for r in csv.DictReader(file) if r['tier'] != 'control'}
        self.assertEqual(set(evidence['titles']), targets)
        self.assertEqual(len(targets), 102)
        approved = {}
        for n, row in evidence['titles'].items():
            self.assertEqual(len(row['delta']), len(row['text']))
            self.assertEqual(row['delta'][-1], 0)
            self.assertEqual(row['tier'], row['prior'] + 'refined')
            gaps = row['new']['clearance']
            allowed = (all(min(gap) >= margin for gap, margin in zip(gaps, evidence['margins']))
                       and not row['neighbor_regressions'] and row['changed'])
            self.assertEqual(row['passes'], allowed)
            if allowed:
                approved[n] = row['tier']
        self.assertEqual(evidence['approved'], approved)
        self.assertEqual(len(approved), 40)
        self.assertEqual(evidence['mixed_verification'], {'titles': 102, 'guard_rasters': 12, 'approved': 40})

    def test_priority_titles_and_images(self):
        evidence = self.report
        winner = evidence['titles']['10375']
        self.assertEqual(winner['type_count'], 2)
        self.assertEqual(winner['old']['widths'], [148, 221])
        self.assertEqual(winner['new']['widths'], [140, 209])
        self.assertEqual([row[0] for row in winner['new']['clearance']], [3, 6])
        risky = evidence['titles']['13257']
        self.assertFalse(risky['passes'])
        self.assertEqual([row[0] for row in risky['new']['clearance']], [-1, -1])
        for size, before in [('22', -1), ('33', 0)]:
            pair = next(item for item in risky['neighbors'][size] if item['pair'] == 'T”')
            self.assertEqual((pair['delta'], pair['before'], pair['after']), (45, before, 1))
        for name, expected in evidence['png_sha256'].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), expected)


if __name__ == '__main__':
    unittest.main()
