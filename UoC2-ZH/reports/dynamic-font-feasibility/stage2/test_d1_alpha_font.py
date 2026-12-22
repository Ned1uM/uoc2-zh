"""Local Alpha 1 tests, with optional native SDL_ttf verification."""

import argparse
from contextlib import ExitStack
from io import BytesIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import d1_alpha_font as alpha

ARCHIVES = None


class ValidationTests(unittest.TestCase):
    def test_rejects_unplanned_equal_text_and_missing_characters(self):
        text = "第3装甲师"
        charset = {i: str(i) for i in range(0x5000, 0x5000 + 670)}
        charset.update({ord(ch): ch for ch in text + " "})
        face = type("Inventory", (), {"getBestCmap": lambda self: charset, "__contains__": lambda *args: False})()
        with self.assertRaisesRegex(RuntimeError, "same-text plan"):
            alpha.validate(face, {1: text}, {1: text}, {}, {})
        alpha.validate(face, {1: text}, {1: text}, {}, {text: ("extra18", [-40, 0, 0, 0, 0])})
        with self.assertRaisesRegex(RuntimeError, "unmapped"):
            alpha.validate(face, {1: text}, {1: "第3🀀"}, {}, {})


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if ARCHIVES is None:
            raise unittest.SkipTest("Pass --archives to use the pinned SDL_ttf and local ZIPs")
        import d1_initial as initial
        import d1_population as population
        import d1_refine as refine
        import d1_replay as replay
        import d1_upright as upright

        titles, _ = population.population()
        cls.titles = {title.n: title.text for title in titles}
        cls.shorts = {13242: "第3装甲师战斗群（主力）", 11612: "第1警卫旗队装甲师",
                      13257: cls.titles[13257], 15938: "A军级集群"}
        tiers = {13242: "extra18", 11612: "extra20", 13257: "extra18tight", 15938: "extra18"}
        deltas = [0] * len(cls.shorts[13257])
        deltas[cls.shorts[13257].index("T”")] = 45
        plans = {cls.shorts[13257]: ("extra18tight", deltas)}
        src = upright.load_sources(ARCHIVES)
        cls.base = replay.expanded_base(src, cls.titles)
        cls.alpha = alpha.build(cls.base, cls.titles, cls.shorts, tiers=tiers, plans=plans)
        cls.untouched = alpha.build(cls.base, cls.titles, {})
        normal = {text: tiers[n] for n, text in cls.shorts.items()}
        normal[cls.shorts[13257]] = "extra18tightrefined"
        keep = {cls.shorts[15938]: "extra18"}
        cls.witness = refine.build_refined(cls.base, normal, plans,
                                          build_base=lambda base, standard:
                                          initial.build_base(base, standard, {}, keep))

    def test_metadata_and_character_bindings(self):
        from fontTools.ttLib import TTFont

        with TTFont(BytesIO(self.base)) as base, TTFont(BytesIO(self.alpha)) as actual:
            self.assertEqual(base.reader["cmap"], actual.reader["cmap"])
            self.assertEqual(base.reader["GPOS"], actual.reader["GPOS"])
            labels = actual["name"]
            self.assertEqual([labels.getDebugName(i) for i in (1, 2, 4, 6, 16, 17)],
                             ["UoC2D1Alpha", "Bold", "UoC2D1Alpha Bold", "UoC2D1Alpha-Bold",
                              "UoC2D1Alpha", "Bold"])
            self.assertEqual(actual["OS/2"].usWeightClass, 700)
            for code in (0, 13, 14):
                self.assertTrue(base["name"].getDebugName(code))
                self.assertEqual(base["name"].getDebugName(code), labels.getDebugName(code))
            self.assertNotIn("alphaTitleBlank", actual.getBestCmap().values())
            self.assertEqual(actual["hmtx"].metrics["alphaTitleBlank"], (0, 0))

    def test_native_pixels_of_exact_titles_and_boundaries(self):
        import d1_context as ctx
        import d1_replay as replay

        controls = [self.titles[n] for n in (10375, 10798, 11018, 11929, 15939, 14796)]
        controls += list(replay.fallback_words()[0])
        for n, short in self.shorts.items():
            original = self.titles[n]
            controls.extend((f"A{original}", f"{original}A", original * 2, original + " ",
                             "  " + original, original[:-1], original[1:],
                             "\U0010FFFF" + original, original + "\U0010FFFF"))
            if n != 15938:
                controls.append(" " + original)

        sdl, ttf = ctx.bind_game(ctx.p.GAME)
        self.assertEqual(ttf.TTF_Init(), 0)
        draw = ctx.renderer(sdl, ttf)
        try:
            for px in (22, 33):
                with ExitStack() as stack:
                    render, untouched, witness = [stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                                                   for blob in (self.alpha, self.untouched, self.witness)]
                    for n, short in self.shorts.items():
                        original = self.titles[n]
                        self.assertEqual(draw(render, original), draw(witness, short), (n, px))
                        if n == 15938:
                            self.assertEqual(draw(render, " " + original), draw(witness, " " + short), (n, px))
                    for text in controls:
                        self.assertEqual(draw(render, text), draw(untouched, text), (text, px))
        finally:
            ttf.TTF_Quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--archives", type=Path)
    opts, rest = parser.parse_known_args()
    if opts.wheel:
        sys.path.insert(0, str(opts.wheel.resolve()))
    ARCHIVES = opts.archives
    unittest.main(argv=[sys.argv[0], *rest])
