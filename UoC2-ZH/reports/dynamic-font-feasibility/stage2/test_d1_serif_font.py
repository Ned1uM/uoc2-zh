"""Check D1 Alpha 2 CID data and optionally replay it with the pinned SDL_ttf."""

import argparse
from contextlib import ExitStack
from pathlib import Path
import sys
import unittest

import d1_serif_font as serif


SOURCE = None
GAME = None
SHORT = "拉姆克旅"
MEDIUM = "德国非洲军战斗群"
SCHUTTE = "第21“舒特”装甲师"
STENHOFF = "第21“斯滕霍夫”装甲师"
CENTAUR = "第131“半人马”装甲师（缺编）"
PLANS = {STENHOFF: (22, True), CENTAUR: (16, True)}
STENHOFF_FULL = {STENHOFF: (19, False)}
BOUNDARY = {CENTAUR: (16, True), "A" + CENTAUR: (14, False), " " + CENTAUR: (16, True)}


class PlanTests(unittest.TestCase):
    def test_validate_text_and_design(self):
        cmap = {ord(ch): ch for ch in " A甲"}
        self.assertEqual(serif._plan(" A甲", (14, True), cmap), (" ", "A", "甲"))
        for text, plan in [("", (18, False)), ("A\0甲", (18, False)), ("A乙", (18, False)),
                           ("A甲", (13, True)), ("A甲", (23, True)), ("A甲", (22, 1))]:
            with self.subTest(text=text, plan=plan), self.assertRaises(ValueError):
                serif._plan(text, plan, cmap)

    def test_rejects_glyph_sequence_conflict(self):
        before = ("cid00001",)
        rules = {("a", (22, False)): (before, before), ("b", (16, False)): (before, ("cid00002",))}
        state = serif.Expanded(b"", b"", (), {}, rules, {})
        with self.assertRaisesRegex(ValueError, "Identical cmap sequences"):
            serif.compile_plans(state, {"a": (22, False), "b": (16, False)})


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest("Pass --source and --wheel to verify the original CID CFF and its variants")
        cls.source = SOURCE.read_bytes()
        cls.control = serif.subset(cls.source)
        cls.expanded = serif.expand(cls.control, (PLANS, STENHOFF_FULL, BOUNDARY))
        cls.mixed = serif.compile_plans(cls.expanded, PLANS)
        cls.other = serif.compile_plans(cls.expanded, STENHOFF_FULL)
        cls.boundary = serif.compile_plans(cls.expanded, BOUNDARY)

    def test_preserve_unicode_and_layout(self):
        with serif._open(self.source) as original, serif._open(self.control) as control, \
                serif._open(self.mixed) as mixed:
            self.assertEqual(serif._cmap_signature(original), serif._cmap_signature(control))
            self.assertEqual(control.getBestCmap(), mixed.getBestCmap())
            self.assertEqual(len(control.getBestCmap()), serif.CODEPOINTS)
            self.assertEqual(control["name"].getDebugName(6), serif.POSTSCRIPT)
            for name_id in (0, 13, 14):
                self.assertEqual(original["name"].getDebugName(name_id), mixed["name"].getDebugName(name_id))
            self.assertEqual(mixed.getGlyphOrder()[:len(control.getGlyphOrder())], control.getGlyphOrder())
            for tag in ("GSUB", "GPOS"):
                def features(font):
                    return [(r.FeatureTag, r.Feature.LookupListIndex) for r in font[tag].table.FeatureList.FeatureRecord]

                def scripts(font):
                    table = font[tag].table
                    records = table.FeatureList.FeatureRecord
                    result = {}
                    for script in table.ScriptList.ScriptRecord:
                        languages = [(rec.LangSysTag, rec.LangSys) for rec in script.Script.LangSysRecord]
                        if script.Script.DefaultLangSys is not None:
                            languages.append(("dflt", script.Script.DefaultLangSys))
                        for lang_tag, lang in languages:
                            required = lang.ReqFeatureIndex
                            result[script.ScriptTag, lang_tag] = (
                                tuple(records[index].FeatureTag for index in lang.FeatureIndex),
                                records[required].FeatureTag if required != 0xFFFF else None)
                    return result

                # FontTools coalesces identical features and language systems.
                # An omitted language system resolves to the script default.
                controls = scripts(control)
                for (script, language), expected in scripts(original).items():
                    with self.subTest(tag=tag, script=script, language=language):
                        self.assertEqual(controls.get((script, language), controls.get((script, "dflt"))), expected)
                for (old_tag, old_indexes), (tag, indexes) in zip(features(control), features(mixed), strict=True):
                    self.assertEqual(tag, old_tag)
                    self.assertEqual(indexes[:len(old_indexes)], old_indexes)
            self.assertEqual(mixed["CFF "].cff.topDictIndex[0].charset, mixed.getGlyphOrder())

    def test_variants_keep_hints_at_22_and_use_cff_width_operands(self):
        from fontTools.misc.roundTools import otRound
        from fontTools.pens.boundsPen import BoundsPen

        with serif._open(self.mixed) as font:
            top = font["CFF "].cff.topDictIndex[0]
            amounts = self.expanded.positioning
            cmap = font.getBestCmap()
            self.assertEqual(amounts[self.expanded.variants[cmap[ord("“")], 22, True]], (-500, -500))
            self.assertEqual(amounts[self.expanded.variants[cmap[ord("”")], 16, True]], (0, -364))
            for (base, size, half), alias in self.expanded.variants.items():
                with self.subTest(base=base, size=size, half=half):
                    glyph = top.CharStrings[alias]
                    original = top.CharStrings[base]
                    self.assertEqual(top.FDSelect[font.getGlyphID(base)], top.FDSelect[font.getGlyphID(alias)])
                    if size == 22:
                        self.assertEqual(glyph.bytecode, original.bytecode)
                    glyph.draw(BoundsPen(None))
                    advance = otRound(font["hmtx"][base][0] * size / serif.BASE_SIZE)
                    self.assertEqual(glyph.width, advance)
                    self.assertEqual(font["hmtx"][alias][0], advance)
                    self.assertNotIn(alias, cmap.values())

    def test_native_exact_runs_and_controls(self):
        import d1_context as ctx

        sdl, ttf = ctx.bind_game(GAME or ctx.p.GAME)
        self.assertEqual(ttf.TTF_Init(), 0)
        draw = ctx.renderer(sdl, ttf)
        try:
            for px in (22, 33):
                with self.subTest(px=px), ExitStack() as stack:
                    raw, base, mixed, other, boundary, witness = [
                        stack.enter_context(ctx.font_handle(sdl, ttf, blob, px)) for blob in (
                            self.source, self.control, self.mixed, self.other, self.boundary,
                            self.expanded.outlines)]

                    def raster(handle, text):
                        return ctx.measured(ttf, draw, handle, text)

                    for text in (SHORT, MEDIUM, SCHUTTE):
                        self.assertEqual(raster(raw, text), raster(base, text))
                        self.assertEqual(raster(base, text), raster(witness, text))
                        self.assertEqual(raster(base, text), raster(mixed, text))
                        self.assertEqual(raster(base, text), raster(other, text))
                    for text in PLANS:
                        self.assertLess(len(raster(mixed, text)[0]), len(raster(base, text)[0]))
                        for control in ("联" + text, text + "师", "A" + text, text + "A", " " + text,
                                        text + " ", "  " + text, text[:-1], text[1:], text * 2,
                                        "\U0010FFFF" + text, text + "\U0010FFFF", "\u200d" + text,
                                        text + "\uFE0F", text + "\u200b", "\u05d0" + text,
                                        text + "\u0627", "\U0001F600" + text):
                            self.assertEqual(raster(base, control), raster(mixed, control), repr(control))
                    self.assertLess(len(raster(other, STENHOFF)[0]), len(raster(base, STENHOFF)[0]))
                    self.assertNotEqual(raster(other, STENHOFF), raster(mixed, STENHOFF))
                    for positive in BOUNDARY:
                        self.assertLess(len(raster(boundary, positive)[0]), len(raster(base, positive)[0]))
                    self.assertEqual(raster(boundary, "\u00a0" + CENTAUR), raster(boundary, " " + CENTAUR))
                    for control in ("  " + CENTAUR, "AA" + CENTAUR, "A" + CENTAUR + "A"):
                        self.assertEqual(raster(base, control), raster(boundary, control), repr(control))
                    self.assertEqual(raster(base, SHORT), raster(mixed, SHORT))
        finally:
            ttf.TTF_Quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--game", type=Path)
    options, remaining = parser.parse_known_args()
    if options.wheel:
        sys.path.insert(0, str(options.wheel.resolve()))
    SOURCE, GAME = options.source, options.game
    unittest.main(argv=[sys.argv[0], *remaining])
