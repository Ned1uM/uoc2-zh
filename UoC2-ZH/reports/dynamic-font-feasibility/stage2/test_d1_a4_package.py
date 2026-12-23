"""Portable Alpha 4 package checks and an opt-in native reload check."""

import argparse
from pathlib import Path
import shutil
from types import SimpleNamespace
import unittest
from uuid import uuid4

import d1_serif_package as package
from test_d1_serif_package import FONT


class ArchiveTest(unittest.TestCase):
    def test_patch_and_files_are_edition_specific(self):
        a4 = package.A4
        blob = package.make_zip(FONT, edition=a4)
        self.assertEqual(package.make_zip(FONT, edition=a4), blob)
        contents = package.read_zip(blob, edition=a4)
        self.assertEqual(set(contents), set(a4.files))
        self.assertEqual(a4.unit_h, 16)
        self.assertEqual(contents[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif4\nunit_h: 16\n")
        self.assertEqual(contents[a4.font], FONT)
        self.assertEqual(contents[package.LICENSE], (package.A3.release / package.LICENSE).read_bytes())
        for older in (package.A2, package.A3):
            with self.subTest(edition=older.name):
                self.assertEqual(older.unit_h, 14)
                self.assertTrue(older.patch.endswith(b"unit_h: 14\n"))
                with self.assertRaisesRegex(ValueError, "ZIP entries"):
                    package.read_zip(blob, edition=older)


class NativePackageTest(unittest.TestCase):
    enabled = False

    def test_only_reviewed_breaks_change_the_body(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462")
        from collections import Counter
        import d1_a4_select as select
        import d1_paint as paint
        import d1_serif as ab
        from test_d1_a3_double import _pixels

        def load(rt, work, edition):
            blob = (edition.release / f"{edition.name}.zip").read_bytes()
            face = package.read_zip(blob, edition=edition)[edition.font]
            return paint.isolated(rt, work, edition.family, face)

        expected = {100: (5157, 119, 2), 150: (5107, 88, 83), 200: (5195, 81, 2)}
        with paint.runtime() as rt, paint.scratch_space() as work:
            _, _, titles = ab.inputs(rt, rt.p.FONT_DIR / ab.FONT)
            _, paired, _, changed = select.designs(titles)
            old_paths, old = load(rt, work, package.A3)
            new_paths, new = load(rt, work, package.A4)
            with paint.painter(rt, old_paths) as before, paint.painter(rt, new_paths) as after:
                for s in select.SCALES:
                    moved = Counter()
                    for n, text in titles.items():
                        if n in changed:
                            continue
                        x = 236*s//100
                        a = _pixels(before(paint.without_shadow(old["unit_font"]), text, s, (x, 14*s//100)))
                        b = _pixels(after(paint.without_shadow(new["unit_font"]), text, s, (x, 16*s//100)))
                        self.assertTrue((a[0], a[2], a[3]-a[1], a[-1]) == (b[0], b[2], b[3]-b[1], b[-1]),
                                        f"Changed body or horizontal position: {n}/{s}")
                        if n not in paired:
                            moved[(b[1] > a[1]) - (b[1] < a[1])] += 1
                    self.assertEqual((moved[1], moved[0], moved[-1]), expected[s])

    def test_verified_zip_and_reloaded_title_anchors(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462 and the project FontTools wheel")
        import d1_a3_reinforcement as reinforcement
        import d1_paint as paint
        import d1_serif_alpha as prior

        a4 = package.A4
        blob = (a4.release / f"{a4.name}.zip").read_bytes()
        work = package.HERE / (".serif-pkg-a4test-" + uuid4().hex)
        work.mkdir()
        try:
            with paint.runtime() as rt:
                report = package.verify_zip(rt, work, blob, edition=a4)
                self.assertEqual(report["styles_checked"], 31)
                self.assertEqual(report["withdrawn"]["unit_h"], 28)
                self.assertEqual(report["withdrawn"]["packages"], [package.BASE_PACKAGE])
                active_languages = [row for row in report["prestart"] if row["exposed"]]
                self.assertEqual([row["effective"] for row in active_languages], ["chi"])
                self.assertEqual(active_languages[0]["unit_h"], a4.unit_h)
                paths, unit = package.open_enabled(rt, work, edition=a4)
                self.assertEqual(unit["unit_h"], a4.unit_h)
                evidence = reinforcement.proof(rt, active=unit)
                layouts = reinforcement.layouts(rt, active=unit)
                for case in evidence["cases"]:
                    internal = case["internal"]
                    self.assertEqual(internal["title_anchor_after_shadow"], [472, 32])
                    self.assertEqual(internal["subtitle_anchor_after_shadow"], [472, 96])
                    self.assertEqual(internal["title_font_family_yaml"], a4.family)
                    self.assertTrue(case["outer"]["viewport_covers_title_strip"])
                self.assertEqual([layouts[scale]["title_anchor_after_shadow"][1]
                                  for scale in (100, 150, 200)], [16, 24, 32])
                self.assertEqual(reinforcement.layouts(rt)[200]["title_anchor_after_shadow"], [472, 56])
                data = SimpleNamespace(layouts=layouts, titles={15007: "拉姆克旅"})
                args = rt, paths, unit, data, Path(a4.font).name
                _, old = prior.snapshot(*args, ids=(15007,), scales=(200,))
                _, actual = prior.snapshot(*args, ids=(15007,), scales=(200,), anchor_y=a4.unit_h)
                self.assertEqual(actual["15007"]["200"]["ink_bounds"][1]-old["15007"]["200"]["ink_bounds"][1], 4)
        finally:
            shutil.rmtree(package.check_work(work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--wheel", type=Path)
    args, rest = parser.parse_known_args()
    if args.wheel:
        import sys
        sys.path.insert(0, str(args.wheel.resolve()))
    NativePackageTest.enabled = args.native
    unittest.main(argv=[__file__, *rest])
