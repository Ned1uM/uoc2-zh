"""Archive checks, including failure controls. No game, fonts or network needed."""
import hashlib
import json
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
REPORT = HERE / "d1-candidates.json"


class TestCandidates(unittest.TestCase):
    def test_real_resolver_and_file_identity(self):
        self.assertTrue(REPORT.is_file(), 'missing offline resolver run')
        data = json.loads(REPORT.read_text(encoding='utf8'))
        self.assertEqual(set(data['fonts']), {'base','glow','smiley_otf','smiley_ttf'})
        for label, record in data['fonts'].items():
            self.assertEqual(record['coverage'], 39)
            if label == 'base':
                continue
            self.assertEqual(record['requested'], record['family']+'-Bold.ttf')
            self.assertEqual(record['opened_sha256'], record['source_sha256'])
            self.assertIn(record['source_sha256'], (HERE/'G5-review.md').read_text(encoding='utf8'))
            if label.endswith('ttf'):
                self.assertEqual(record['signature'], '00010000')
            else:
                self.assertEqual(record['signature'], '4f54544f')
                self.assertTrue(record['otf_only_miss'])
                self.assertTrue(record['direct_and_alias_equal'])

    def test_rendered_matrix(self):
        self.assertTrue(REPORT.is_file(), 'missing rendered samples')
        data = json.loads(REPORT.read_text(encoding='utf8'))
        history = json.loads((HERE.parent/'probe-evidence.json').read_text(encoding='utf8'))
        for scale in (100,150):
            old = history['text_probe'][f'unit_{scale}']
            block = data['samples'][str(scale)]
            expected = {str(x['n']):x['attempts'][0]['rect'] for x in old['extra_samples']}
            self.assertEqual(len(expected),7)
            self.assertEqual(set(block),set(expected))
            for n,row in block.items():
                self.assertEqual(set(row),set(data['fonts']))
                self.assertEqual(row['base']['rect'],expected[n])
                for metrics in row.values():
                    rect = metrics['rect']
                    self.assertEqual(rect['x']+rect['w'],old['optimistic_anchor_px'])
                    self.assertEqual(metrics['surface'],[rect['w'],rect['h']])
                    self.assertGreater(metrics['ink_pixels'],0)
                    self.assertEqual(metrics['margin'],old['synthetic_safe_width']-rect['w'])
                    low, high = old['synthetic_vertical_bounds']
                    self.assertEqual(metrics['fits'],metrics['margin']>=0 and
                                     rect['y']>=low and rect['y']+rect['h']<=high)
                    self.assertIn('ink_y',metrics, 'actual ink is distinct from full surface')
                    top,bottom = metrics['ink_y']
                    self.assertTrue(rect['y']<=top<bottom<=rect['y']+rect['h'])
                    self.assertGreaterEqual(metrics['first_bearing'], 0, 'check leading glyph workaround')
                self.assertEqual(row['smiley_ttf']['surface'][0],row['smiley_otf']['surface'][0])
            png=(HERE/f'd1-candidates-{scale}.png').read_bytes()
            self.assertEqual(hashlib.sha256(png).hexdigest(),data['sheets'][str(scale)])


if __name__ == '__main__':
    unittest.main()
