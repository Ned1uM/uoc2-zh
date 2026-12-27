"""Fast, offline failure checks on the trial archive, frozen evidence and test routes."""
import copy
import json
import unittest
from zipfile import ZipFile, ZIP_DEFLATED

import trial as t
import verify_trial as verify


class Trial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meta, cls.files = t.audit(t.inputs.BASE)
        cls.hashes = t.rc.hashes(cls.files)
        cls.mount, cls.render, cls.routes = (json.loads((t.HERE / f).read_bytes())
                                             for f in ("cold-load.json", "render.json", "routes.json"))

    def test_release_scope(self):
        self.assertEqual(verify.manifest(t.inputs.BASE), verify.MANIFEST.read_bytes())
        new = json.loads(verify.MANIFEST.read_bytes())
        self.assertFalse(new["live_game_tested"] or new["installed"] or new["stable_release"])
        self.assertEqual((new["channel"], new["tag"]), ("alpha", "enhanced-d3-alpha3"))
        self.assertEqual(len(self.files), 11)
        self.assertEqual(len([k for k in self.files if k.endswith(".ttf")]), 5)
        self.assertEqual(set(self.files) - self.meta["files_sha256"].keys(), {t.CSS})
        self.assertEqual({k for k, h in self.meta["files_sha256"].items() if h != self.hashes[k]},
                         {t.FONT, t.README})
        with ZipFile(t.ARCHIVE) as z:
            self.assertIsNone(z.testzip())
            self.assertTrue(all(i.compress_type == ZIP_DEFLATED for i in z.infolist()))

    def test_readme_and_css(self):
        text = self.files[t.README].decode()
        for word in (t.VERSION, "v1.5.3", self.meta["base_yaml_sha256"], "v1.1.0", "150%", "撤回", "OFL.txt"):
            self.assertIn(word, text)
        self.assertNotIn("rc.1", text)
        self.assertEqual(self.files[t.CSS], (t.A2 / "hq_sheet_chi.css").read_bytes())

    def test_unexpected_files_and_changes_fail_before_extraction(self):
        with self.assertRaises(ValueError):
            t.read_archive(t.rc.archive({"../unexpected": b"x"}), self.hashes)
        with self.assertRaises(ValueError):
            t.read_archive(t.rc.archive({k: b"x" for k in self.files}), self.hashes)
        with self.assertRaises(ValueError):
            t.read_archive(t.ARCHIVE.read_bytes(), self.hashes | {t.FONT: self.meta["files_sha256"][t.FONT]})

    def test_restoration_includes_shared_font(self):
        broken = copy.deepcopy(self.mount)
        broken["states"]["d1_d2_restored"]["shared_font_sha256"] = self.hashes[t.FONT]
        with self.assertRaises(ValueError):
            verify.validate(self.meta, self.files, broken, self.render, self.routes)
        with self.assertRaises(ValueError):
            verify.validate(self.meta, self.files, self.mount | {"replays": {}}, self.render, self.routes)

    def test_counts_and_no_false_live_claims(self):
        bad = copy.deepcopy(self.render)
        bad["raster"]["bonus"]["extra_padded"] -= 1
        with self.assertRaises(ValueError):
            verify.validate(self.meta, self.files, self.mount, bad, self.routes)
        with self.assertRaises(ValueError):
            verify.validate(self.meta, self.files, self.mount, self.render | {"live_game_tested": True}, self.routes)

    def test_checklist_has_operable_samples(self):
        checklist = (t.HERE / "TESTS.md").read_text(encoding="utf8")
        for case in self.routes["scenarios"].values():
            self.assertIn(case["scene"], checklist)
            for code, hq in case["samples"].items():
                self.assertIn(code, checklist)
                self.assertEqual(code == "6SS", hq["requires_other_side"])
                if code == "DAK":
                    self.assertIsNone(hq["uv"])
                else:
                    self.assertEqual(hq["initial_grid"], {"own": int(code == "6SS"), "playable": 1})
        self.assertEqual(self.routes["scenarios"]["seydlitz"]["samples"]["LIX"]["general"], "")


if __name__ == "__main__":
    unittest.main()
