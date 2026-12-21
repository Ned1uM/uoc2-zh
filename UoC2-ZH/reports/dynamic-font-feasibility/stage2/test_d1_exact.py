"""Predeclared boundary controls for the exact-title GSUB experiment."""
import csv
import json
from pathlib import Path
import unittest

from d1_exact_cases import NESTED, PROBES, TARGET

HERE = Path(__file__).resolve().parent


class BoundarySpecificationTests(unittest.TestCase):
    def test_positive_and_negative_inputs_are_distinct(self):
        self.assertEqual(PROBES['exact'], (TARGET, 'extra'))
        negative = {text for key, (text, mode) in PROBES.items() if key != 'exact' and mode == 'control'}
        self.assertEqual(len(negative), len(PROBES) - 1)
        self.assertNotIn(TARGET, negative)

    def test_archived_rasters_and_boundaries(self):
        evidence = json.loads((HERE / 'd1-exact.json').read_text('utf8'))
        count = evidence['population']['deduplicated_titles']
        with (HERE / 'd1-exact-unavailable.csv').open(newline='', encoding='utf8') as file:
            unavailable = list(csv.DictReader(file))
        for family, details in evidence['families'].items():
            for suite in details['boundary_probes'].values():
                expected_cases = set(PROBES) | {f'nested_positive_{i}' for i in range(1, len(NESTED) + 1)}
                self.assertEqual(set(suite) - {'embedded_nul_truncates'}, expected_cases)
                for key in expected_cases:
                    self.assertTrue(suite[key]['equal'], msg=f'{family} {key}')
                self.assertTrue(suite['embedded_nul_truncates']['matches_prefix_at_api'])
            for scenario, results in details['scenarios'].items():
                failures = [r for r in unavailable if r['family'] == family and r['scenario'] == scenario]
                self.assertEqual(len(failures), results['unavailable'])
                self.assertEqual(results['joint_fit'], count - len(failures))
                self.assertEqual(results['unavailable_that_fit_both'], [])
                for actual in results['at_each_size'].values():
                    self.assertEqual(actual['counts']['exact_pixel_matches'], count)
                    self.assertEqual(actual['failures'], [])
                    self.assertEqual(actual['mutation_count'], 7 * sum(results['rule_targets'].values()))
                    self.assertEqual(actual['mutation_failures'], [])

if __name__ == '__main__':
    unittest.main()
