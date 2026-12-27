"""Validate the derived font with the game's read-only SDL_ttf renderer."""

import csv
import ctypes as ct
from hashlib import file_digest, sha256
from io import BytesIO
from itertools import groupby
import json
import os
from pathlib import Path
import sys
import unittest
from zipfile import ZipFile


D3 = Path(__file__).resolve().parents[1]
STUDY = D3.parent
WHEEL = Path(os.environ.get("UOC2_FONTTOOLS", STUDY.parents[3] /
                           "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"))
ARCHIVE = Path(os.environ.get("UOC2_V110_ARCHIVE", STUDY.parents[1] /
                             "release/enhanced-v1.1.0/UoC2-ZH-Enhanced-v1.1.0.zip"))
MEMBER = "UoC2-ZH-Enhanced/assets/fonts/UoC2D2Bonus4-Bold.ttf"
ARCHIVE_SHA256 = "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90"
WHEEL_SHA256 = "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a"
LONG = "南斯拉夫人民解放军第1集团军"
BALTIC = "波罗的海沿岸第2方面军"


def _xml(table, font):
    from fontTools.misc.xmlWriter import XMLWriter

    stream = BytesIO()
    table.toXML(XMLWriter(stream), font)
    return stream.getvalue()


class FontTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        for path in (WHEEL, ARCHIVE):
            if not path.is_file():
                raise unittest.SkipTest(f"Missing pinned input: {path}")
        for path, expected in ((WHEEL, WHEEL_SHA256), (ARCHIVE, ARCHIVE_SHA256)):
            with path.open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"Unexpected version of {path.name}")
        path_before = sys.path[:]
        cls.addClassCleanup(sys.path.__setitem__, slice(None), path_before)
        sys.path[:0] = [str(path) for path in (D3, STUDY / "stage2", STUDY / "d2", WHEEL)]
        import a2_font
        import d1_context
        import fontTools
        from d2_cases import DEFAULT_GAME

        if fontTools.__version__ != "4.69.1":
            raise ValueError("Expected FontTools 4.69.1")
        cls.font, cls.native = a2_font, d1_context
        with ZipFile(ARCHIVE) as archive:
            cls.source = archive.read(MEMBER)
        if sha256(cls.source).hexdigest() != a2_font.SOURCE_SHA256:
            raise ValueError("Unexpected Bonus4 member")
        with (D3 / "d3-widths.csv").open(encoding="utf-8-sig", newline="") as stream:
            cls.widths = {row["显示名"]: int(row["原样150%宽"]) for row in csv.DictReader(stream)
                          if row["控件"] == "司令部" and int(row["原样150%宽"]) > a2_font.BUDGETS[30]}
        cls.candidate, cls.plans = a2_font.build(cls.source, cls.widths)
        cls.game = Path(os.environ.get("UOC2_GAME", DEFAULT_GAME))

    def test_source_inventory_and_hash(self):
        self.assertEqual(len(self.plans), 35)
        self.assertEqual(set(self.plans), set(self.widths))
        self.assertEqual(self.plans, json.loads(json.dumps(self.plans, ensure_ascii=False)))
        self.assertEqual(self.font.build(self.source, dict(reversed(list(self.widths.items())))),
                         (self.candidate, self.plans))
        with self.assertRaisesRegex(ValueError, "released v1.1.0"):
            self.font.build(self.candidate, self.widths)

    def test_source_tables_line_metrics_and_lookups(self):
        with (self.font.serif._open(self.source) as before,
              self.font.serif._open(self.candidate) as after):
            self.assertEqual(set(before.reader.keys()), set(after.reader.keys()))
            changed_tables = {tag for tag in before.reader.keys() if before.reader[tag] != after.reader[tag]}
            self.assertLessEqual(changed_tables, {"head", "CFF ", "hmtx", "hhea", "maxp", "vmtx", "VORG", "GSUB"})
            self.assertEqual(len(after.getBestCmap()), 43029)
            self.assertEqual(after.getGlyphOrder()[:len(before.getGlyphOrder())], before.getGlyphOrder())
            for tag in ("hmtx", "vmtx"):
                self.assertEqual({glyph: after[tag].metrics[glyph] for glyph in before.getGlyphOrder()},
                                 before[tag].metrics)
            for field in ("ascent", "descent", "lineGap"):
                self.assertEqual(getattr(after["hhea"], field), getattr(before["hhea"], field))
            self.assertEqual(after["name"].getDebugName(6), "UoC2D2Bonus4-Bold")
            original, edited = before["GSUB"].table, after["GSUB"].table
            self.assertEqual(_xml(original.ScriptList, before), _xml(edited.ScriptList, after))
            old_lookups = original.LookupList.Lookup
            new_lookups = edited.LookupList.Lookup
            self.assertGreater(len(new_lookups), len(old_lookups))
            for old, new in zip(old_lookups, new_lookups):
                self.assertEqual(_xml(old, before), _xml(new, after))
            for old, new in zip(original.FeatureList.FeatureRecord, edited.FeatureList.FeatureRecord, strict=True):
                self.assertEqual(old.FeatureTag, new.FeatureTag)
                a, b = old.Feature.LookupListIndex, new.Feature.LookupListIndex
                if old.FeatureTag == "calt":
                    self.assertEqual(a, b[:len(a)])
                    self.assertTrue(b[len(a):])
                    self.assertTrue(all(i >= len(old_lookups) for i in b[len(a):]))
                else:
                    self.assertEqual(a, b)

    def test_three_sdl_sizes_and_exact_boundaries(self):
        if not (self.game / "bin/win64/SDL2_ttf.dll").is_file():
            self.skipTest("Game's SDL_ttf unavailable")
        native = self.native
        sdl, ttf = native.bind_game(self.game)
        self.assertEqual(ttf.TTF_Init(), 0)
        self.addCleanup(ttf.TTF_Quit)
        draw = native.renderer(sdl, ttf)
        glyph_metrics = native.bind(ttf, "TTF_GlyphMetrics", ct.c_int, ct.c_void_p, ct.c_uint16,
                                    *([ct.POINTER(ct.c_int)] * 5))
        for px, budget in self.font.BUDGETS.items():
            with (native.font_handle(sdl, ttf, self.source, px) as original,
                  native.font_handle(sdl, ttf, self.candidate, px) as candidate):
                for title, recorded in self.widths.items():
                    with self.subTest(px=px, title=title):
                        before, after = [native.measured(ttf, draw, handle, title)
                                         for handle in (original, candidate)]
                        self.assertEqual(len(before), len(after))
                        if px == 30:
                            self.assertEqual(len(before[0]), recorded)
                        self.assertGreater(len(before[0]), budget)
                        self.assertIn(len(after[0]), range(budget - 4, budget))
                        original_ink = native.metrics(before)["ink_bounds"]
                        ink = native.metrics(after)["ink_bounds"]
                        self.assertLessEqual(abs(sum(ink[1::2]) - sum(original_ink[1::2])), 1)
                        self.assertGreaterEqual(ink[3] - ink[1], {20: 16, 30: 22, 40: 30}[px])
                        columns = [max(column) >= 128 for column in zip(*after)]
                        self.assertGreaterEqual(sum(occupied for occupied, _ in groupby(columns)) - 1, 7)
                        left = ct.c_int()
                        self.assertEqual(glyph_metrics(original, ord(title[0]), ct.byref(left),
                                                        None, None, None, None), 0)
                        self.assertGreaterEqual(left.value, 0)
                        for text in ("X" + title, " " + title, title + "司令部", title + " ",
                                     "j" + title, " j" + title, "\u200d" + title, title + "\u200b"):
                            self.assertEqual(native.measured(ttf, draw, original, text),
                                             native.measured(ttf, draw, candidate, text), repr(text))
                for text in ("VII US", "列宁格勒方面军", "爱琴海司令部", " 爱琴海司令部"):
                    self.assertEqual(native.measured(ttf, draw, original, text),
                                     native.measured(ttf, draw, candidate, text), text)
                if px == 30:
                    for title, expect in ((LONG, (226, [1, 13, 225, 35])),
                                          (BALTIC, (225, [1, 11, 225, 37]))):
                        stats = native.metrics(native.measured(ttf, draw, candidate, title))
                        self.assertEqual((stats["width"], stats["ink_bounds"]), expect)


if __name__ == "__main__":
    unittest.main()
