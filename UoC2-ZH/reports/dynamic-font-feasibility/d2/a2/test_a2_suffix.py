"""Exercise deadline GPOS on the original faces, without subsetting or file output."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import a2_suffix
from d2_run import WHEEL, WHEEL_SHA, corpus, d2_font
from d2_font import native, serif


def ink(mask):
    return tuple(bytes(col) for col in zip(*mask, strict=True) if any(col))


class DeadlineSpacing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        corpus.pinned(WHEEL, WHEEL_SHA)
        d2_font._fonttools(WHEEL)

    def test_reject_invalid_turns(self):
        with self.assertRaises(ValueError):
            a2_suffix.install(None, [])
        valid = " （第 2 回合）"
        for bad in (valid[1:], valid + " ", " (20)", " （第 0 回合）", " （第 02 回合）", " （第 100 回合）"):
            with self.subTest(text=bad), self.assertRaises(ValueError):
                a2_suffix.install(None, [valid, bad])

    def test_complete_labels_and_near_misses(self):
        words = corpus.load_dictionary(corpus.DEFAULT_ARCHIVE)
        rows = corpus.cases(corpus.DEFAULT_GAME, words)
        turn = words["id_sheet_turn"].format
        sdl, ttf = native.bind_game(corpus.DEFAULT_GAME)
        self.assertEqual(ttf.TTF_Init(), 0)
        self.addCleanup(ttf.TTF_Quit)
        draw = native.renderer(sdl, ttf)
        for panel, count, weight, size in (("primary", 17, "Bold", 12), ("score", 22, "Regular", 15)):
            labels = {r["suffix"] for r in rows if r["panel"] == panel and r["suffix"] == turn(r["deadline"])}
            source = (native.p.FONT_DIR / f"NotoSerifCJKsc-{weight}.otf").read_bytes()
            with serif._open(source) as face:
                self.assertEqual(a2_suffix.install(face, labels), count)
                changed = serif._save(face)
            controls = {turn(n) for n in range(1, 100)} - labels
            controls.update(("目标", " (20)", " (50)", "-/50", "0/20", "50/50", "战俘数",
                             words["id_sheet_campaign_total"].format(4567)))
            for t in labels:
                controls.update((t[1:], " " + t, t + " ", "甲" + t, t + "乙"))
            for scale in (100, 150, 200):
                px = size * scale // 100
                with (self.subTest(panel=panel, scale=scale),
                      native.font_handle(sdl, ttf, source, px) as old,
                      native.font_handle(sdl, ttf, changed, px) as new):
                    for text in sorted(labels):
                        before, after = draw(old, text), draw(new, text)
                        self.assertLess(len(after[0]), len(before[0]), text)
                        self.assertEqual(ink(after), ink(before), text)
                    for text in sorted(controls):
                        self.assertEqual(draw(new, text), draw(old, text), text)


if __name__ == "__main__":
    unittest.main()
