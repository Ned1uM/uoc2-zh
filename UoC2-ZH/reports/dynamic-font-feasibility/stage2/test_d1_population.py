"""Verify the joint-width policy and its compact archived CSVs without the game."""
import csv
from hashlib import sha256
import json
import unittest

from d1_population import (
    BUDGETS, HERE, MODES, POPULATION_SIZE, SIZES, compare_context, pick_widest,
)


class JointWidthTests(unittest.TestCase):
    def test_inclusive_budget_and_both_sizes(self):
        refs = {'control': (232, 350), 'narrow': (230, 349), 'extra': (212, 315)}
        self.assertEqual(pick_widest(refs, (232, 349)), 'narrow')
        self.assertEqual(pick_widest(refs, (232, 350)), 'control')
        self.assertEqual(pick_widest(refs, (222, 339)), 'extra')
        self.assertIsNone(pick_widest(refs, (211, 339)))
        self.assertIsNone(pick_widest(refs, (222, 314)))

    def test_archived_choices_and_overflow_partition(self):
        report_path = HERE / 'd1-population.json'
        choices_path = HERE / 'd1-population-widths.csv'
        overflow_path = HERE / 'd1-population-overflow.csv'
        report = json.loads(report_path.read_text('utf8'))
        self.assertEqual(report['population']['deduplicated_titles'], POPULATION_SIZE)
        self.assertEqual(report['csv_sha256']['choices'], sha256(choices_path.read_bytes()).hexdigest())
        self.assertEqual(report['csv_sha256']['overflow'], sha256(overflow_path.read_bytes()).hexdigest())
        for family in report['families'].values():
            for scenario in BUDGETS:
                self.assertEqual(sum(family['widest_reference'][scenario].values()), POPULATION_SIZE)
                self.assertEqual(sum(family['contextual_vs_reference'][scenario].values()), POPULATION_SIZE)
        expected_overflow = {}
        distinct = set()
        with choices_path.open(newline='', encoding='utf8') as file:
            rows = list(csv.DictReader(file))
        for row in rows:
            key = row['family'], row['n']
            self.assertNotIn(key, distinct)
            distinct.add(key)
            widths = {mode: tuple(int(row[f'{mode}_{px}']) for px in SIZES) for mode in MODES}
            for scenario, budget in BUDGETS.items():
                selected = pick_widest(widths, budget)
                self.assertEqual(row[f'selection_{scenario}'], selected or 'none')
                self.assertEqual(row[f'calt_{scenario}'], compare_context(widths, budget, selected))
                if selected is None:
                    expected_overflow.setdefault(key, {**row, 'first_no_reference_at': scenario})
            self.assertNotEqual(row['selection_tight'], 'control')
        event_count = sum(POPULATION_SIZE - family['widest_reference']['tight']['control']
                          for family in report['families'].values())
        self.assertEqual(len(rows), event_count)
        with overflow_path.open(newline='', encoding='utf8') as file:
            actual_overflow = list(csv.DictReader(file))
        self.assertEqual(actual_overflow, list(expected_overflow.values()))


if __name__ == '__main__':
    unittest.main()
