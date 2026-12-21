"""Check the archived width, outline, and image results offline."""
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent


class PunctuationSpacingTests(unittest.TestCase):
    def test_spacing_target_and_neighbor_clearance(self):
        report = json.loads((HERE / 'd1-spacing.json').read_text('utf8'))
        self.assertEqual(report['codepoints'], 662)
        self.assertEqual(report['modes']['extra18'], 'extra18tight')
        self.assertEqual(report['sizes']['22']['10798']['extra18']['after']['width'], 126)
        self.assertEqual(report['sizes']['33']['10798']['extra18']['after']['width'], 189)
        for titles in report['sizes'].values():
            self.assertEqual(len(titles), 19)
            for modes in titles.values():
                for data in modes.values():
                    self.assertEqual(data['before']['height'], data['after']['height'])
                    self.assertEqual(data['saved'], data['before']['width'] - data['after']['width'])
                    self.assertGreaterEqual(data['saved'], 0)
                    for pair in data['adjacent_after']:
                        self.assertEqual(pair['substantial_overlap'], 0)
                        self.assertEqual(pair.get('unaliased_8x_overlap', 0), 0)
        for name, expected in report['png_sha256'].items():
            self.assertEqual(hashlib.sha256((HERE / name).read_bytes()).hexdigest(), expected)

    def test_quote_limit_preserves_existing_overhang(self):
        report = json.loads((HERE / 'd1-spacing.json').read_text('utf8'))
        bearings = report['extra18_sidebearings_10379']
        for ch in '“”':
            self.assertLess(bearings[ch][1], 0)
            self.assertEqual(report['shapes'][ch]['extra18']['trim_right'], 0)
        self.assertEqual(report['sizes']['22']['10379']['extra18']['saved'], 1)
        self.assertEqual(report['sizes']['33']['10379']['extra18']['saved'], 0)


if __name__ == '__main__':
    unittest.main()
