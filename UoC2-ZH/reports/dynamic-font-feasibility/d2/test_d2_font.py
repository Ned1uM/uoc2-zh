"""Check D2 exact-title shaping and stock fallback with the native SDL font stack."""
from pathlib import Path
import unittest

import d2_font as d2
from d1_context import bind_game, font_handle, measured, metrics, p, renderer
import d1_serif_font as serif


SOURCE = p.FONT_DIR / "NotoSerifCJKsc-Bold.otf"
REGULAR = p.FONT_DIR / "NotoSerifCJKsc-Regular.otf"
WHEEL = Path(__file__).resolve().parents[5] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"
KRASNO = "克拉斯诺格瓦尔杰伊斯克"
NORDLAND = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
BUFFS = "皇家东肯特团（Buffs）第4营"


class FontArguments(unittest.TestCase):
    def test_invalid_budget_and_target_rejected(self):
        for text, width in (("", 20), ("多\n行", 20), ("目标", 0), ("目标", True)):
            with self.subTest(text=text, width=width), self.assertRaisesRegex(ValueError, "Invalid exact title"):
                d2.build_font(SOURCE, "UoC2D2Obj1", {text: width}, 24, WHEEL)


@unittest.skipUnless(SOURCE.is_file() and WHEEL.is_file(), "Native game font or verified wheel is unavailable")
class NativeD2(unittest.TestCase):
    def test_budget_exact_boundaries_identity_and_license(self):
        cases = (
            ("UoC2D2Obj1", 24, {KRASNO: 141}),
            ("UoC2D2Score1", 22, {"Destroy " + NORDLAND: 260, KRASNO: 149, BUFFS: 180}),
            ("UoC2D2Bonus1", 21, {NORDLAND: 255, "柳班": 70}),
        )
        source = SOURCE.read_bytes()
        for family, size, targets in cases:
            with self.subTest(family=family):
                blob = d2.build_font(SOURCE, family, targets, size, WHEEL)
                self.check_metadata(source, blob, family + "-Bold")
                self.check_renderings(source, blob, size, targets)

    @unittest.skipUnless(REGULAR.is_file(), "Native game regular font is unavailable")
    def test_regular_description_keeps_source_weight_and_context(self):
        targets = {
            "守至第 12 回合": 100,
            "战俘数至少 135（当前：0）": 205,
            "兵力点损失少于 20 个（当前：0）": 255,
            "配属分队损失少于 10 支（当前：0）": 255,
        }
        # Leave a hole in a two-digit group and give one member a tighter
        # allowance. Merging positions may not invent the hole or change tiers.
        targets.update({f"战俘数至少 135（当前：{n}）": 205 for n in range(1, 200) if n != 73})
        targets["战俘数至少 135（当前：74）"] = 190
        source = REGULAR.read_bytes()
        blob = d2.build_font(REGULAR, "UoC2D2Desc1", targets, 21, WHEEL)
        self.check_metadata(source, blob, "UoC2D2Desc1-Regular")
        self.check_renderings(source, blob, 21, targets)

    def check_metadata(self, source, blob, postscript):
        with serif._open(source) as original, serif._open(blob) as derived:
            self.assertEqual(derived["name"].getDebugName(6), postscript)
            self.assertEqual(derived["CFF "].cff.fontNames, [postscript])
            self.assertEqual(derived["OS/2"].usWeightClass, original["OS/2"].usWeightClass)
            self.assertEqual(serif._cmap_signature(derived), serif._cmap_signature(original))
            self.assertLessEqual(derived["maxp"].numGlyphs, 65535)
            for name_id in (0, 13, 14):
                self.assertEqual(derived["name"].getDebugName(name_id), original["name"].getDebugName(name_id))

    def check_renderings(self, source, built, size, targets):
        sdl, ttf = bind_game(p.GAME)
        self.assertEqual(ttf.TTF_Init(), 0)
        try:
            draw = renderer(sdl, ttf)
            with font_handle(sdl, ttf, source, size) as stock, font_handle(sdl, ttf, built, size) as actual:
                negatives = {"50", "-/50", "2/20", "普通目标", "Buffs", "Buﬀs", "Destroy"}
                if size == 21:
                    negatives.update(f"战俘数至少 135（当前：{number}）" for number in ("73", "073", "200", "1000"))
                for title, limit in targets.items():
                    baseline = measured(ttf, draw, stock, title)
                    result = measured(ttf, draw, actual, title)
                    self.assertLessEqual(len(result[0]), limit)
                    if len(baseline[0]) <= limit:
                        self.assertEqual(result, baseline)
                    else:
                        self.assertLess(len(result[0]), len(baseline[0]))
                        _, top, _, bottom = metrics(result)["ink_bounds"]
                        self.assertGreaterEqual(bottom-top, 13)
                    negatives.update(("X" + title, title + "X", title[1:]))
                for text in negatives:
                    self.assertEqual(draw(stock, text), draw(actual, text), text)
        finally:
            ttf.TTF_Quit()


if __name__ == "__main__":
    unittest.main()
