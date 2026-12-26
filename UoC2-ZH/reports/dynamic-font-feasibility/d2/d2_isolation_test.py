"""Isolation and rollback tests. Named marker faces exercise routing and identity."""
from copy import deepcopy
from io import BytesIO
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import d2_isolation as iso


GAME = Path(os.environ.get("UOC2_GAME", r"E:\Steam\steamapps\common\Unity of Command 2"))
BASE = iso.HERE.parents[4] / "uoc2-zh-repo/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
D1 = iso.RELEASE / "enhanced-v1.0.0-rc.1/UoC2-ZH-Enhanced-v1.0.0-rc.1.zip"
WHEEL = iso.HERE.parents[4] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"


def marker(family, style):
    # Build a minimal face per family so a swapped file is observable via SDL.
    from fontTools.fontBuilder import FontBuilder
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    font = FontBuilder(1000, isTTF=True)
    glyphs = [".notdef", "space"]
    font.setupGlyphOrder(glyphs)
    font.setupCharacterMap({32: "space"})
    font.setupGlyf({glyph: TTGlyphPen(None).glyph() for glyph in glyphs})
    font.setupHorizontalMetrics({glyph: (500, 0) for glyph in glyphs})
    font.setupHorizontalHeader(ascent=800, descent=-200)
    font.setupNameTable({"familyName": family, "styleName": style})
    font.setupOS2(usWeightClass=700 if style == "Bold" else 400)
    font.setupPost()
    out = BytesIO()
    font.save(out)
    return out.getvalue()


class IsolationInputs(unittest.TestCase):
    def test_allowlist(self):
        fonts = dict.fromkeys(iso.FAMILIES, b"marker")
        entries = iso._extensions(fonts)
        self.assertEqual(set(entries), {
            "config/ui/sheets/objective.patch.yml", "config/ui/sheets/score.patch.yml",
            "assets/fonts/UoC2D2Obj1-Bold.ttf", "assets/fonts/UoC2D2Score1-Bold.ttf",
            "assets/fonts/UoC2D2Bonus1-Bold.ttf", "assets/fonts/UoC2D2Desc1-Regular.ttf"})
        for bad in ({}, fonts | {"UoC2D1Serif7": b"extra"}, fonts | {"UoC2D2Desc1": b""}):
            with self.subTest(keys=list(bad)), self.assertRaises(ValueError):
                iso._extensions(bad)

    def test_reject_unrelated_change_even_with_correct_families(self):
        raw = {"unit": {"unit_h": 18, "unit_font": {"font_family": "A"}},
               "objective": {"bonus_description_font": {"font_family": "B"}}}
        fields = {"unit.unit_font": "UoC2D1Serif7", "objective.bonus_description_font": "UoC2D2Desc1"}
        actual = deepcopy(raw)
        actual["unit"]["unit_h"] = 16
        for field, family in fields.items():
            name, key = field.split(".")
            actual[name][key]["font_family"] = family
        iso._check_config(actual, raw, fields)
        actual["objective"]["bonus_description_font"]["font_weight"] = "bold"
        with self.assertRaisesRegex(ValueError, "sheet fields"):
            iso._check_config(actual, raw, fields)

    def test_reject_unexpected_archive_entry_and_bad_digest(self):
        buffer = BytesIO()
        with ZipFile(buffer, "w") as z:
            z.writestr("pkg/one", b"hello")
            z.writestr("pkg/../extra", b"no")
        with iso._scratch() as work:
            file = work / "fixture.zip"
            file.write_bytes(buffer.getvalue())
            with self.assertRaisesRegex(ValueError, "Unexpected pkg files"):
                iso._archive(file, iso._sha(buffer.getvalue()), "pkg", ["one"])
            with self.assertRaisesRegex(ValueError, "Wrong archive"):
                iso._archive(file, "bad", "pkg", ["one"])


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and GAME.is_dir() and BASE.is_file()
                     and D1.is_file() and WHEEL.is_file(),
                     "Requires Build 25892462, Python 3.14, FontTools wheel and paired archives")
class NativeIsolation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if iso._sha(WHEEL.read_bytes()) != "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a":
            raise RuntimeError("Unexpected FontTools wheel")
        with patch.object(sys, "path", [str(WHEEL), *sys.path]):
            cls.markers = {name: marker(name, "Regular" if name == "UoC2D2Desc1" else "Bold")
                           for name in iso.FAMILIES}

    def test_reject_misrouted_face_and_wrong_weight(self):
        for swapped in ({"UoC2D2Obj1": self.markers["UoC2D2Score1"]},
                        {"UoC2D2Desc1": marker("UoC2D2Desc1", "Bold")}):
            with self.subTest(keys=list(swapped)), self.assertRaisesRegex(ValueError, "Unexpected loaded face"):
                iso.verify(GAME, BASE, D1, self.markers | swapped)

    def test_recheck_archive_after_callback(self):
        with iso._scratch() as work:
            base_copy = work / "base.zip"
            base_copy.write_bytes(BASE.read_bytes())

            def replace_fixture(paths, unit):
                base_copy.write_bytes(b"changed")

            with self.assertRaisesRegex(ValueError, "ZIP changed during replay"):
                iso.verify(GAME, base_copy, D1, self.markers, on_mounted=replace_fixture)

    def test_single_root_and_two_rollbacks(self):
        markers = self.markers
        observed = []
        previous = sys.modules.get("probe")

        def mounted(paths, unit):
            observed.append(Path(paths._user_packages_dir))
            self.assertEqual(unit["unit_font"]["font_family"], "UoC2D1Serif7")
            self.assertEqual(unit["unit_h"], 16)
            for key in markers:
                path = Path(paths.font_dir_abs(iso.filename(key)))
                self.assertEqual(path, observed[0] / iso.ENHANCED / "assets/fonts" / iso.filename(key))

        report = iso.verify(GAME, BASE, D1, markers, on_mounted=mounted)
        self.assertIs(sys.modules.get("probe"), previous)
        self.assertEqual(len(observed), 1)
        self.assertFalse(observed[0].parent.exists())
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertFalse(report["automatic_language_isolation"])
        self.assertNotIn(str(GAME), json.dumps(report))
        states = report["states"]
        self.assertEqual(states["base"], states["base_restored"])
        self.assertEqual(states["d1"], states["d1_restored"])
        self.assertEqual(states["d1_d2"]["unchanged_styles"], 26)
        self.assertEqual(len(states["d1_d2"]["packages"]), 2)
        for field, family in iso.D2.items():
            row = states["d1_d2"]["opened"][field]
            self.assertEqual(row["sha256"], iso._sha(markers[family]))
            self.assertEqual(row["family"], family)
            self.assertEqual(row["style"], "Regular" if family == "UoC2D2Desc1" else "Bold")
            self.assertTrue(row["path"].endswith("/" + iso.filename(family)))


if __name__ == "__main__":
    unittest.main()
