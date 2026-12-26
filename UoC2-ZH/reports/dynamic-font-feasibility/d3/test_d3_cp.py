"""HQ title argument replay, including the zero-limit tooltip branches."""
import json
import sys
import unittest

from d3_cp import _cases, verify
from d3_roster import DEFAULT_ARCHIVE, DEFAULT_GAME


class StateMatrix(unittest.TestCase):
    def test_nominal_and_suppressed_limits(self):
        cases = dict(_cases())
        self.assertEqual(len(cases), 196)
        self.assertEqual(cases[9, 3, 9, False], ("9", "/9", "brass", None))
        self.assertEqual(cases[9, 2, 7, True], ("7", "/7", "suppressed", "hq_sheet.cp_total_2"))
        self.assertNotIn((9, 2, 8, True), cases)
        self.assertEqual({v[1] for v in cases.values()}, {"/-", *(f"/{i}" for i in range(1, 10))})


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and DEFAULT_ARCHIVE.is_file()
                     and (DEFAULT_GAME / "lib/uoc2/game_world/hq_ctrl.pyc").is_file(),
                     "Requires Build 25892462, main v1.5.3 archive and Python 3.14")
class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = verify(DEFAULT_GAME, DEFAULT_ARCHIVE)

    def test_only_distinct_explicit_deployment_sources(self):
        r = self.report
        self.assertEqual((r["source_tables"], r["source_rows"], r["initial_replays"]), (332, 1468, 2936))
        self.assertEqual((r["key_general_pairs"], r["translated_pairs"]), (551, 487))
        self.assertEqual(r["initial_supply"], [3])
        self.assertEqual(r["initial_limits"], dict(zip("3456789", [4, 23, 75, 266, 154, 764, 182])))
        self.assertEqual(r["synthetic_replays"], 1468 * 196)
        self.assertEqual((r["title_states"], r["tooltip_states"]), (170, 172))

    def test_popov_and_govorov_share_name_but_have_different_limits(self):
        rows = self.report["examples"]
        self.assertEqual({x["name"] for x in rows}, {"波罗的海沿岸第2方面军"})
        full = {(x["general"], x["cp_remaining"], x["cp_total"]) for x in rows
                if x["supply"] == 3 and not x["unit_selected"]}
        self.assertEqual(full, {("波波夫", "3", "/3"), ("戈沃罗夫", "9", "/9")})
        self.assertEqual({x["css"] for x in rows if x["supply"] == 2}, {"brass_suppressed", "suppressed"})

    def test_zero_limit_restores_normal_style_and_keeps_distinct_tooltips(self):
        zero = {(x["cp_remaining"], x["cp_total"], x["css"], x["tooltip_override"])
                for x in self.report["examples"] if x["supply"] < 2}
        self.assertEqual(zero, {("0", "/-", None, "hq_sheet.cp_total_1"),
                                ("0", "/-", "brass", "hq_sheet.cp_total_0")})

    def test_portable_summary(self):
        data = json.dumps(self.report, ensure_ascii=False)
        self.assertEqual(json.loads(data), self.report)
        self.assertFalse(self.report["live_game_tested"])
        self.assertNotIn("_packages", data)
        self.assertNotIn(DEFAULT_GAME.as_posix(), data.replace("\\\\", "/"))


if __name__ == "__main__":
    unittest.main()
