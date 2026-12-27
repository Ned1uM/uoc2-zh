"""The prototype must fail closed before widening a rule or accepting drift."""
import unittest

import a2_checks as check


class Checks(unittest.TestCase):
    def test_only_one_family_rule(self):
        css = (check.HERE / "hq_sheet_chi.css").read_bytes()
        check.check_rule(css)
        for invalid in [css * 2, css.replace(b"hq_name", b"general_name"),
                        css.replace(b"}", b"font-size: 14px;}"),
                        css.replace(b"}", b"margin-bottom: -3px;}"),
                        css.replace(b"UoC2D2Bonus4", b"LiberationSerif")]:
            with self.subTest(css=invalid), self.assertRaises(ValueError):
                check.check_rule(invalid)

    def test_real_builder_routing(self):
        report = check.css_scope(check.GAME, (check.HERE / "hq_sheet_chi.css").read_bytes())
        self.assertEqual(report["hits"], ["hq_name"])
        self.assertEqual(report["scales"]["150"]["hq_name"], 30)
        self.assertEqual(report["changed"], {"hq_name": ["font-family"], "hq_name/text": ["font-family"]})
        self.assertEqual(report["routes"], 83)

    def test_reject_bearing_or_position_drift_even_with_equal_pixels(self):
        frame = {k: {"hq_name": [1, 2]} for k in check.POSITION}
        rows = [b"\x00\x80", b"\x00\x00"]
        check.same_frame(frame, rows, frame, rows)
        for field in check.POSITION:
            with self.assertRaises(ValueError):
                check.same_frame(frame, rows, frame | {field: {"hq_name": [2, 2]}}, rows)
        with self.assertRaises(ValueError):
            check.same_frame(frame, rows, frame, [rows[0], b"\0\1"])

    def test_controls_do_not_exclude_near_misses(self):
        names = {"波罗的海沿岸第1方面军", "波罗的海沿岸第2方面军"}
        cases = check.controls(names)
        self.assertTrue(names.isdisjoint(cases))
        for title in names:
            for s in (" " + title, title + " ", "甲" + title, title + "乙", title[:-1], title[1:]):
                self.assertIn(s, cases)
        self.assertIn("波罗的海沿岸第9方面军", cases)

    def test_shared_name_conflict_is_fatal(self):
        with self.assertRaises(ValueError):
            check.collision_check({"部队", "一二三"}, {"一二三", "一二"})
        self.assertEqual(check.collision_check({"部队"}, {"甲部队", "部"}), [["部队", "甲部队"]])
