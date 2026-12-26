"""Exercise the two new whole-run rules without the game or a font download."""
import unittest
from unittest.mock import Mock

import a4_type as current
import a4_identity
import a4_mount
import a4_nord


class HeaderTests(unittest.TestCase):
    def test_actual_inner_edge_not_size_switch(self):
        widths = {18: 227, 27: 341, 36: 454}
        for scale in (100, 150, 200):
            self.assertEqual(current.header_budget(scale), widths[18*scale//100])
        raster = Mock()
        raster.width.side_effect = lambda font, px, name: widths[px] + (1 if name == current.TITLE else -1)
        self.assertEqual(current.need_adjustment(raster, [{"name": current.TITLE}, {"name": "对照"}]),
                         {current.TITLE})

    def test_new_overflow_requires_review(self):
        raster = Mock()
        raster.width.return_value = 600
        with self.assertRaisesRegex(RuntimeError, "Recheck overflowing"):
            current.need_adjustment(raster, [{"name": current.TITLE}, {"name": "新关卡"}])

    def test_exact_header_rule(self):
        name = current.TITLE
        run = list(range(len(name)))
        plan = list(current.header_plan(name, run))
        self.assertEqual([item[0] for item in plan], run)
        self.assertTrue(all(item[2] == 100 for item in plan))
        dash = name.index("-")
        self.assertEqual(plan[dash], (dash, 100, 100, 0))
        self.assertTrue(all(item[1] == 92 for i, item in enumerate(plan) if i != dash))
        self.assertEqual(plan[-1][-1], 0)
        for other in (name[:-1], name+" ", " "+name, name+"战役", a4_nord.SCORE):
            with self.assertRaises(ValueError):
                list(current.header_plan(other, list(other)))
        with self.assertRaises(ValueError):
            list(current.header_plan(name, run[:-1]))

    def test_distinct_family_identities(self):
        self.assertEqual({v.family for v in current.FIELDS.values()}, set(a4_mount.FAMILIES))
        self.assertEqual(len(a4_mount.D2), 8)
        self.assertEqual(len(set(a4_mount.D2.values())), 4)
        self.assertEqual(current.SHARED["header"], "score")
        for field in current.FIELDS.values():
            identity = a4_identity.names(field.family)
            self.assertEqual(identity[6]+".ttf", field.filename)
            self.assertEqual(identity[5], "Version 0.4")
            self.assertIn("Alpha 4", a4_identity.notice(field.family))
            self.assertEqual("shared scenario header" in a4_identity.notice(field.family),
                             field.family == current.FIELDS["score"].family)
            self.assertEqual("turn labels" in a4_identity.notice(field.family),
                             field.family in a4_identity.TIMED)
        for field in current.old.FIELDS.values():
            with self.assertRaises(ValueError):
                a4_identity.names(field.family)

    def test_postscript_files_match_both_patches(self):
        for panel in ("score", "objective"):
            field = current.FIELDS["score"]
            family = a4_mount.D2[panel+".title_font"]
            self.assertEqual(family, field.family)
            self.assertEqual(a4_mount.filename(family), field.filename)
            self.assertEqual(a4_mount.PADDINGS[panel], 8)

    def test_legacy_description_rejected_before_delegating(self):
        with self.assertRaisesRegex(ValueError, "four Alpha 4 faces"):
            a4_identity.validate(None, b"", "UoC2D2Desc1")


if __name__ == "__main__":
    unittest.main()
