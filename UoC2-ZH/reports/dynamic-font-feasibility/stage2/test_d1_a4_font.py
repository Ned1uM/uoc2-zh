"""Verify Alpha 4 offsets, the expanded drawing area, and exact native matching."""

import argparse
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter
from types import SimpleNamespace
import unittest

import d1_a4_font as a4
import d1_a4_proof as proof


SOURCE = None
CONTROL = None
GAME = None
PRESSURE = False
SIZES = (22, 33, 44)
SHORT = "拉姆克旅"
NESTED = "A" + SHORT
REFERENCE = "德国非洲军战斗群"
MIXED = "第21“斯滕霍夫”装甲师"
REPAIRED = "第131“半人马”装甲师（缺编）"
REPAIRED_DISPLAY = "第131“半人马”装甲师"
COMPOUND = "第17步兵师"
COMPOUND_LINES = ("第17", "步兵师")
PLANS = {SHORT: (22, False, SHORT), NESTED: (22, False, NESTED), MIXED: (17, True, MIXED),
         REPAIRED: (16, True, REPAIRED_DISPLAY), COMPOUND: (14, False, COMPOUND),
         " " + COMPOUND: (14, False, " " + COMPOUND)}
OFFSETS = {SHORT: -546, NESTED: -319, MIXED: -120, COMPOUND: 55, " " + COMPOUND: 55}


class ValidationTests(unittest.TestCase):
    def test_metrics_are_idempotent(self):
        face = {"hhea": SimpleNamespace(ascent=1151, descent=-286, lineGap=0),
                "OS/2": SimpleNamespace(usWinAscent=1151, usWinDescent=286, sTypoDescender=-120)}
        a4.set_metrics(face)
        a4.set_metrics(face)
        self.assertEqual(vars(face["hhea"]), dict(ascent=1151, descent=-1080, lineGap=0))
        self.assertEqual(vars(face["OS/2"]), dict(usWinAscent=1151, usWinDescent=1080, sTypoDescender=-120))

    def test_rejects_ambiguous_positioning_and_invalid_offset(self):
        plans = {"原": (16, False, "原"), "另": (16, False, "另")}
        after = ("alias",)
        state = SimpleNamespace(rules={('原', plans['原']): (("base",), after),
                                       ('另', plans['另']): (("other",), after)})
        with self.assertRaisesRegex(ValueError, "Conflicting YPlacement"):
            a4._positioned_sequences(state, plans, {"原": 45}, {"base", "other"})
        with self.assertRaisesRegex(ValueError, "no exact title plan"):
            a4._positioned_sequences(state, plans, {"未知": 55}, {"base", "other"})
        with self.assertRaisesRegex(ValueError, "Invalid YPlacement"):
            a4._positioned_sequences(state, plans, {"原": True}, {"base", "other"})
        with self.assertRaisesRegex(ValueError, "ordinary mapped text"):
            a4._positioned_sequences(state, plans, {"原": 45, "另": 45}, {"base", "other", "alias"})


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest("Pass --source and --wheel for the pinned upstream font")
        cls.source = SOURCE.read_bytes()
        if sha256(cls.source).hexdigest() != a4.serif.SOURCE_SHA256:
            raise RuntimeError("Unexpected upstream Noto Serif version")
        cls.control = CONTROL.read_bytes() if CONTROL else a4.subset(cls.source)
        cls.rt = SimpleNamespace(p=SimpleNamespace(GAME=GAME or proof.ctx.p.GAME))

    def test_pure_gpos_preserves_cids_and_source_substitution(self):
        plans = {text: (22, False, text) for text in (SHORT, NESTED)}
        final, state, aliases = a4.build(self.control, plans, {}, {SHORT: -546, NESTED: -319})
        self.assertFalse(state.variants or state.blank or aliases)
        with a4.serif._open(self.control) as base, a4.serif._open(final) as actual:
            self.assertEqual(base.reader["GSUB"], actual.reader["GSUB"])
            self.assertEqual(base.reader["CFF "], actual.reader["CFF "])
            self.assertEqual(base["maxp"].numGlyphs, actual["maxp"].numGlyphs)
            self.assertEqual(actual["name"].getDebugName(6), a4.POSTSCRIPT)
            self.assertEqual(actual["name"].getDebugName(5), "Version 0.4")
            self.assertIn("Alpha 4", actual["name"].getDebugName(10))
            self.assertEqual((actual["hhea"].descent, actual["OS/2"].usWinDescent), (-1080, 1080))
        results = proof.check_pixels(self.rt, self.source, self.control, final, {1: SHORT, 2: REFERENCE},
                                     plans, state, {SHORT: -546, NESTED: -319})
        for size in SIZES:
            self.assertEqual(results[str(size)]["direct_reference_equal"], 2)
            self.assertEqual(results[str(size)]["untouched"], 1)

    def test_mixed_halt_shortening_compound_and_automatic_space(self):
        final, state, aliases = a4.build(self.control, PLANS, {COMPOUND: COMPOUND_LINES}, OFFSETS)
        self.assertIsNotNone(state.blank)
        self.assertEqual(set(aliases), {COMPOUND})
        self.assertTrue(state.positioning)
        results = proof.check_pixels(self.rt, self.source, self.control, final, {1: SHORT, 2: REFERENCE},
                                     PLANS, state, OFFSETS, generated=(MIXED,))
        for size in SIZES:
            self.assertEqual(results[str(size)]["direct_reference_equal"], len(PLANS))
            self.assertGreaterEqual(results[str(size)]["equivalent_runs"], 1)

    def test_compound_only_allocates_padding(self):
        plans = {text: PLANS[text] for text in (COMPOUND, " " + COMPOUND)}
        _, state, aliases = a4.build(self.control, plans, {COMPOUND: COMPOUND_LINES}, {COMPOUND: 55})
        self.assertIsNotNone(state.blank)
        self.assertEqual(state.rules[COMPOUND, plans[COMPOUND]][1],
                         (aliases[COMPOUND],) + (state.blank,)*(len(COMPOUND)-1))

    def test_roster_pressure(self):
        if not PRESSURE:
            self.skipTest("Pass --pressure to test 2,000 real roster strings and 18 offsets")
        from d1_population import population

        subjects, _ = population(GAME)
        order = sorted(subjects, key=lambda title: sha256(title.text.encode()).digest())[:2000]
        plans = {row.text: (22, False, row.text) for row in order}
        totals = {row.text: -(90+i%18*25) for i, row in enumerate(order)}
        start = perf_counter()
        final, state, _ = a4.build(self.control, plans, {}, totals)
        built = perf_counter()
        self.assertFalse(state.variants)
        results = proof.check_pixels(self.rt, self.source, self.control, final,
                                     {row.n: row.text for row in subjects}, plans, state, totals)
        for size in SIZES:
            self.assertEqual(results[str(size)]["direct_reference_equal"], len(plans))
            self.assertEqual(results[str(size)]["y_groups"], 18)
        print(f"{len(plans)} exact GPOS rules, build {built-start:.2f}s, proof {perf_counter()-built:.2f}s",
              flush=True)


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
