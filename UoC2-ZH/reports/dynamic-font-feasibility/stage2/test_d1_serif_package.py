"""Portable Alpha 2 ZIP tests and an opt-in native A/B font probe."""

import argparse
from io import BytesIO
from pathlib import Path
import shutil
import stat
import struct
import sys
import unittest
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

import d1_serif_package as package


# Minimal OpenType/CFF directory fixture. The native test uses the actual CID font.
FONT = struct.pack(">4s4H4s3I", b"OTTO", 1, 16, 0, 0, b"CFF ", 0, 28, 4) + bytes((1, 0, 4, 4))


class ZipTest(unittest.TestCase):
    def test_reproducible_and_exact_inventory(self):
        blob = package.make_zip(FONT)
        self.assertEqual(blob, package.make_zip(FONT))
        members = package.read_zip(blob)
        self.assertEqual(set(members), set(package.FILES))
        self.assertEqual(members[package.FONT], FONT)
        self.assertEqual(members[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif\nunit_h: 14\n")
        for name in (package.LICENSE, package.INSTRUCTIONS):
            self.assertEqual(members[name], (package.RELEASE / name).read_bytes())
        with ZipFile(BytesIO(blob)) as zip_file:
            self.assertEqual(zip_file.namelist(), [f"{package.PACKAGE}/{key}" for key in sorted(package.FILES)])
        license_notice, upstream = members[package.LICENSE].split(b"\n\n", 1)
        self.assertIn(b"Adobe Systems Incorporated", license_notice)
        self.assertEqual(package.sha(upstream), "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2")

    def test_reject_invalid_font_headers_and_truncated_tables(self):
        for data in (b"", b"OTTO", b"\x00\x01\x00\x00" + FONT[4:], FONT[:24], FONT[:-1],
                     FONT.replace(b"CFF ", b"CFF2"), FONT[:-4] + bytes((2, 0, 4, 4))):
            with self.subTest(data=data), self.assertRaises(ValueError):
                package.make_zip(data)
        with self.assertRaises(ValueError):
            package.read_zip(b"not a ZIP")

    def test_reject_other_packages_unsafe_paths_and_changed_contents(self):
        members = package.read_zip(package.make_zip(FONT))
        patch_path = f"{package.PACKAGE}/{package.PATCH}"
        font_path = f"{package.PACKAGE}/{package.FONT}"
        for key, filename, mode, data, compression in (
            (package.FONT, "../escape", stat.S_IFREG, FONT, ZIP_STORED),
            (package.FONT, "C:/escape", stat.S_IFREG, FONT, ZIP_STORED),
            (package.FONT, f"UoC2-ZH-D1-Alpha1/{package.FONT}", stat.S_IFREG, FONT, ZIP_STORED),
            (package.PATCH, patch_path, stat.S_IFREG, b"unit_h: 18\n", ZIP_STORED),
            (package.FONT, font_path, stat.S_IFLNK, FONT, ZIP_STORED),
            (package.FONT, font_path, stat.S_IFREG, FONT, ZIP_DEFLATED),
        ):
            with self.subTest(filename=filename, mode=mode, compression=compression):
                entries = {f"{package.PACKAGE}/{name}": (data, stat.S_IFREG, ZIP_STORED)
                           for name, data in members.items() if name != key}
                entries[filename] = (data, mode, compression)
                stream = BytesIO()
                with ZipFile(stream, "w") as archive:
                    for path, (content, file_mode, method) in entries.items():
                        entry = ZipInfo(path)
                        entry.external_attr = (file_mode | 0o644) << 16
                        archive.writestr(entry, content, compress_type=method)
                with self.assertRaises(ValueError):
                    package.read_zip(stream.getvalue())

    def test_reject_unapproved_work_root(self):
        for path in (package.HERE, package.HERE / ".serif-pkg-missing", Path(".serif-pkg-relative")):
            with self.subTest(path=path), self.assertRaises(ValueError):
                package.check_work(path)


class NativeTest(unittest.TestCase):
    enabled = False

    def test_serif_font_detection_activation_and_withdrawal(self):
        if not self.enabled:
            self.skipTest("Use --native with Build 25892462 and FontTools 4.69.1")
        import d1_paint as paint
        import d1_serif as trial
        import d1_serif_font as font
        from d1_serif_geometry import SAMPLES

        work = package.HERE / (".serif-pkg-test-" + uuid4().hex)
        work.mkdir()
        try:
            with paint.runtime() as rt:
                source = (rt.p.FONT_DIR / trial.FONT).read_bytes()
                control = font.subset(source)
                derived = font.build(control, {SAMPLES[n][1]: plan for n, plan in trial.PLANS.items()})
                blob = package.make_zip(derived)
                report = package.verify_zip(rt, work, blob)
                self.assertEqual(report["styles_checked"], 31)
                self.assertEqual(report["withdrawn"]["packages"], [package.BASE_PACKAGE])
                self.assertEqual(report["withdrawn"]["unit_h"], 28)
                self.assertEqual(report["files_sha256"][package.FONT], package.sha(derived))
                self.assertEqual([row["effective"] for row in report["prestart"] if row["exposed"]], ["chi"])
                self.assertTrue(all(not row["exposed"] for row in report["uncertain_prestart"]))
                self.assertFalse(report["resident_cross_language"]["automatic_isolation"])
                self.assertEqual(report["resident_cross_language"]["active_title"]["sha256"], package.sha(derived))

                paths, unit = package.open_enabled(rt, work)
                self.assertEqual(unit["unit_h"], 14)
                with paint.painter(rt, paths) as render:
                    data, _ = render(unit["unit_font"], SAMPLES[10798][1], 100, (236, 14))
                self.assertEqual(data["font"], Path(package.FONT).name)
                self.assertEqual(data["painted_rect"][2], 178)
                self.assertFalse(data["missing"])

                paths, configs, _, active = package.new_context(rt, work, False)
                unit = configs["unit"]
                self.assertEqual(active, [package.BASE_PACKAGE])
                self.assertEqual(unit["unit_h"], 28)
                with paint.painter(rt, paths) as render:
                    data, _ = render(unit["unit_font"], SAMPLES[10798][1], 100, (236, 28))
                self.assertEqual(data["font"], trial.FONT)
                self.assertEqual(data["painted_rect"][2], 324)
        finally:
            shutil.rmtree(package.check_work(work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--wheel", type=Path)
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    NativeTest.enabled = args.native
    unittest.main(argv=[sys.argv[0], *rest])
