"""Build 25892462 的目标、计分条件净宽。无输出文件或 GUI。"""
import json
import unittest

from p2_panels import (PRIMARY, BONUS, DESCRIPTION, DEADLINE, SCORE, VALUE, TOTAL, RESULT,
                       LEVELS, collect)
from p2_shared import open_env


class PanelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open_env() as env:
            # 包括计分英文前后缀在内的名称都不交给测宽器。
            raw = env.width
            checks = set()

            def guarded(control, scale, enhanced, text, strike=False):
                if control in (BONUS, DESCRIPTION) or ("NAME" in text or "Destroy " in text):
                    raise AssertionError("测量了名称或说明")
                if control == PRIMARY and text and not text.isdigit():
                    raise AssertionError("主要目标字体只允许测威望")
                if control == SCORE and text and not text.startswith("+"):
                    raise AssertionError("计分名称字体只允许测倍率")
                checks.add(control)
                return raw(control, scale, enhanced, text, strike)

            env.width = guarded
            cls.rows, cls.report = collect(env)
            cls.measured = checks
            cls.expected = {(r["key"], r["control"]) for r in env.bindings
                            if r["confidence"] == "确认" and r["control"] in cls.report["by_control"]}
            cls.reference = [r for r in cls.rows if r["scale"] == 150]

    def test_sources(self):
        s = self.report
        self.assertEqual((s["scenes"], s["variants"], s["source_rows"], s["effective_rows"]),
                         (411, 108, 2093, 2810))
        self.assertEqual(s["excluded_sources"], [])
        self.assertEqual(s["visible_by_level"], dict.fromkeys(LEVELS, 2810))
        self.assertEqual(set(s["literals"]), {"Rout Army Group North"})
        self.assertEqual(len(s["profiles"]), 6)
        self.assertEqual(len(s["by_control"]), 10)
        self.assertEqual(self.measured, {PRIMARY, DEADLINE, SCORE, VALUE})
        json.dumps(s, allow_nan=False)

    def test_coverage_and_grouping(self):
        groups = set()
        for r in self.rows:
            k = r["key"], r["control"], r["state"], r["scale"], r["enhanced"]
            self.assertNotIn(k, groups)
            groups.add(k)
            self.assertIn(r["evidence"], ("replay", "model"))
            if r["width"] is None:
                self.assertEqual(r["key"], "id_sheet_turn")
                self.assertIn("10", r["occupied_by_turn"])
            else:
                self.assertEqual(r["row_width"], r["width"]+r["reserved"])
                self.assertLessEqual(r["width"], r.get("width_max", r["width"]))
                self.assertGreater(r["width"], 0)
        self.assertEqual({g[:2] for g in groups}, self.expected)
        self.assertEqual(len(groups), len({g[:3] for g in groups})*6)

    def test_fixed_rail(self):
        for scale, base, active, rail in ((100, 224, 232, 55), (150, 337, 349, 82), (200, 448, 464, 110)):
            for profile, full in (("base", base), ("enhanced", active)):
                stats = self.report["profiles"][f"{scale}-{profile}"]
                self.assertEqual(stats["row_width"], full)
                self.assertEqual(stats["rail"], rail)
                self.assertGreater(stats["min_rail_gap"], 0)
                self.assertEqual(stats["award_samples"]["额外失败"], ["无"])
                self.assertEqual(set(stats["award_samples"]["主要完成"]), {"25", "40", "50"})
                self.assertEqual(set(stats["award_samples"]["额外完成"]), {"20", "50"})
        for r in self.reference:
            if r["control"] in (BONUS, DESCRIPTION):
                self.assertEqual(r["reserved"], 82)

    def test_before_deadline(self):
        for enhanced, primary, score in ((False, 131, 149), (True, 174, 199)):
            for control, minimum in ((PRIMARY, primary), (SCORE, score)):
                records = [r for r in self.reference if r["control"] == control and
                           r["enhanced"] == enhanced and r["state"] == "未完成·期限前"]
                tight = min(records, key=lambda r: r["width"])
                self.assertEqual(tight["width"], minimum)
                self.assertTrue(tight["side"].startswith(" （第 "))
                self.assertGreaterEqual(tight["deadline"], 10)
                self.assertTrue(any(r["width_max"] > r["width"] for r in records))

    def test_deadline_and_late_scores(self):
        expired = [r for r in self.reference if r["state"] in ("未完成·到期", "未完成·逾期")]
        self.assertEqual({r["side"] for r in expired if r["control"] == PRIMARY}, {""})
        self.assertEqual({r["side"] for r in expired if r["control"] == SCORE and r["turn"] == r["deadline"]},
                         {" (20)", " (50)"})
        for profile in self.report["profiles"].values():
            pairs = profile["score_samples"]
            self.assertEqual({x[0] for x in pairs["未完成·逾期"]}, {" (40)", " (25)", " (0)"})
            self.assertEqual({x[2] for x in pairs["完成"]}, {"0/50", "25/50", "40/50", "50/50", "20/20"})
            self.assertEqual({x[2] for x in pairs["失败"]}, {"0/20"})

    def test_total_and_results(self):
        for r in self.reference:
            if r["control"] == TOTAL:
                if r["side"] == "+130%":
                    self.assertEqual(r["reserved"], 4+73)
                if not r["side"]:
                    self.assertEqual(r["reserved"], 0)
            if r["control"] == RESULT:
                self.assertEqual(r["side"] == "-", r["evidence"] == "replay")
        self.assertTrue(any(r.get("side") == "+130%" for r in self.reference))
        self.assertTrue(any("Keep 〔短名〕 Alive" in r["state"] for r in self.reference))
        self.assertTrue(any("Destroy 〔短名〕" in r["state"] for r in self.reference))


if __name__ == "__main__":
    unittest.main()
