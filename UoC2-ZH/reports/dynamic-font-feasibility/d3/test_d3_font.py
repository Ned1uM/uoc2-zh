"""Native pixel checks for the D3 font probe."""
import os
from pathlib import Path
import unittest

from d3_font import FACES, Fonts


GAME = Path(os.environ.get("UOC2_GAME", "E:/Steam/steamapps/common/Unity of Command 2"))
AVAILABLE = (
    os.name == "nt"
    and all((GAME / "bin/win64" / dll).is_file() for dll in ("SDL2.dll", "SDL2_ttf.dll"))
    and all((GAME / "_packages/base/assets/fonts" / name).is_file() for name in FACES.values())
)


class FontContext(unittest.TestCase):
    def test_an_active_context_is_required(self):
        font = Fonts(GAME)
        with self.assertRaisesRegex(RuntimeError, "inside its context"):
            font.size("军", 30)


@unittest.skipUnless(AVAILABLE, "Game-provided Windows fonts and SDL libraries required")
class StockGlyphs(unittest.TestCase):
    def test_stock_hq_title_and_four_faces_at_150_percent(self):
        text = "波罗的海沿岸第2方面军"
        expected = {
            "serif_bold": ((317, 44), 337),
            "serif": ((316, 44), 252),
            "sans_bold": ((317, 45), 470),
            "sans": ((316, 45), 344),
        }
        with Fonts(GAME) as font:
            for face, (size, strokes) in expected.items():
                with self.subTest(face=face):
                    self.assertEqual(font.size(text, 30, face), size)
                    w, h, alpha = font.mask("军", 30, face)
                    self.assertEqual((w, h), font.size("军", 30, face))
                    self.assertEqual(len(alpha), w*h)
                    self.assertEqual(sum(pixel > 0 for pixel in alpha), strokes)
                    self.assertTrue(any(0 < pixel < 255 for pixel in alpha))

    def test_pitch_spaces_and_empty_runs(self):
        with Fonts(GAME) as font:
            w, h, alpha = font.mask("51/51", 30)
            self.assertEqual((w, h), (82, 44))
            self.assertEqual(len(alpha), w*h)
            self.assertEqual(max(alpha), 255)
            self.assertEqual(font.mask(" ", 30), (7, 44, bytes(7*44)))
            self.assertEqual(font.mask("", 30), (0, 44, b""))

    def test_nested_contexts_hold_separate_font_handles(self):
        outer = Fonts(GAME)
        with outer:
            before = outer.mask("朱可夫", 21, "serif")
            with Fonts(GAME) as inner:
                self.assertEqual(inner.mask("朱可夫", 21, "serif"), before)
            self.assertEqual(outer.mask("朱可夫", 21, "serif"), before)
        with self.assertRaises(RuntimeError):
            outer.mask("朱可夫", 21, "serif")

    def test_invalid_single_line_arguments(self):
        with Fonts(GAME) as font:
            for text, px, face in (("军\n团", 30, "serif"), ("军\x00团", 30, "serif"),
                                   ("军", 0, "serif"), ("军", True, "serif"), ("军", 30, "other")):
                with self.subTest(text=text, px=px, face=face), self.assertRaises(ValueError):
                    font.size(text, px, face)

    def test_bmp_glyph_metrics_for_overhang(self):
        with Fonts(GAME) as font:
            self.assertEqual(font.glyph_metrics("j", 30), (-4, 10))
            self.assertEqual(font.glyph_metrics("波", 30), (0, 30))
            self.assertEqual(font.glyph_metrics("（", 30), (19, 30))
            with self.assertRaises(ValueError):
                font.glyph_metrics("方面军", 30)


if __name__ == "__main__":
    unittest.main()
