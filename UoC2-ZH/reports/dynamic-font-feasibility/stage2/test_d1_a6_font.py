"""Check Alpha 6's guarded XAdvance and its composition with the existing layout."""

import argparse
from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import d1_a4_proof as proof
import d1_a6_font as a6
import d1_serif_font as serif


SOURCE = CONTROL = GAME = None
EMPIRE = '党卫军第2“帝国”装甲师'
SKULL = '党卫军第3“骷髅”装甲师'
PREFIX = ' ' + SKULL
SAME_TIER = '党卫军第9“霍亨施陶芬”装甲师'
PAIR = '第17国民掷弹兵师'
PLANS = {text: (17, True, text) for text in (EMPIRE, SKULL, PREFIX, SAME_TIER)} | {PAIR: (14, False, PAIR)}
LINES = {PAIR: ('第17', '国民掷弹兵师')}
OFFSETS = {text: -319 for text in PLANS} | {PAIR: 55}
TRACKING = {EMPIRE: 10, SKULL: 10}


class Validation(unittest.TestCase):
    def test_last_glyph_and_padding_are_excluded_by_position(self):
        title, alias = '甲乙甲', ' 甲乙甲'
        plans = {text: (17, False, text) for text in (title, alias)}
        normal, prefixed = ('a', 'b', 'a', 'blank'), ('space', 'a', 'b', 'a', 'blank')
        state = SimpleNamespace(blank='blank', rules={
            (title, plans[title]): (('u', 'v', 'u', 'u'), normal),
            (alias, plans[alias]): (('space', 'u', 'v', 'u', 'u'), prefixed),
        })
        self.assertEqual(a6._tracking_sequences(state, plans, {}, {title: 10}, {'space', 'u', 'v'}),
                         {normal: (10, (0, 1)), prefixed: (10, (1, 2))})

    def test_invalid_targets_and_conflicting_contexts(self):
        title, other = '甲乙', '甲丙'
        plans = {text: (17, False, text) for text in (title, other)}
        state = SimpleNamespace(blank=None, rules={
            (text, plans[text]): (('u', text[1]), ('a', 'b')) for text in plans
        })
        for tracking in ({title: True}, {title: 0}, {title: 32769}, {' 甲乙': 10}, {'甲丁': 10}):
            with self.subTest(tracking=tracking), self.assertRaises(ValueError):
                a6._tracking_sequences(state, plans, {}, tracking, {'u'})
        with self.assertRaisesRegex(ValueError, 'single-line title'):
            a6._tracking_sequences(state, plans, {title: ('甲', '乙')}, {title: 10}, {'u'})
        with self.assertRaisesRegex(ValueError, 'Conflicting tracking'):
            a6._tracking_sequences(state, plans, {}, {title: 10}, {'u'})
        with self.assertRaisesRegex(ValueError, 'ordinary mapped text'):
            a6._tracking_sequences(state, plans, {}, {title: 10, other: 10}, {'a', 'b', 'u'})


def direct_reference(state):
    """Map just the tracked output directly, then set uniform Y and X lookups."""
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue

    texts = (EMPIRE, SKULL, PREFIX)
    direct, words, outlines = proof._direct_base(state, {text: PLANS[text] for text in texts})
    glyphs = {g for row in outlines.values() for g in row}
    placed = proof._placed_reference(direct, state.glyph_order, glyphs, -319)
    covered = {g for text in texts for g in outlines[text][int(text.startswith(' ')):-1]}
    ends = {outlines[text][-1] for text in texts} | {outlines[PREFIX][0]}
    assert covered.isdisjoint(ends), 'This independent witness needs distinct ending and prefix glyphs'
    with serif._open(placed) as face:
        face.setGlyphOrder(list(state.glyph_order))
        value = buildValue({'XAdvance': -10})
        subtables = buildSinglePos({g: value for g in covered}, face.getReverseGlyphMap())
        table = face['GPOS'].table
        lookup = buildLookup(subtables, table='GPOS')
        serif._append_lookups(table, 'kern', [lookup], [len(table.LookupList.Lookup)])
        return serif._save(face), words


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if SOURCE is None:
            raise unittest.SkipTest('Pass --source and --wheel for the pinned control and native SDL_ttf')
        import d1_candidates as native

        stable = native.p.LOCAL / 'UoC2_ZH_Proofread-v1.5.1.disabled'
        redirect = patch.object(native.p, 'INSTALLED', stable)
        redirect.start()
        cls.addClassCleanup(redirect.stop)
        source = SOURCE.read_bytes()
        if sha256(source).hexdigest() != serif.SOURCE_SHA256:
            raise ValueError('Unexpected upstream font bytes')
        cls.control = CONTROL.read_bytes() if CONTROL else a6.subset(source)
        cls.baseline, _, _ = a6.build(cls.control, PLANS, LINES, OFFSETS)
        cls.actual, cls.state, cls.aliases = a6.build(cls.control, PLANS, LINES, OFFSETS, tracking=TRACKING)

    def test_no_changes_to_glyphs_or_existing_compound_outline(self):
        with serif._open(self.baseline) as base, serif._open(self.actual) as final:
            self.assertEqual(final['name'].getDebugName(6), a6.POSTSCRIPT)
            self.assertEqual(final['name'].getDebugName(5), 'Version 0.6')
            self.assertEqual(base['maxp'].numGlyphs, final['maxp'].numGlyphs)
            for tag in ('CFF ', 'cmap', 'hmtx', 'vmtx', 'GSUB'):
                self.assertEqual(base.reader[tag], final.reader[tag], tag)
            self.assertNotEqual(base.reader['GPOS'], final.reader['GPOS'])
        self.assertEqual(a6.audit(self.baseline, LINES, self.aliases, PLANS),
                         a6.audit(self.actual, LINES, self.aliases, PLANS))

    def test_exact_horizontal_adjustments_with_existing_vertical_offsets(self):
        ctx = proof.ctx
        reference, words = direct_reference(self.state)
        sdl, ttf = ctx.bind_game(GAME or ctx.p.GAME)
        self.assertEqual(ttf.TTF_Init(), 0)
        draw = ctx.renderer(sdl, ttf)
        try:
            for size in (22, 33, 44):
                with self.subTest(px=size), ExitStack() as stack:
                    base, actual, witness = [stack.enter_context(ctx.font_handle(sdl, ttf, blob, size))
                                             for blob in (self.baseline, self.actual, reference)]
                    for text, word in words.items():
                        before = ctx.measured(ttf, draw, base, text)
                        after = ctx.measured(ttf, draw, actual, text)
                        self.assertEqual(after, ctx.measured(ttf, draw, witness, word), text)
                        self.assertLess(len(after[0]), len(before[0]), text)
                    guards = (SAME_TIER, PAIR, 'A'+EMPIRE, EMPIRE+'军', ' '+EMPIRE, '  '+SKULL,
                              SKULL+' ', SKULL*2, SKULL[:-1], SKULL[1:], '\U0010FFFF'+EMPIRE)
                    for text in guards:
                        self.assertEqual(draw(actual, text), draw(base, text), repr(text))
                    self.assertEqual(draw(actual, '\u00a0'+SKULL), draw(actual, PREFIX))
        finally:
            ttf.TTF_Quit()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--control', type=Path)
    parser.add_argument('--wheel', type=Path)
    parser.add_argument('--game', type=Path)
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    SOURCE, CONTROL, GAME = args.source, args.control, args.game
    unittest.main(argv=[sys.argv[0], *rest])
