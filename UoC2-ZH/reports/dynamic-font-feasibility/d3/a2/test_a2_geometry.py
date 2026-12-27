"""离线字模计数与真实原版部件回放，未触发窗口或鼠标操作。"""
import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import d3_roster
from d3_font import Fonts
from d3_metrics import TITLE, LEADER, POPOV, GENERAL, GAP_STYLES
import a2_geometry as geo


class Geometry(unittest.TestCase):
    def test_clipping_before_bevel(self):
        # 首列在标签外。仅透明空隙上的投影计作纯阴影，不重复计算主字。
        body = (3, 2, bytes([255, 0, 2, 255, 0, 128]))
        bgra = b"".join(bytes([0, 0, 0, a]) for a in [255, 0, 2, 255, 127, 180])
        frame = {"ink_origins": {LEADER: [9, 10]}, "visible": {LEADER: [10, 10, 2, 2]},
                 "sprites": {LEADER: [9, 10, 3, 2]}, "separator_line": [9, 11, 3, 1]}
        stat = geo._measure(frame, LEADER, body, (3, 2, bgra))
        self.assertEqual((stat["lost_x"], stat["lost_y"]), (2, 0))
        self.assertEqual((stat["covered"], stat["covered_128"], stat["covered_255"]), (1, 1, 0))
        self.assertEqual(stat["covered_shadow_only"], 1)

    def test_invalid_mask(self):
        for data in ([], [b""], [b"x", b"aa"], [bytearray(1), [255]]):
            with self.subTest(data=data), self.assertRaises(ValueError):
                geo._raster(data)


@unittest.skipUnless(d3_roster.DEFAULT_GAME.is_dir(), "需要本机 Steam Build 25892462")
class Native(unittest.TestCase):
    def setUp(self):
        self.game = d3_roster.DEFAULT_GAME
        self.font = self.enterContext(Fonts(self.game))

    def test_popov_and_separator(self):
        for styles, count in ((None, 24), (GAP_STYLES, 0)):
            f = geo.layout(self.game, self.font, 150, {}, title=POPOV, general="波波夫", styles=styles)
            pic = geo.paint(self.game, self.font, 150, f, LEADER)
            self.assertEqual(pic[:2], (63, 26))
            stat = geo._measure(f, LEADER, self.font.mask("波波夫", 21), pic)
            self.assertEqual(stat["covered_128"], count)
            self.assertEqual(stat["lost_y"], 0)
            normal, brass = [geo.paint(self.game, self.font, 150, f, "separator_h", state=s)
                             for s in (None, "brass")]
            self.assertEqual(normal[2][3::4], brass[2][3::4])
            self.assertEqual(normal[2][3::4].count(255), 333 * 2)
            self.assertNotEqual(normal, brass)

    def test_negative_bearing(self):
        name = "爱琴海司令部"
        w, _, buf = self.font.mask(" " + name, 30)
        mask = [buf[i:i+w] for i in range(0, len(buf), w)]
        f = geo.layout(self.game, self.font, 150, {(150, name): mask}, title=name)
        self.assertEqual(f["paint_text"][TITLE], " " + name)
        self.assertEqual(f["ink_origins"][TITLE], [191, 160])
        pic = geo.paint(self.game, self.font, 150, f, TITLE, mask)
        self.assertEqual(pic[:2], (180, 44))
        self.assertEqual(pic, geo.paint(self.game, self.font, 150, f, TITLE))

    def test_hits(self):
        normal = geo._hits(self.game, self.font, 150, None)
        trial = geo._hits(self.game, self.font, 150, GAP_STYLES)
        self.assertEqual(normal["cp_pixels"], {"cp_total": 50*74, "cp_remaining": 58*57})
        self.assertEqual(normal["cp_pixels"], trial["cp_pixels"])
        self.assertEqual((normal["title_to_general"], trial["title_to_general"]), (0, 228))

    def test_spacing_is_only_a_control(self):
        geo._check_css(self.game, geo._FAMILY, 150)
        with self.assertRaises(ValueError):
            geo._check_css(self.game, geo._TRIAL, 150)

    def test_state_shadows(self):
        for s in (100, 150, 200):
            styles = geo._paint_styles(self.game, s)
            self.assertEqual(styles["hq_name"]["shadow_offsets"], [[1, 1]])
            self.assertEqual(styles["general_name"]["shadow_offsets"], [[1, 1]])
            self.assertEqual(styles["cp_remaining"]["shadow_offsets"], [])
            total = styles["cp_total"]
            self.assertEqual(total["default"], total["brass"])
            self.assertEqual(total["brass_suppressed"]["shadow_offsets"], [[0, 1], [0, 2]])
            self.assertNotEqual(total["suppressed"]["rgb"], total["brass_suppressed"]["rgb"])
            f = geo.layout(self.game, self.font, s, {}, general="", cp_remaining="0", cp_total="/-")
            self.assertEqual(geo.paint(self.game, self.font, s, f, LEADER), (0, 0, b""))
            self.assertGreater(f["cp_total_width"], f["visible"]["cp_total"][2])

    def test_long_general(self):
        for s, cut, covered in ((100, 6, 16), (150, 10, 80), (200, 13, 0)):
            f = geo.layout(self.game, self.font, s, {}, general=GENERAL)
            body = self.font.mask(GENERAL, f["font_px"][LEADER])
            pic = geo.paint(self.game, self.font, s, f, LEADER)
            r = geo._measure(f, LEADER, body, pic)
            self.assertEqual((r["clipped_width"], r["covered_128"], r["lost_y"]), (cut, covered, 0))
            self.assertGreater(r["covered_shadow_only"], 0)


if __name__ == "__main__":
    unittest.main()
