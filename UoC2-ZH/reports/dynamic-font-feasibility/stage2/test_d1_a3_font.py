"""Verify Alpha 3 repertoire, native preservation and the larger rule budget."""

import argparse
from contextlib import ExitStack
import ctypes as ct
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter
import unittest

import d1_a3_font as a3


SOURCE = None
CONTROL = None
GAME = None
SIZES = (22, 33, 44)
PRESSURE_TARGETS = 2000


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest("Pass --source and --wheel for the pinned upstream font")
        import d1_context as ctx

        cls.ctx = ctx
        cls.source = SOURCE.read_bytes()
        if sha256(cls.source).hexdigest() != a3.serif.SOURCE_SHA256:
            raise RuntimeError("Unexpected upstream Noto Serif version")
        cls.control = CONTROL.read_bytes() if CONTROL else a3.subset(cls.source)
        cls.sdl, cls.ttf = ctx.bind_game(GAME or ctx.p.GAME)
        if cls.ttf.TTF_Init() != 0:
            raise RuntimeError("SDL_ttf initialization failed")

    @classmethod
    def tearDownClass(cls):
        cls.ttf.TTF_Quit()

    def test_repertoire_metrics_and_provenance(self):
        with a3.serif._open(self.source) as original, a3.serif._open(self.control) as subset:
            mapped = original.getBestCmap()
            cmap = a3.serif._cmap_signature(original)
            self.assertEqual(len(mapped), 43029)
            self.assertEqual(sum(len(rows) for _, _, fmt, _, values in cmap if fmt == 14
                                 for rows in values.values()), 9)
            self.assertEqual(cmap, a3.serif._cmap_signature(subset))
            self.assertEqual(subset["maxp"].numGlyphs, 63035)
            self.assertEqual(subset["CFF "].cff.fontNames, [a3.POSTSCRIPT])
            top = subset["CFF "].cff.topDictIndex[0]
            self.assertEqual((top.FamilyName, top.version), (a3.FAMILY, a3.VERSION))
            self.assertEqual(subset["name"].getDebugName(6), a3.POSTSCRIPT)
            self.assertEqual(subset["name"].getDebugName(5), "Version 0.3")
            self.assertIn("D1 Alpha 3", subset["name"].getDebugName(10))
            for i in (0, 13, 14):
                self.assertEqual(original["name"].getDebugName(i), subset["name"].getDebugName(i))
            metric_glyphs = set(mapped.values())
            metric_glyphs.update(g for _, _, fmt, _, values in cmap if fmt == 14
                                 for rows in values.values() for _, g in rows if g is not None)
            for tag in ("hmtx", "vmtx"):
                self.assertEqual({g: original[tag].metrics[g] for g in metric_glyphs},
                                 {g: subset[tag].metrics[g] for g in metric_glyphs})
            regional = a3._unmapped_regionals(original)
            retained = set(subset.getGlyphOrder())
            self.assertEqual({i: len(g) for i, g in regional.items()}, {37: 493, 38: 394})
            self.assertTrue(retained.isdisjoint(set.union(*regional.values())))

    def test_all_direct_glyphs_at_supported_sizes(self):
        from d1_candidates import Surface

        i, p, u = ct.c_int, ct.c_void_p, ct.c_uint32
        glyph = self.ctx.bind(self.ttf, "TTF_GlyphMetrics32", i, p, u, *([ct.POINTER(i)] * 5))
        present = self.ctx.bind(self.ttf, "TTF_GlyphIsProvided32", i, p, u)
        raster = self.ctx.bind(self.ttf, "TTF_RenderGlyph32_Shaded", ct.POINTER(Surface), p, u, u, u)
        free = self.ctx.bind(self.sdl, "SDL_FreeSurface", None, ct.POINTER(Surface))
        draw = self.ctx.renderer(self.sdl, self.ttf)
        slots = [i() for _ in range(5)]
        pointers = [ct.byref(slot) for slot in slots]

        def snapshot(handle, cp):
            self.assertEqual(glyph(handle, cp, *pointers), 0, f"U+{cp:04X}")
            metrics = tuple(slot.value for slot in slots)
            surface = raster(handle, cp, 0xffffffff, 0xff000000)
            if not surface:
                return metrics, None
            try:
                view = surface.contents
                pixels = b"".join(ct.string_at(view.pixels + y*view.pitch, view.w) for y in range(view.h))
                return metrics, (view.w, view.h, pixels)
            finally:
                free(surface)

        with a3.serif._open(self.source) as original:
            cps = sorted(original.getBestCmap())
            variation_sequences = [chr(cp) + chr(selector) for table in original["cmap"].tables
                                   if table.format == 14 for selector, rows in table.uvsDict.items()
                                   for cp, _ in rows]
        for px in SIZES:
            with self.subTest(px=px), ExitStack() as stack:
                base, control = [stack.enter_context(self.ctx.font_handle(self.sdl, self.ttf, blob, px))
                                 for blob in (self.source, self.control)]
                contextual = []
                for cp in cps:
                    self.assertTrue(present(base, cp) and present(control, cp), f"U+{cp:04X}")
                    expected = snapshot(base, cp)
                    self.assertEqual(snapshot(control, cp), expected, f"U+{cp:04X}")
                    if expected[1] is None:
                        contextual.append(f"U+{cp:04X}")
                        text = "A" + chr(cp) + "A"
                        self.assertEqual(draw(control, text), draw(base, text), f"U+{cp:04X}")
                for text in variation_sequences:
                    self.assertEqual(draw(control, text), draw(base, text), repr(text))
                print(f"{px}px: {len(cps)} glyph metrics; {len(cps)-len(contextual)} direct pixel pairs; "
                      f"{len(contextual)} contextual pixel pairs {', '.join(contextual)}; "
                      f"{len(variation_sequences)} variation sequences", flush=True)

    def test_native_roster_and_rule_capacity(self):
        from d1_population import population
        from d1_serif_fit import uniform

        titles, _ = population(GAME)
        texts = sorted((t.text for t in titles), key=lambda text: sha256(text.encode()).digest())
        plans = {text: (14 + i % 8, bool(i % 3), text) for i, text in enumerate(texts[:PRESSURE_TARGETS])}
        start = perf_counter()
        state = a3.expand(self.control, [plans])
        expanded = perf_counter()
        blob = a3.compile_plans(state, plans)
        compiled = perf_counter()
        self.assertGreater(len(state.variants), 1613)
        self.assertLessEqual(len(state.variants), a3.CAPACITY)
        target = next(text for text in plans if "“" in text and " " not in text and plans[text][1])
        size, half, _ = plans[target]
        witness = uniform(self.control, target, size, half, postscript=a3.POSTSCRIPT)
        draw = self.ctx.renderer(self.sdl, self.ttf)
        for px in SIZES:
            with self.subTest(px=px), ExitStack() as stack:
                original, control, expanded_face, reference = [
                    stack.enter_context(self.ctx.font_handle(self.sdl, self.ttf, data, px))
                    for data in (self.source, self.control, blob, witness)]
                for text in texts:
                    baseline = self.ctx.measured(self.ttf, draw, control, text)
                    self.assertEqual(self.ctx.measured(self.ttf, draw, original, text), baseline, text)
                    found = draw(expanded_face, text)
                    if text in plans:
                        self.assertLess(len(found[0]), len(baseline[0]), text)
                    else:
                        self.assertEqual(found, baseline, text)
                self.assertEqual(draw(expanded_face, target), draw(reference, target))
                for text in ("联" + target, target + "A", "  " + target, target * 2,
                             target[:-1], "\U0010FFFF" + target):
                    self.assertNotIn(text, plans)
                    self.assertEqual(draw(expanded_face, text), draw(control, text), text)
        print(f"{len(texts)} title comparisons per size, {len(plans)} rules, {len(state.variants)} variants, "
              f"expand {expanded-start:.2f}s, compile {compiled-expanded:.2f}s", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--control", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--game", type=Path)
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    SOURCE, CONTROL, GAME = args.source, args.control, args.game
    unittest.main(argv=[sys.argv[0], *rest])
