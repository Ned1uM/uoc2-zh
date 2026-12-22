"""Check final mixed-spacing archives with the standard library."""
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class MixedSpacingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads((HERE / 'd1-mixed-spacing.json').read_text('utf8'))

    def test_approved_clearance_and_boundaries(self):
        data = self.data
        original = (HERE / 'd1-refine.json').read_bytes()
        cohort = {n for n, row in json.loads(original)['titles'].items() if not row['passes']}
        self.assertEqual(len(cohort), 62)
        self.assertEqual(set(data['titles']), cohort)
        self.assertEqual(hashlib.sha256(original).hexdigest(), data['first_refinement_sha256'])
        self.assertEqual((data['anchor'], data['codepoints'], data['sizes'], data['margins']),
                         (18, 670, [22, 33], [2, 3]))
        approved = {n: row['tier'] for n, row in data['titles'].items() if row['passes']}
        self.assertEqual(data['approved'], approved)
        self.assertEqual(set(approved), {'11041', '11929', '11996', '12072', '12152', '13038', '13498', '14647'})
        for n in approved:
            row = data['titles'][n]
            self.assertEqual(row['neighbor_regressions'], 0)
            self.assertFalse(any(test['risk'] for test in row['quote_neighbors'].values()))
            self.assertTrue(all(min(gap) >= m for gap, m in zip(row['new']['clearance'], data['margins'])))
        for row in data['titles'].values():
            for edit in row['edits']:
                self.assertEqual(edit['pair'], row['text'][edit['i']:edit['i'] + 2])
                self.assertFalse(edit['pair'].isascii() and edit['pair'].isdecimal())
                quotes = '“”‘’「」『』' + chr(34) + chr(39)
                self.assertFalse(any(char in edit['pair'] for char in quotes))
                self.assertGreaterEqual(edit['reserve_after'], data['reserve'])

    def test_t_quote_risk_control_and_figures(self):
        row = self.data['titles']['13257']
        self.assertFalse(row['passes'])
        self.assertEqual(row['old_refinement']['widths'], [89, 133])
        self.assertEqual(row['new']['widths'], [88, 132])
        self.assertEqual([g[0] for g in row['new']['clearance']], [0, 0])
        quote_start = row['text'].index('T”')
        for records in row['quote_neighbors'].values():
            self.assertEqual(records['gaps'][str(quote_start)], [1, 1])
        for name, digest in self.data['png_sha256'].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    unittest.main()
