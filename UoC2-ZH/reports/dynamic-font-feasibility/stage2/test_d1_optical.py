"""Check the fixed-size optical proof and image fingerprints offline."""
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
TIERS = ('control', 'narrow', 'extra', 'extra20', 'extra18', 'extra16')


class OpticalTests(unittest.TestCase):
    def test_proof_keeps_both_font_sizes_and_six_modes(self):
        report = json.loads((HERE / 'd1-optical.json').read_text('utf8'))
        self.assertEqual(report['raster_sizes'], [22, 33])
        self.assertEqual(report['optical_designs'], {'extra20': 20, 'extra18': 18, 'extra16': 16})
        self.assertEqual(report['codepoints'], 662)
        sources = [row['source'] for row in report['cohort'].values()]
        self.assertEqual(sources.count('original'), 7)
        self.assertEqual(sources.count('extreme'), 6)
        for family, result in report['families'].items():
            for px, data in result['sizes'].items():
                self.assertEqual(set(data['exact_modes'].values()), set(TIERS))
                self.assertEqual(data['exact_boundary_controls'], 6)
                self.assertEqual(data['unconditional_no_hint_mismatches'], [])
                png = HERE / f'd1-optical-{family}-{px}.png'
                self.assertEqual(hashlib.sha256(png.read_bytes()).hexdigest(), data['image_sha256'])
                for modes in data['titles'].values():
                    self.assertEqual(tuple(modes), TIERS)
                    heights = {mode['height'] for mode in modes.values()}
                    self.assertEqual(len(heights), 1)
                    widths = [mode['width'] for mode in modes.values()]
                    self.assertEqual(widths, sorted(widths, reverse=True))


if __name__ == '__main__':
    unittest.main()
