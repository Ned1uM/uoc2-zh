"""Verify mixed-size compounds with exact native shaping and an independent outline audit."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter
from types import SimpleNamespace
import unittest
from zipfile import ZipFile

import d1_a3_double as double
import d1_a4_font as a4
import d1_a4_proof as proof
import d1_a5_font as a5
import d1_serif_font as serif


HERE = Path(__file__).resolve().parent
SOURCE = CONTROL = GAME = None
PRESSURE = False
SAMPLES = (
    (14, ("第101“的里雅斯特”", "摩托化步兵师")),
    (13, ("党卫军第18“霍斯特·维瑟尔”", "志愿装甲掷弹兵师（部分兵力）")),
    (12, ("南斯拉夫人民解放军第11", "步兵师战斗群（第12营）")),
    (11, ("第127“西里西亚”装甲战斗群", "第511志愿装甲掷弹兵营（部分兵力）")),
)


def fixture(samples):
    rows, plans = {}, {}
    for size, pair in samples:
        text = "".join(pair)
        rows[text] = pair
        plans[text] = size, any(ch in serif.PUNCTUATION for ch in text), text
    return rows, plans


class Validation(unittest.TestCase):
    def test_sizes_and_spelling(self):
        rows, plans = fixture(SAMPLES)
        sizes = {text: p[0] for text, p in plans.items()}
        self.assertEqual(double._validate(rows, sizes), sizes)
        for no_design in ({}, dict.fromkeys(rows, 10), dict.fromkeys(rows, 15), 13):
            with self.subTest(design=no_design), self.assertRaises(ValueError):
                double._validate(rows, no_design)
        text = next(iter(rows))
        with self.assertRaises(ValueError):
            double._validate({**rows, text: ("甲（", "乙）")}, sizes)


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest("Pass --source and --wheel for native and CFF verification")
        cls.source = SOURCE.read_bytes()
        if sha256(cls.source).hexdigest() != serif.SOURCE_SHA256:
            raise ValueError("Unexpected upstream typeface bytes")
        cls.control = CONTROL.read_bytes() if CONTROL else a5.subset(cls.source)
        cls.rt = SimpleNamespace(p=SimpleNamespace(GAME=GAME or proof.ctx.p.GAME))

    def test_mixed_titles_and_direct_witness(self):
        rows, plans = fixture(SAMPLES)
        compound = next(text for text in rows if plans[text][0] == 13)
        alias = " " + compound
        plans[alias] = (*plans[compound][:2], alias)
        plain = "拉姆克旅"
        plans[plain] = (22, False, plain)
        offsets = {compound: -45, alias: -45, plain: -546}
        final, state, aliases = a5.build(self.control, plans, rows, offsets)
        checked = a5.audit(final, rows, aliases, plans)
        self.assertEqual(set(checked), rows.keys())
        self.assertEqual(len(aliases), len(SAMPLES))
        self.assertEqual(len(state.glyph_order) - 63035, len(SAMPLES)+1)
        self.assertFalse(state.variants)
        with serif._open(final) as font:
            self.assertEqual(font["name"].getDebugName(6), a5.POSTSCRIPT)
            self.assertEqual(font["name"].getDebugName(5), "Version 0.5")
        results = proof.check_pixels(self.rt, self.source, self.control, final,
                                     dict(enumerate(rows)), plans, state, offsets)
        for px in (22, 33, 44):
            self.assertEqual(results[str(px)]["direct_reference_equal"], len(plans))
            self.assertGreater(results[str(px)]["equivalent_runs"], 0)

    def test_archived_alpha4_outline_compatibility(self):
        release = HERE.parents[2] / "release" / "d1-alpha4"
        with ZipFile(release / "UoC2-ZH-D1-Alpha4.zip") as archive:
            font = archive.read("UoC2-ZH-D1-Alpha4/assets/fonts/UoC2D1Serif4-Bold.ttf")
        # A4 publishes 24 revised breaks on top of all 114 A3 compounds.
        lines = {}
        for table in ("d1-a3-lines.csv", "d1-a4-lines.csv"):
            with (HERE / table).open(encoding="utf8", newline="") as stream:
                for row in csv.DictReader(stream):
                    lines[row["n"]] = (row["first"], row["second"])
        self.assertEqual(len(lines), 114)
        rows, plans = fixture((14, pair) for pair in lines.values())
        with serif._open(font) as saved:
            aliases = dict(zip(sorted(rows), saved.getGlyphOrder()[-len(rows):], strict=True))
        self.assertEqual(a5.audit(font, rows, aliases, plans), double.audit(font, rows, aliases, descent=a4.DESCENT))

    def test_100_compounds_at_all_sizes(self):
        if not PRESSURE:
            self.skipTest("Pass --pressure to render 100 long compound titles")
        rows, plans = fixture(tuple(
            (14 - i % 4, (f"第{200+i}“里雅斯特”摩托化机动国土防御编组", "独立志愿装甲掷弹兵战斗群（部分兵力）"))
            for i in range(100)
        ))
        offsets = {text: (11 + i % 5)*5 for i, text in enumerate(rows)}
        start = perf_counter()
        final, state, aliases = a5.build(self.control, plans, rows, offsets)
        built = perf_counter()
        details = a5.audit(final, rows, aliases, plans)
        self.assertEqual(len(details), 100)
        self.assertEqual(len(state.glyph_order) - 63035, 101)
        with serif._open(final) as face:
            charstrings = face["CFF "].cff.topDictIndex[0].CharStrings
            longest = max(len(charstrings[g].bytecode) for g in aliases.values())
            self.assertGreater(longest, 4096)
            gsub = len(face.reader["GSUB"])
        report = proof.check_pixels(self.rt, self.source, self.control, final,
                                    dict(enumerate(rows)), plans, state, offsets)
        for px in (22, 33, 44):
            self.assertEqual(report[str(px)]["direct_reference_equal"], 100)
        print(f"100 compounds, longest Type 2 program {longest} bytes, GSUB {gsub} bytes, "
              f"build {built-start:.2f}s, contour and pixel audit {perf_counter()-built:.2f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--pressure", action="store_true")
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    SOURCE, CONTROL, GAME, PRESSURE = args.source, args.control, args.game, args.pressure
    unittest.main(argv=[sys.argv[0], *rest])
