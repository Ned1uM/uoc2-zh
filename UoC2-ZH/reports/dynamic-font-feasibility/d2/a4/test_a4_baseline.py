"""Frozen A3 evidence and reference staging without the game or any font files."""
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import a4_baseline as baseline


class Evidence(unittest.TestCase):
    def test_tightest_archived_title_limits(self):
        report = baseline.load()
        self.assertEqual(report["prototype"], "D2 Alpha 3")
        self.assertEqual(report["artifacts_sha256"]["a3-widths.csv"], baseline.WIDTHS_SHA256)
        limits = baseline._title_limits()
        self.assertEqual({p: len(v) for p, v in limits.items()}, {"primary": 20, "score": 27})
        name = "克拉斯诺格瓦尔杰伊斯克"
        self.assertEqual((limits["primary"][name], limits["score"][name]), (180, 178))
        self.assertNotIn("伏尔加-顿河运河", limits["primary"])
        self.assertEqual(limits["score"]["Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师"], 272)

    def test_reject_either_changed_archive_before_cache_use(self):
        read = Path.read_bytes
        for name in ("a3.json", "a3-widths.csv"):
            def changed(path):
                return read(path) + (b" " if path.name == name else b"")

            with self.subTest(name=name), patch.object(Path, "read_bytes", changed):
                with self.assertRaisesRegex(ValueError, name):
                    baseline.load()


class References(unittest.TestCase):
    def setUp(self):
        self.work, self.cache, self.source = Path("scratch"), Path("cache"), Path("originals")
        self.rt = SimpleNamespace(p=SimpleNamespace(FONT_DIR=self.source))
        self.faces = {p: p.encode() for p in baseline.prior.FIELDS}
        report = {"fonts": {p: {"sha256": sha256(blob).hexdigest()} for p, blob in self.faces.items()}}
        self.data = {self.cache / f.filename: self.faces[p] for p, f in baseline.prior.FIELDS.items()}
        self.enterContext(patch.object(baseline, "load", return_value=report))
        self.build = self.enterContext(patch.object(baseline, "_rebuild", return_value=self.faces.copy()))
        self.mkdir = self.enterContext(patch.object(Path, "mkdir", autospec=True))
        self.write = self.enterContext(patch.object(Path, "write_bytes", autospec=True))
        self.enterContext(patch.object(Path, "read_bytes", lambda path: self.data[path]))

    def test_four_verified_copies_and_two_shared_slots(self):
        files = baseline.reference_files(self.rt, self.work, [], [], self.cache)
        self.build.assert_not_called()
        self.assertEqual(files["Bold"], self.source / "NotoSerifCJKsc-Bold.otf")
        self.assertEqual(files["Regular"], self.source / "NotoSerifCJKsc-Regular.otf")
        self.assertEqual(files["Sans"], self.source / "NotoSansCJKsc-Bold.otf")
        self.assertIs(files["old_turn"], files["old_primary"])
        self.assertIs(files["old_time"], files["old_description"])
        self.assertEqual(len(files), 9)
        self.assertEqual(self.write.call_count, 4)
        for p, field in baseline.prior.FIELDS.items():
            dest = self.work / "alpha3" / field.filename
            self.assertEqual(files["old_" + p], dest)
            self.write.assert_any_call(dest, self.faces[p])

    def test_reject_any_changed_cache_member_before_staging(self):
        for panel, field in baseline.prior.FIELDS.items():
            path = self.cache / field.filename
            with self.subTest(panel=panel), patch.dict(self.data, {path: b"altered"}):
                with self.assertRaisesRegex(ValueError, panel):
                    baseline.reference_files(self.rt, self.work, [], [], self.cache)
        self.build.assert_not_called()
        self.mkdir.assert_not_called()
        self.write.assert_not_called()

    def test_rebuilt_bytes_are_subject_to_the_same_checks(self):
        self.build.return_value["score"] = b"changed"
        wheel = Path("custom.whl")
        with self.assertRaisesRegex(ValueError, "score"):
            baseline.reference_files(self.rt, self.work, [], [], wheel=wheel)
        self.assertEqual(self.build.call_args.args[-1], wheel)
        self.mkdir.assert_not_called()
        self.write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
