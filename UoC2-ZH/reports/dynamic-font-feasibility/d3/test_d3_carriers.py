"""Archive and stock SDL_ttf integration for the D3 font carrier comparison."""

import json
import os
from pathlib import Path
import unittest

from d3_carriers import BONUS, MEMBERS, PLACEHOLDER, _corpus, _ink, verify
from d3_roster import DEFAULT_ARCHIVE, DEFAULT_GAME, collect


HERE = Path(__file__).resolve().parent
GAME = Path(os.environ.get("UOC2_GAME", DEFAULT_GAME))
RELEASE = HERE.parents[2] / "release/enhanced-v1.1.0-rc.1/UoC2-ZH-Enhanced-v1.1.0-rc.1.zip"
WHEEL = HERE.parents[4] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"
AVAILABLE = os.name == "nt" and all(path.is_file() for path in (
    GAME / "bin/win64/SDL2.dll", GAME / "bin/win64/SDL2_ttf.dll", DEFAULT_ARCHIVE, RELEASE, WHEEL,
))


class Controls(unittest.TestCase):
    def test_ink_keeps_origin_and_ignores_trailing_transparency(self):
        self.assertEqual(_ink([b"\0\x01\0", b"\0\0\0"]), [b"\0\x01"])
        self.assertNotEqual(_ink([b"\0\0", b"\x01\0"]), _ink([b"\x01\0"]))

    def test_corpus_enforces_roster_and_adds_the_distinct_placeholder(self):
        names = [str(n) for n in range(288)]
        self.assertEqual(len(_corpus(names)), 289)
        self.assertIn(PLACEHOLDER, _corpus(names))
        with self.assertRaisesRegex(ValueError, "288 distinct"):
            _corpus(names[:-1] + [PLACEHOLDER])


@unittest.skipUnless(AVAILABLE, "Requires the pinned archives, wheel and stock Windows renderer")
class CarrierExperiment(unittest.TestCase):
    def test_official_bold_faces_and_in_memory_bonus_replacement(self):
        rows, _ = collect(GAME, DEFAULT_ARCHIVE)
        names = sorted({row["name"] for row in rows if row["kind"] != "catalogue"})
        report = verify(GAME, RELEASE, WHEEL, names)
        self.assertEqual(report, json.loads(json.dumps(report)))
        self.assertEqual(report["runs_per_size"], 289)
        self.assertEqual(set(report["comparison"]), set(MEMBERS))
        for filename, evidence in report["comparison"].items():
            expected = 289 if filename.startswith("UoC2D1") else 0
            with self.subTest(filename=filename):
                self.assertEqual(evidence["changed_count"], expected)
                for record in evidence["sizes"].values():
                    self.assertEqual(record["count"], expected)
                    self.assertEqual(record["line_height_changed_count"], expected)
                if expected:
                    self.assertIn(PLACEHOLDER, evidence["changed_names"])
                self.assertNotIn(PLACEHOLDER, evidence["ink_changed_names"])

        trial = report["replacement_experiment"]
        self.assertTrue(trial["tested"])
        self.assertEqual(trial["carrier"], BONUS)
        at_150 = trial["sizes"]["30"]
        self.assertEqual(at_150["d3_identical_controls"], 297)
        self.assertEqual([title["selective"]["width"] for title in at_150["titles"].values()], [217, 203])
        self.assertTrue(all(title["fits_budget_150"] for title in at_150["titles"].values()))
        self.assertEqual({px: len(controls) for px, controls in trial["bonus_controls"].items()},
                         {"14": 5, "21": 5, "28": 5})
        self.assertEqual(trial["bytes"]["archive_member_deflate"], trial["bytes"]["source_deflate9"])
        self.assertEqual(trial["bytes"]["deflate9_delta"], 5041)


if __name__ == "__main__":
    unittest.main()
