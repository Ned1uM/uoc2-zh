"""Check independent fixtures and observed outcomes without font or game access."""
from pathlib import Path
import csv
import json
import unittest

HERE = Path(__file__).resolve().parent


class Holdout(unittest.TestCase):
    def test_coverage(self):
        path = HERE/'d1-holdout.csv'
        self.assertTrue(path.exists(), 'no recorded validation data')
        with path.open(encoding='utf8', newline='') as f:
            rows = list(csv.DictReader(f))
        src = json.loads((HERE.parent/'probe-evidence.json').read_text(encoding='utf8'))
        seven = {row['text'] for row in src['text_probe']['unit_150']['extra_samples']}
        seen = set()
        for row in rows:
            text = row['text']
            self.assertNotIn(text, seven)
            self.assertNotIn((text,row['px']), seen)
            seen.add((text,row['px']))
            self.assertTrue(set(text) <= set('0123456789'+''.join(seven)))
            self.assertEqual(row['mode'], 'extra' if len(text)>=16 else 'narrow' if len(text)>=14 else 'control')
            self.assertEqual(int(row['length']),len(text))
            self.assertEqual(int(row['budget']), {22:232,33:349}[int(row['px'])])
            raw, final = int(row['control_px']),int(row['context_px'])
            self.assertEqual(final,int(row[row['mode']+'_px']))
            self.assertGreater(raw,int(row['narrow_px']))
            self.assertGreater(int(row['narrow_px']),int(row['extra_px']))
            for delta in (0,10):
                budget = int(row['budget'])-delta
                optimum = next((mode for mode in ('control','narrow','extra')
                                if int(row[mode+'_px']) <= budget), 'none')
                self.assertEqual(row[f'widest_{delta}'], optimum)
        self.assertEqual(len(seen), 2*(6*7+4))
        self.assertTrue({13,14,15,16,17} <= {len(t) for t,_ in seen})


    def test_alternative_threshold(self):
        path = HERE/'d1-threshold.csv'
        self.assertTrue(path.exists(), 'no paired threshold run')
        with path.open(encoding='utf8',newline='') as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 2*(46+7))
        original = json.loads((HERE/'d1-context.json').read_text(encoding='utf8'))
        with (HERE/'d1-holdout.csv').open(encoding='utf8',newline='') as f:
            controls = {(x['px'],x['text']):x for x in csv.DictReader(f)}
        for r in rows:
            px,text = r['px'],r['text']
            old,new = int(r['threshold16_px']),int(r['threshold17_px'])
            if (px,text) in controls:
                baseline = controls[px,text]
                self.assertEqual(old,int(baseline['context_px']))
                if len(text)==16:
                    self.assertEqual(new,int(baseline['narrow_px']))
            else:
                self.assertEqual(old,original['sizes'][px]['samples'][r['source']]['calt_on']['width'])
            if len(text)==16:
                self.assertGreater(new,old)
            else:
                self.assertEqual(new,old)


if __name__=='__main__':
    unittest.main()
