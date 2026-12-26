"""Fast checks for the recorded evidence. Rebuild using a4_run.py --record first."""
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import unittest

import a4_run as job

HERE = Path(__file__).resolve().parent


class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = job.a4_baseline.load()
        cls.data = json.loads((HERE / "a4.json").read_bytes())

    def test_report_and_artifacts(self):
        q = self.data
        self.assertEqual(q["prototype"], "D2 Alpha 4")
        self.assertFalse(q["live_game_tested"])
        self.assertEqual(job.compare(self.old, q), q["baseline"])
        self.assertEqual(set(q["artifacts_sha256"]), {"a4-widths.csv", "a4-comparison.png"})
        for name, digest in q["artifacts_sha256"].items():
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), digest)
        for sheet in ("objective", "score"):
            name = sheet+".patch.yml"
            self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(),
                             q["isolation"]["added_sha256"]["config/ui/sheets/"+name])

    def test_manifest_scope_rejects_missing_and_duplicate_changes(self):
        for slot in ("objective.title_font.font_family", "score.title_font.font_family", "score.side_padding"):
            for duplicate in (False, True):
                with self.subTest(slot=slot, duplicate=duplicate):
                    q = deepcopy(self.data)
                    edits = q["isolation"]["sheet_changes"]
                    if duplicate:
                        edits.append(slot)
                    else:
                        edits.remove(slot)
                    with self.assertRaisesRegex(RuntimeError, "Unexpected active pair"):
                        job.compare(self.old, q)

    def test_csv_diff_corresponds_to_five_score_states(self):
        with (HERE / "a4-widths.csv").open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual({row["缩放"] for row in rows}, {"100%", "150%", "200%"})
        for scale, width in job.a4_nord.TITLE_PX.items():
            subset = [r for r in rows if r["缩放"] == f"{scale}%"]
            changed = [r for r in subset if r["正文像素变化"] == "是"]
            self.assertEqual(len(changed), 5)
            self.assertEqual({r["正文"] for r in changed}, {job.a4_nord.SCORE})
            self.assertEqual({int(r["A4正文宽"]) for r in changed}, {width})
            self.assertTrue(all(int(r["A4余量"]) >= 0 for r in subset))
            self.assertTrue(all(r["A3后缀宽"] == r["A4后缀宽"] and r["A3分值宽"] == r["A4分值宽"]
                                for r in subset))

    def test_two_sheets_and_score_placement(self):
        q = self.data
        for scale, physical in (("100", 8), ("150", 13), ("200", 17)):
            headers = q["headers"]["scales"][scale]
            self.assertEqual(headers["objective"], headers["score"])
            self.assertEqual(set(headers["score"]["changed"]), job.current.HEADER_SET)
            probe = headers["score"]["changed"][job.current.TITLE]
            self.assertEqual(probe["after"]["frame_gap"], physical)
            score = q["geometry"]["scales"][scale]["score"]
            widths = q["widths"]["score"]["scales"][scale]
            ink = q["ink"]["scales"][scale]["a4"]
            self.assertEqual(score["budget"], ink["budget_px"])
            self.assertEqual(score["nordland_gap"], widths["nordland"]["minimum_gap_after"])
            self.assertEqual(score["nordland_gap"], ink["states"]["20/20"]["remaining_px"])
            self.assertFalse(ink["strong_contacts"])
            self.assertEqual(q["strike"]["scales"][scale]["forced_score"]["rows"], 13071)


if __name__ == "__main__":
    unittest.main()
