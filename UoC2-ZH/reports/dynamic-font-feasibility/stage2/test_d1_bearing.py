"""Check the archived Scratch bearing controls without loading the game DLLs."""
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class BearingTests(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((HERE / 'd1-bearing.json').read_text('utf8'))

    def test_real_negative_bearings_leave_exact_selection_unchanged(self):
        self.assertEqual(self.report['literal_initial_space_count'], 0)
        for family, count in [('upright', 5), ('smiley', 57)]:
            results = self.report['families'][family]['real']
            for px in ('22', '33'):
                self.assertEqual(len(results['negative_at_size'][px]), count)
                self.assertEqual(results['counts'][f'{px}_prefixed'], count)
                self.assertEqual(results['counts'][f'{px}_left_overhang'], 0)
                self.assertEqual(results['counts'][f'{px}_right_overhang'], 0)
                for item in results['exact'].values():
                    self.assertEqual(item['selected_with_negative_bearing'], [])
                    self.assertEqual(item['whole_paint_differences'][px], [])

    def test_artificial_space_alias_recovers_shape_but_changes_literal_space(self):
        for family in self.report['families'].values():
            for px, tests in family['synthetic']['validations'].items():
                self.assertTrue(all(tests.values()), f'{px}: {tests}')
                runs = family['synthetic']['measures']
                self.assertGreater(runs['strict'][px]['near_edge_negative']['paint_rect'][2],
                                   runs['strict'][px]['near_edge_negative']['size_before_draw'])
                self.assertEqual(runs['alias'][px]['near_edge_negative'],
                                 runs['narrow'][px]['near_edge_negative'])


if __name__ == '__main__':
    unittest.main()
