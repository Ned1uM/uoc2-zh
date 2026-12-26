"""Native integration test for the in-memory exact-title experiment."""

import os
from pathlib import Path
import unittest

from d3_selective import FAMILY, SCALES, SIZES, verify


GAME = Path(os.environ.get("UOC2_GAME", r"E:\Steam\steamapps\common\Unity of Command 2"))
WHEEL = Path(__file__).resolve().parents[5] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"


@unittest.skipUnless((GAME / "bin/win64/SDL2_ttf.dll").is_file() and WHEEL.is_file(),
                     "Requires the stock Windows renderer and local FontTools wheel")
class SelectiveFontTests(unittest.TestCase):
    def test_exact_titles_are_narrower_and_controls_match_at_three_sizes(self):
        masks = {}

        def collect(text, original, selective):
            masks[text] = original, selective

        report = verify(GAME, WHEEL, on_masks=collect)
        self.assertEqual(report["family"], FAMILY)
        self.assertEqual(set(report["sizes"]), {str(px) for px in SIZES})
        self.assertIn("VII US", report["controls"])
        self.assertGreater(len(report["controls"]), 10)
        self.assertLess(report["single_member_zip_bytes"], report["bytes"])
        for mode in report["sizes"].values():
            self.assertEqual(mode["exact_raster_controls"], len(report["controls"]))
            for title, row in mode["titles"].items():
                with self.subTest(title=title, row=row):
                    self.assertLess(row["selective"]["width"], row["original"]["width"])
                    self.assertEqual(row["selective"]["height"], row["original"]["height"])
        normal, extreme = SCALES
        at_150 = report["sizes"]["30"]["titles"]
        self.assertEqual(set(masks), {normal, extreme})
        for title, sizes, ink_heights in ((normal, (317, 217), (30, 20)),
                                          (extreme, (407, 203), (30, 16))):
            self.assertTrue(at_150[title]["fits_budget_150"])
            for form, (width, height, alpha), expected_width, expected_ink in zip(
                ("original", "selective"), masks[title], sizes, ink_heights, strict=True
            ):
                self.assertEqual((width, height), (expected_width, 44))
                self.assertEqual(len(alpha), width * height)
                self.assertEqual(max(alpha), 255)
                _, top, _, bottom = at_150[title][form]["ink_bounds"]
                self.assertEqual(bottom - top, expected_ink)


if __name__ == "__main__":
    unittest.main()
