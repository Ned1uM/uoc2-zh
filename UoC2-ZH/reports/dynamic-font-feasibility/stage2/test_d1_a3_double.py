"""Small D1 double-line fixture. Native checks require --control or --source."""
from argparse import ArgumentParser
from dataclasses import replace
from pathlib import Path
import sys
import unittest

import d1_a3_double as two
import d1_a3_font as a3
import d1_serif_font as serif
import d1_serif_roster_font as roster


CONTROL = SOURCE = None
ARCHIVE = False
SAMPLES = {
    10375: ("第101“的里雅斯特”", "摩托化步兵师"),
    10645: ("南斯拉夫人民解放军", "第11步兵师"),
    11323: ("党卫军第18“霍斯特·维瑟尔”", "志愿装甲掷弹兵师"),
}
ROWS = {"".join(pair): pair for pair in SAMPLES.values()}


class Checks(unittest.TestCase):
    def test_inputs(self):
        self.assertEqual(two.append(b"", {}), (b"", {}))
        for title, rows in (("甲乙", ("甲", "丙")), ("甲乙", ("甲乙", "")),
                            ("甲乙", ("甲", "乙", "")), ("甲 乙", ("甲 ", "乙")),
                            ("甲（乙）", ("甲（", "乙）")), ("甲乙）", ("甲乙", "）")),
                            ("甲\n乙", ("甲", "\n乙")), ("甲\u200d乙", ("甲", "\u200d乙"))):
            with self.subTest(title=title, rows=rows), self.assertRaises(ValueError):
                two.append(b"", {title: rows})
        with self.assertRaises(ValueError):
            two.append(b"", ROWS, design=13)

    def test_gap(self):
        self.assertEqual(two._gap([0, 1, 2, 5, 6, 7]), 2)
        self.assertEqual(two._gap([0, 1, 2, 3]), 0)
        self.assertEqual(two._gap([0, 8, 9, 10, 11, 12]), 0)


def _no_tail(target, aliases):
    """Negative control. Keep every text contour and remove the last horizontal segment."""
    with serif._open(target) as face:
        strings = face["CFF "].cff.topDictIndex[0].CharStrings
        for alias in aliases.values():
            cs = strings[alias]
            cs.decompile()
            if cs.program[-5:] != ["rmoveto", 5, 0, "rlineto", "endchar"]:
                raise ValueError("Missing test segment")
            cs.setProgram(cs.program[:-7] + ["endchar"])
        return serif._save(face)


def _deep_descent(target):
    with serif._open(target) as face:
        face["hhea"].descent = -1080
        face["OS/2"].usWinDescent = 1080
        return serif._save(face)


def _pixels(pair):
    """Compare every BGRA pixel and absolute origin even if surface heights differ."""
    rec, (surface, x, y) = pair
    x1, y1, x2, y2 = rec["ink"]["bounds"]
    stride = surface.get_stride()
    data = bytes(surface.get_data())
    return (x1, y1, x2, y2, b"".join(data[(j-y)*stride+4*(x1-x):(j-y)*stride+4*(x2-x)]
                                   for j in range(y1, y2)))


class Native(unittest.TestCase):
    def test_archive_shadow(self):
        if not ARCHIVE:
            self.skipTest("Pass --archive and --wheel to check every shipped two-line shadow")
        import csv
        import d1_a3 as build
        import d1_paint as paint
        import d1_serif_package as package

        edition = build.EDITION
        raw = (edition.release / build.ARCHIVE).read_bytes()
        target = package.read_zip(raw, edition=edition)[edition.font]
        with (build.HERE / build.BREAKS).open(encoding="utf8", newline="") as stream:
            rows = {(r["first"]+r["second"]): (r["first"], r["second"]) for r in csv.DictReader(stream)}
        with serif._open(target) as face:
            aliases = dict(zip(sorted(rows), face.getGlyphOrder()[-len(rows):], strict=True))
        two.audit(target, rows, aliases)
        deep = _deep_descent(_no_tail(target, aliases))
        expected = {}
        with paint.runtime() as rt, paint.scratch_space() as work:
            for label, blob in (("Shipped", target), ("Extended", deep)):
                paths, unit = paint.isolated(rt, work, label, blob)
                with paint.painter(rt, paths) as draw:
                    for s in build.SCALES:
                        at = (236*s//100, 14*s//100)
                        for title in rows:
                            pixels = _pixels(draw(unit["unit_font"], title, s, at))
                            if label == "Shipped":
                                expected[s, title] = pixels
                            else:
                                self.assertEqual(expected[s, title], pixels, (s, title))
        self.assertEqual(len(expected), 342)

    def test_single_line_shadow(self):
        if not (ARCHIVE and SOURCE):
            self.skipTest("Pass --archive, --source and --wheel to compare stock shadow trimming")
        from contextlib import ExitStack
        from hashlib import sha256
        import d1_a3 as build
        import d1_paint as paint
        import d1_serif_package as package
        from d1_population import population

        original = SOURCE.read_bytes()
        self.assertEqual(sha256(original).hexdigest(), serif.SOURCE_SHA256)
        edition = build.EDITION
        raw = (edition.release / build.ARCHIVE).read_bytes()
        target = package.read_zip(raw, edition=edition)[edition.font]
        titles = {t.n: t.text for t in population()[0]}
        self.assertEqual(len(titles), 5392)
        pairs = build.read_breaks(titles)
        with paint.runtime() as rt, paint.scratch_space() as work, ExitStack() as stack:
            def render(label, face):
                paths, unit = paint.isolated(rt, work, label, face)
                draw = stack.enter_context(paint.painter(rt, paths))
                def pixels(text, scale, shadow=True):
                    style = unit["unit_font"]
                    if not shadow:
                        style = paint.without_shadow(style)
                    return _pixels(draw(style, text, scale, (236*scale//100, 14*scale//100)))
                return pixels
            current, deep = render("StockMetrics", target), render("LargerDescent", _deep_descent(target))
            stock, reference = render("Source", original), render("LargeSource", _deep_descent(original))
            trimmed = set()
            for s in build.SCALES:
                for n in titles.keys() - pairs.keys():
                    text = titles[n]
                    a, b = current(text, s), deep(text, s)
                    if a == b:
                        continue
                    self.assertEqual(s, 100)
                    self.assertEqual(a[:3], b[:3])
                    self.assertEqual(a[3] + 1, b[3])
                    self.assertEqual(a[-1], b[-1][:len(a[-1])])
                    self.assertEqual(current(text, s, False), deep(text, s, False))
                    self.assertNotEqual(stock(text, s), reference(text, s))
                    trimmed.add(n)
            self.assertEqual(len(trimmed), 29)

    def test_native(self):
        if not (CONTROL or SOURCE):
            self.skipTest("Pass --control or --source and --wheel for native checks")
        import d1_a3_reinforcement as menu
        import d1_paint as paint

        control = CONTROL.read_bytes() if CONTROL else a3.subset(SOURCE.read_bytes())
        # Exercise both an existing shortened rule (which supplies a reusable
        # zero-advance pad) and an ordinary single-line alternate.
        plans = {"第21“舒特”装甲师": (19, True, "第21“舒特”装甲师"),
                 "第131“半人马”装甲师（缺编）": (14, True, "第131半人马装甲师（缺编）")}
        with serif._open(control) as face:
            ps = face["name"].getDebugName(6)
        state = roster.expand(control, [plans], postscript=ps)
        existing = roster.compile_plans(state, plans)
        more, aliases = two.append(state.outlines, ROWS)
        with serif._open(more) as face, serif._open(state.outlines) as old:
            order = tuple(face.getGlyphOrder())
            self.assertEqual(order, state.glyph_order + tuple(aliases.values()))
            cmap = face.getBestCmap()
            self.assertEqual(cmap, old.getBestCmap())
            for tag in ("hmtx", "vmtx"):
                self.assertTrue(all(face[tag][name] == old[tag][name] for name in state.glyph_order))
        rules = dict(state.rules)
        for text, alias in aliases.items():
            plans[text] = (14, True, text)
            rules[text, plans[text]] = (tuple(cmap[ord(c)] for c in text),
                                        (alias,) + (state.blank,) * (len(text)-1))
        state = replace(state, outlines=more, glyph_order=order, rules=rules)
        target = roster.compile_plans(state, plans)
        verified = two.audit(target, ROWS, aliases)
        self.assertEqual(set(verified), set(ROWS))
        self.assertGreaterEqual(min(v["punctuation_gap"] for v in verified.values()
                                    if v["punctuation_gap"] is not None) * 22 / 1000, 1.4)
        bad = dict(aliases)
        first, second = list(bad)[:2]
        bad[first], bad[second] = bad[second], bad[first]
        with self.assertRaises(ValueError):
            two.audit(target, ROWS, bad)
        direct, words = two.reference(target, aliases)
        short = _no_tail(target, aliases)
        deep = _deep_descent(short)
        ordinary = ("拉姆克旅", "德国非洲军战斗群", *sorted(set(plans)-set(ROWS)),
                    *(v for text in ROWS for v in ("A"+text, text+"A", text[:-1], " "+text)))
        with paint.runtime() as rt, paint.scratch_space() as work:
            layouts = menu.layouts(rt)
            expected, positive = {}, {}
            for tag, blob in (("Old", existing), ("Two", target), ("Direct", direct),
                              ("NoTail", short), ("Deep", deep)):
                paths, unit = paint.isolated(rt, work, "TestRows"+tag, blob)
                with paint.painter(rt, paths) as draw:
                    for scale, layout in layouts.items():
                        at = (layout["title_anchor_after_shadow"][0], 14*scale//100)
                        style = unit["unit_font"]
                        if tag in ("Old", "Two"):
                            for text in ordinary:
                                rec, _ = draw(style, text, scale, at)
                                rec.pop("font")
                                self.assertEqual(expected.setdefault((scale, text), rec), rec)
                        if tag == "Old":
                            continue
                        for title in ROWS:
                            text = words[title] if tag == "Direct" else title
                            pair = draw(style, text, scale, at)
                            body = draw(paint.without_shadow(style), text, scale, at)
                            rec, canvas = pair
                            key = scale, title
                            if tag == "Two":
                                gap = two.verify_surface(rec, canvas, body[1])
                                self.assertGreaterEqual(gap, scale//50)
                                self.assertEqual(rec["baseline"], expected[scale, "拉姆克旅"]["baseline"])
                                self.assertGreaterEqual(rec["ink"]["bounds"][1]-layout["border"], scale//50)
                                self.assertEqual(rec["raw_size"][1], rec["rect"]["h"])
                                self.assertFalse(rec["prefixed_space"])
                                self._geometry(rt, paths, unit, layout, draw, canvas, body[1], title, gap)
                                positive[key] = _pixels(pair), _pixels(body), rec
                            else:
                                rgba, plain, original = positive[key]
                                self.assertEqual(rec["baseline"], original["baseline"])
                                self.assertEqual(_pixels(body), plain)
                                if tag == "NoTail":
                                    self.assertLess(rec["ink"]["bounds"][3], rgba[3])
                                    with self.assertRaises(ValueError):
                                        two.verify_surface(rec, canvas, body[1])
                                else:
                                    self.assertEqual(_pixels(pair), rgba)
                                    if tag == "Direct":
                                        self.assertEqual(rec["raw_size"], original["raw_size"])
                                        self.assertEqual(rec["painted_rect"], original["painted_rect"])

    def _geometry(self, rt, paths, unit, layout, draw, image, plain, title, line_gap):
        import d1_clearance as gap
        import d1_profiles as profiles
        import d1_roster as roster_data

        scale = layout["effective_scale_percent"]
        n = next(i for i, pair in SAMPLES.items() if "".join(pair) == title)
        types = roster_data.load_pairs()[n] | roster_data.load_segment_pairs().get(n, set())
        resources = roster_data.load_type_resources()
        rows, body = gap.mask(image, 1), gap.mask(plain, 128)
        marker = profiles.marker_edges(rt, paths, layout, 2., {})
        edge = min((min(xs)-marker[y]-1 for y, xs in rows.items() if y in marker), default=999)
        self.assertGreaterEqual(edge, scale//50)
        for kind in sorted(types):
            definition = resources[kind]["definitions"][0]
            desc = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / definition["source"]).read_bytes())
            at = (layout["title_anchor_after_shadow"][0], unit["unit_type_h"]*scale//100)
            color = unit["unit_type_colors"][desc["faction"]]
            _, sub = draw(unit["unit_type_font"], definition["zh_subtitle"], scale, at, color)
            subtitle = gap.bottom_gap(rows, gap.mask(sub, 1))
            art = gap.portrait_masks(rt, kind, layout, 2., paths)[128]
            hits = gap.overlap(body, art)
            coverage = 100*hits/sum(map(len, body.values()))
            print(f"{n} {scale} {kind} gap={line_gap} marker={edge} subtitle={subtitle} hit={coverage:.2f}%")
            self.assertGreaterEqual(subtitle, scale//50)
            self.assertLessEqual(coverage, 12)


if __name__ == "__main__":
    parser = ArgumentParser(add_help=False)
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--source", type=Path)
    src.add_argument("--control", type=Path)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--archive", action="store_true")
    args, rest = parser.parse_known_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    CONTROL, SOURCE, ARCHIVE = args.control, args.source, args.archive
    unittest.main(argv=[sys.argv[0], *rest])
