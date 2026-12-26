"""Fast checks for packaging regressions. Run the native replay separately."""
from io import BytesIO
import json
import unittest
from zipfile import ZipFile

import build_rc as rc
import verify_rc as verify


class CandidateTest(unittest.TestCase):
    def setUp(self):
        self.small = {"README.txt": b"readme", "config/ui/sheets/score.patch.yml": b"score\n"}
        self.expected = rc.hashes(self.small)

    def test_canonical_zip(self):
        a = rc.archive(self.small)
        b = rc.archive(dict(reversed(self.small.items())))
        self.assertEqual(a, b)
        verify.members(a, self.expected)

    def test_missing_extra_renamed(self):
        for name in ("../README.txt", "readme.txt", "old/README.txt", "localization/chi/strings.yml"):
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, "member"):
                verify.members(rc.archive(self.small | {name: b"data"}), self.expected)
        with self.assertRaisesRegex(ValueError, "member"):
            verify.members(rc.archive({"README.txt": b"readme"}), self.expected)

    def test_replaced_resource(self):
        with self.assertRaisesRegex(ValueError, "bytes"):
            verify.members(rc.archive(self.small | {"README.txt": b"other"}), self.expected)

    def test_store_and_trailing_comment(self):
        with self.assertRaisesRegex(ValueError, "metadata"):
            data = BytesIO()
            with ZipFile(data, "w") as z:
                for name, payload in self.small.items():
                    z.writestr(rc.ROOT + "/" + name, payload)
            verify.members(data.getvalue(), self.expected)
        data = BytesIO(rc.archive(self.small))
        with ZipFile(data, "a") as z:
            z.comment = b"test"
        with self.assertRaisesRegex(ValueError, "member"):
            verify.members(data.getvalue(), self.expected)

    def test_duplicate_name(self):
        data = BytesIO(rc.archive(self.small))
        with ZipFile(data, "a") as z, self.assertWarns(UserWarning):
            z.writestr(rc.ROOT + "/README.txt", b"second")
        with self.assertRaisesRegex(ValueError, "member"):
            verify.members(data.getvalue(), self.expected)

    def test_frozen_sources(self):
        meta = json.loads((rc.FOLDER / "manifest.json").read_bytes())
        stable = json.loads((rc.D1 / "manifest.json").read_bytes())
        prior = json.loads((rc.A4 / "a4.json").read_bytes())["isolation"]
        wanted = stable["files_sha256"] | prior["added_sha256"]
        self.assertNotEqual(meta["files_sha256"]["README.txt"], wanted["README.txt"])
        self.assertEqual(meta["files_sha256"], wanted | {"README.txt": meta["files_sha256"]["README.txt"]})
        self.assertEqual(meta["components"], ["D1", "D2"])
        self.assertEqual(meta["channel"], "candidate")
        self.assertFalse(meta["live_game_tested"])
        self.assertFalse(meta["automatic_language_isolation"])
        self.assertTrue(meta["source_resources_game_tested"])
        self.assertEqual(meta["base_yaml_sha256"], stable["base_yaml_sha256"])
        self.assertLess(meta["zip_bytes"], 100 * 1024**2)
        self.assertEqual(meta["zip_sha256"], rc.ARCHIVE_SHA)
        report = json.loads(rc.pinned(verify.EVIDENCE, meta["report_sha256"]))
        self.assertEqual(report["candidate_zip_sha256"], meta["zip_sha256"])
        self.assertEqual(report["files_sha256"], meta["files_sha256"])
        self.assertEqual(report["states"]["base_restored"], report["states"]["base"])

    def test_ready_archive(self):
        meta = verify.audit(rc.BASE)
        self.assertEqual(len(meta["files_sha256"]), 10)
        self.assertEqual(set(rc.FOLDER.iterdir()), {rc.FOLDER / rc.ZIP, rc.FOLDER / "manifest.json"})


if __name__ == "__main__":
    unittest.main()
