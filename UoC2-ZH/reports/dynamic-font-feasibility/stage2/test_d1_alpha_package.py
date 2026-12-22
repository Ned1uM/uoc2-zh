"""Portable archive checks and optional native probe-font package verification."""

import argparse
from io import BytesIO
from pathlib import Path
import shutil
import stat
import sys
import unittest
from uuid import uuid4
from zipfile import ZipFile, ZipInfo

import d1_alpha_package as alpha

FONT = b"\x00\x01\x00\x00" + bytes(range(64))
LICENSE = b"placeholder test license\n"
NOTES = b"placeholder test notes\n"


def raw_archive(entries):
    output = BytesIO()
    with ZipFile(output, "w") as archive:
        for filename, data, kind in entries:
            entry = ZipInfo(filename)
            entry.external_attr = (kind | 0o644) << 16
            archive.writestr(entry, data)
    return output.getvalue()


class ZipTest(unittest.TestCase):
    def test_reproducible_and_exact_inventory(self):
        blob = alpha.make_zip(FONT, LICENSE, NOTES)
        self.assertEqual(blob, alpha.make_zip(FONT, LICENSE, NOTES))
        members = alpha.read_zip(blob)
        self.assertEqual(members, {alpha.FONT: FONT, alpha.LICENSE: LICENSE,
                                   alpha.INSTRUCTIONS: NOTES, alpha.PATCH: alpha.PATCH_BYTES})
        with ZipFile(BytesIO(blob)) as archive:
            self.assertEqual(archive.namelist(), [f"{alpha.PACKAGE}/{key}" for key in sorted(alpha.FILES)])
            self.assertEqual(archive.read(f"{alpha.PACKAGE}/{alpha.PATCH}"),
                             b"unit_font:\n  font_family: UoC2D1Alpha\nunit_h: 18\n")

    def test_bad_contents(self):
        for malformed in (b"", b"OTTO" + FONT):
            with self.subTest(font=malformed), self.assertRaises(ValueError):
                alpha.make_zip(malformed, LICENSE, NOTES)
        for fields in ((FONT, b"", NOTES), (FONT, LICENSE, b"")):
            with self.assertRaises(ValueError):
                alpha.make_zip(*fields)
        with self.assertRaises(ValueError):
            alpha.read_zip(b"not a ZIP")

    def test_reject_extra_traversal_symlink_and_changed_patch(self):
        data = alpha.read_zip(alpha.make_zip(FONT, LICENSE, NOTES))
        entries = [(f"{alpha.PACKAGE}/{key}", value, stat.S_IFREG) for key, value in data.items()]
        for filename in ("../escape", "C:/outside.txt", f"{alpha.PACKAGE}/package.yml"):
            with self.subTest(filename=filename), self.assertRaises(ValueError):
                alpha.read_zip(raw_archive([*entries, (filename, b"escape", stat.S_IFREG)]))
        for filename, alternate, kind in ((alpha.FONT, b"symlink target", stat.S_IFLNK),
                                          (alpha.PATCH, b"unit_h: 26\n", stat.S_IFREG)):
            relative = f"{alpha.PACKAGE}/{filename}"
            changed = [(key, data, original) if key != relative else (key, alternate, kind)
                       for key, data, original in entries]
            with self.assertRaises(ValueError):
                alpha.read_zip(raw_archive(changed))


class NativeTest(unittest.TestCase):
    enabled = False

    def test_probe_font_enumeration_switch_and_withdrawal(self):
        if not self.enabled:
            self.skipTest("Use --native with the archived Windows game build")
        import d1_paint as paint

        work = alpha.HERE / (".alpha-pkg-test-" + uuid4().hex)
        work.mkdir()
        try:
            with paint.runtime() as rt:
                source = work / "probe.ttf"
                rt.iso.make_test_font(source)
                blob = alpha.make_zip(source.read_bytes(), LICENSE, NOTES)
                source.unlink()
                report = alpha.verify_zip(rt, work, blob)
                self.assertEqual(report["styles_checked"], 31)
                self.assertEqual(report["withdrawn"]["packages"], [alpha.BASE_PACKAGE])
                self.assertEqual(report["withdrawn"]["unit_h"], 28)
                self.assertEqual([row["effective"] for row in report["prestart"] if row["exposed"]], ["chi"])
                self.assertFalse(report["resident_cross_language"]["automatic_isolation"])
                paths, unit = alpha.open_enabled(rt, work)
                self.assertEqual(unit["unit_h"], 18)
                with paint.painter(rt, paths) as render:
                    record, _ = render(unit["unit_font"], "A", 100, (180, 18))
                self.assertEqual(record["font"], alpha.FAMILY + "-Bold.ttf")
                self.assertFalse(record["missing"])
        finally:
            shutil.rmtree(alpha.check_work(work))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--wheel", type=Path)
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    NativeTest.enabled = args.native
    unittest.main(argv=[sys.argv[0], *rest])
