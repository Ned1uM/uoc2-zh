"""Check shortened display, exact boundaries and optional real-roster GSUB load."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter
import unittest

import d1_serif_roster_font as roster


SOURCE = None
GAME = None
COUNT = 0
SHORT_TITLE = "第21“斯滕霍夫”装甲师"
DISPLAY = "第21装甲师"
TARGET = "第131“半人马”装甲师（缺编）"
PLANS = {
    SHORT_TITLE: (22, False, DISPLAY),
    TARGET: (16, True, TARGET),
    "A" + TARGET: (18, False, "A" + TARGET),
    " " + TARGET: (16, True, " " + TARGET),
}


class ValidationTests(unittest.TestCase):
    def test_rejects_controls_prefix_changes_and_longer_display(self):
        cmap = {ord(ch): ch for ch in " 甲乙丙\x7f\u200d"}
        self.assertEqual(roster._plan("甲乙", (14, False, "丙"), cmap), (("甲", "乙"), ("丙",)))
        for text, spelling in (("甲\x7f乙", "甲乙"), ("甲乙", "甲\u200d"), ("甲乙", "甲乙丙"),
                               (" 甲乙", "甲乙"), ("甲乙", " 甲乙"), ("甲乙", "甲丁")):
            with self.subTest(text=text, spelling=spelling), self.assertRaises(ValueError):
                roster._plan(text, (18, False, spelling), cmap)

    def test_rejects_conflicting_glyph_sequence(self):
        plan = (17, False, "甲")
        original = ("cid00010",)
        rules = {("甲", plan): (original, ("cid00012",)), ("乙", plan): (original, ("cid00013",))}
        state = roster.Expanded(b"", b"", (), {}, rules, {}, None)
        with self.assertRaisesRegex(ValueError, "Conflicting cmap sequences"):
            roster.compile_plans(state, {"甲": plan, "乙": plan})


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest("Pass --source and --wheel to verify the original CID CFF")
        import d1_context as ctx

        cls.ctx = ctx
        cls.source = SOURCE.read_bytes()
        start = perf_counter()
        cls.control = roster.subset(cls.source)
        print(f"A/B control in {perf_counter()-start:.2f}s", flush=True)
        cls.sdl, cls.ttf = ctx.bind_game(GAME or ctx.p.GAME)
        if cls.ttf.TTF_Init() != 0:
            raise RuntimeError("SDL_ttf initialization failed")

    @classmethod
    def tearDownClass(cls):
        cls.ttf.TTF_Quit()

    def test_exact_and_shortened_display(self):
        from fontTools.pens.boundsPen import BoundsPen

        state = roster.expand(self.control, [PLANS])
        mixed = roster.compile_plans(state, PLANS)
        self.assertIsNotNone(state.blank)
        before, after = state.rules[SHORT_TITLE, PLANS[SHORT_TITLE]]
        self.assertEqual(len(before), len(after))
        self.assertEqual(after[len(DISPLAY):], (state.blank,) * (len(SHORT_TITLE) - len(DISPLAY)))
        with roster._open(mixed) as font:
            self.assertEqual(font["hmtx"][state.blank], (0, 0))
            blank = font["CFF "].cff.topDictIndex[0].CharStrings[state.blank]
            bounds = BoundsPen(None)
            blank.draw(bounds)
            self.assertEqual(blank.width, 0)
            self.assertIsNone(bounds.bounds)
            self.assertNotIn(state.blank, font.getBestCmap().values())
        draw = self.ctx.renderer(self.sdl, self.ttf)
        ordinary = self.ctx.font_handle
        for px in (22, 33):
            with self.subTest(px=px), ExitStack() as stack:
                base, cand = [stack.enter_context(ordinary(self.sdl, self.ttf, blob, px))
                              for blob in (self.control, mixed)]
                self.assertEqual(draw(cand, SHORT_TITLE), draw(base, DISPLAY))
                for text in PLANS:
                    self.assertLess(len(draw(cand, text)[0]), len(draw(base, text)[0]), text)
                self.assertEqual(draw(cand, "\u00a0" + TARGET), draw(cand, " " + TARGET))
                for text in ("  " + TARGET, "AA" + TARGET, TARGET + "A", "联" + TARGET,
                             TARGET + " ", TARGET * 2, TARGET[:7], "\U0010FFFF" + TARGET,
                             TARGET + "\U0010FFFF", "\u200d" + TARGET, TARGET + "\ufe0f"):
                    self.assertEqual(draw(cand, text), draw(base, text), repr(text))

    def test_roster_pressure(self):
        if not COUNT:
            self.skipTest("Pass --count to compile thousands of genuine titles")
        from d1_population import population

        titles, _ = population(GAME)
        order = sorted(titles, key=lambda title: sha256(title.text.encode()).digest())[:COUNT]
        tiers = (14, 16, 18, 20, 21) if COUNT <= 2000 else (17, 20)
        plans = {title.text: (tiers[i % len(tiers)], bool(i % 3), title.text) for i, title in enumerate(order)}
        start = perf_counter()
        state = roster.expand(self.control, [plans])
        expanded = perf_counter()
        font = roster.compile_plans(state, plans)
        compiled = perf_counter()
        with roster._open(font) as candidate, roster._open(self.control) as control:
            gsub_size = len(candidate.reader["GSUB"])
            self.assertEqual(len(candidate.getBestCmap()), 43029)
            self.assertEqual(roster.serif._cmap_signature(candidate), roster.serif._cmap_signature(control))
            self.assertLessEqual(candidate["maxp"].numGlyphs, 65535)
        print(f"{COUNT} titles, {len(state.variants)} variants, "
              f"{len(state.glyph_order)} glyphs, {gsub_size} GSUB bytes, "
              f"expand {expanded-start:.2f}s, compile {compiled-expanded:.2f}s", flush=True)

        draw = self.ctx.renderer(self.sdl, self.ttf)
        unchanged = sorted({t.text for t in titles}.difference(plans))
        for px in (22, 33):
            with self.subTest(px=px), ExitStack() as stack:
                base, cand = [stack.enter_context(self.ctx.font_handle(self.sdl, self.ttf, blob, px))
                              for blob in (self.control, font)]
                for title in order:
                    self.assertLess(len(draw(cand, title.text)[0]), len(draw(base, title.text)[0]), title.text)
                for title in unchanged:
                    self.assertEqual(draw(cand, title), draw(base, title), title)
        print(f"Native pressure replay {perf_counter()-compiled:.2f}s", flush=True)

    def test_rejects_pressure_above_cid_budget(self):
        with roster._open(self.control) as font:
            chars = {glyph: chr(cp) for cp, glyph in sorted(font.getBestCmap().items())
                     if 0x4e00 <= cp < 0xa000 and glyph != ".notdef"}
        title = "".join(list(chars.values())[:1700])
        with self.assertRaisesRegex(ValueError, "Need 1700 variant glyphs but the full subset has 1613 CID slots"):
            roster.expand(self.control, [{title: (20, False, title)}])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--game", type=Path)
    parser.add_argument("--count", type=int, choices=range(1, 5393), metavar="1..5392")
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    SOURCE, GAME, COUNT = args.source, args.game, args.count or 0
    unittest.main(argv=[sys.argv[0], *rest])
