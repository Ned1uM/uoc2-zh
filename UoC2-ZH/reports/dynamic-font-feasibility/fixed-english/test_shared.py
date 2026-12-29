"""共享字库的证据边界、历史回放以及单条规则的最小实测。"""
import json
import unittest

import shared as s


class SharedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads(s.REPORT.read_text("utf-8"))
        cls.stable = cls.record["sources"]["enhanced-v1.1.0"]
        cls.alpha = cls.record["sources"]["d3-alpha3"]

    def test_only_full_target_may_change(self):
        old, new = [b"AA"], [b"B"]
        s.check_pair(s.SOURCE, old, new, new)
        with self.assertRaises(ValueError):
            s.check_pair(s.SOURCE, old, old, old)
        with self.assertRaises(ValueError):
            s.check_pair(s.SOURCE, old, new, [b"C"])
        with self.assertRaises(ValueError):
            s.check_pair(s.SOURCE, old, new + new, new + new)
        for guard in s.GUARDS:
            with self.subTest(guard=guard), self.assertRaises(ValueError):
                s.check_pair(guard, old, new)

    def test_kurland_and_previous_compression(self):
        smoke = s.verify(s.GAME, s.BASE, s.WHEEL.resolve(), smoke=True)
        self.assertIn(s.NORD, smoke["controls_per_style"])
        for name, result in smoke["sources"].items():
            full = self.record["sources"][name]
            self.assertEqual(result["derived_sha256"], full["derived_sha256"])
            for scale in s.SCALES:
                self.assertEqual(result["bonus"][str(scale)]["target"],
                                 full["bonus"][str(scale)]["target"])

    def test_only_one_real_exception(self):
        self.assertEqual(self.record["rule"], {s.SOURCE: s.DISPLAY})
        actual = self.record["corpus"]
        self.assertEqual(actual["target_source"], s.TABLE + "#5")
        self.assertEqual((actual["bonus_names"], actual["bonus_rows"], actual["target_rows"]),
                         (855, 9203, 6))
        self.assertEqual(actual["bonus_hq_common"], ["华沙", "莫德林"])
        self.assertFalse(self.record["installed"] or self.record["live_game_tested"])

    def test_bonus_masks_and_padding(self):
        widths, proof = s.reference()
        self.assertEqual(self.stable["bonus"], self.alpha["bonus"])
        self.assertEqual(self.record["per_face"], dict(name_states=5130, extra_padded=48, changed=6))
        for scale in s.SCALES:
            entry = self.stable["bonus"][str(scale)]
            previous = proof["bonus"]["replay"][str(entry["px"])]
            self.assertEqual(entry["before_sha256"], previous["ordered_mask_sha256"])
            self.assertNotEqual(entry["before_sha256"], entry["after_sha256"])
            self.assertEqual((entry["name_states"], entry["changed"], entry["extra_padded"]),
                             (1710, 2, 16))
            self.assertEqual(len(entry["padded_names"]), 8)
            self.assertNotIn(s.SOURCE, entry["padded_names"])
            self.assertEqual(set(entry["target"]), {"normal", "strike"})
            for target in entry["target"].values():
                self.assertTrue(target["equals_direct_chinese"])
                self.assertEqual((entry["limit_px"], target["original"]["width"]), widths[scale])
                self.assertEqual(target["replaced"]["width"], 112 * scale // 100)
                self.assertGreater(target["spare_px"], 0)

    def test_hq_roster_only_on_trial(self):
        self.assertNotIn("hq", self.stable)
        self.assertNotEqual(self.stable["derived_sha256"], self.alpha["derived_sha256"])
        self.assertEqual(self.record["corpus"]["placeholder"], "VII US")
        self.assertEqual(self.record["corpus"]["hq_titles"], 288)
        self.assertEqual(self.record["corpus"]["hq_rows"], 2028)
        _, prior = s.reference()
        for scale in map(str, s.SCALES):
            entry = self.alpha["hq"][scale]
            self.assertEqual((entry["title_states"], entry["changed"]), (289, 0))
            self.assertEqual(entry["extra_unpadded"], ["爱琴海司令部"])
            self.assertEqual(entry["normal_and_placeholder_sha256"],
                             prior["scales"][scale]["normal_and_placeholder_sha256"])


if __name__ == "__main__":
    unittest.main()
