"""Native HQ header geometry, clip layers, placeholders and guard cases."""
import os
from pathlib import Path
import unittest

from d3_font import Fonts
from d3_layout import layout


GAME = Path(os.environ.get("UOC2_GAME", r"E:\Steam\steamapps\common\Unity of Command 2"))
BALTIC = dict(title="波罗的海沿岸第2方面军", general="波波夫", cp_remaining="3", cp_total="/3")
CSS14 = b"#hq_name { font-size: 14px; }"


def separator_overlap(font, row):
    """Count general-name foreground pixels touching the horizontal bevel."""
    key = "general_name"
    x, y = row["ink_origins"][key]
    width, height, alpha = font.mask(row["paint_text"][key], row["font_px"][key])
    vx, vy, vw, vh = row["visible"][key]
    sx, sy, sw, sh = row["separator_line"]
    return sum(alpha[(j-y)*width + i-x] >= 128
               for j in range(max(y, vy, sy), min(y+height, vy+vh, sy+sh))
               for i in range(max(x, vx, sx), min(x+width, vx+vw, sx+sw)))


class LayoutTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.font = cls.enterClassContext(Fonts(GAME))

    def test_real_yaml_placeholders_and_truncation(self):
        a = layout(GAME, self.font, 150)
        self.assertEqual(a["placeholders"], {"4": [29, 74], "/6": [50, 74],
                                            "VII US": [96, 44], "Patton": [69, 31]})
        self.assertEqual(a["rects"]["title_row"], [33, 160, 351, 57])
        self.assertEqual(a["rects"]["cp_remaining"], [39, 160, 58, 57])
        self.assertEqual(a["rects"]["cp_remaining/text"], [53, 151, 29, 74])  # 14.5 truncates to 14
        self.assertEqual(a["rects"]["cp_total"], [100, 152, 50, 74])  # -8.5 truncates to -8
        self.assertEqual(a["rects"]["title_right"], [150, 160, 228, 57])
        b = layout(GAME, self.font, 100)
        self.assertEqual(b["placeholders"], {"4": [20, 49], "/6": [33, 49],
                                            "VII US": [64, 29], "Patton": [46, 21]})
        self.assertEqual(b["rects"]["title_right"], [100, 107, 152, 38])
        c = layout(GAME, self.font, 200)
        self.assertEqual(c["placeholders"], {"4": [39, 98], "/6": [66, 98],
                                            "VII US": [128, 58], "Patton": [92, 41]})
        self.assertEqual(c["rects"]["title_right"], [200, 214, 304, 76])

    def test_title_is_clipped_by_widget_not_allowed_over_cp(self):
        a = layout(GAME, self.font, **BALTIC)
        self.assertEqual(a["sprites"]["hq_name"], [61, 160, 317, 44])
        self.assertEqual(a["visible"]["hq_name"], [150, 160, 228, 44])
        self.assertEqual(a["visible"]["cp_remaining"], [53, 160, 29, 57])
        self.assertEqual(a["visible"]["cp_total"], [100, 152, 50, 74])
        self.assertEqual(a["rects"], layout(GAME, self.font)["rects"])

    def test_cp_changes_never_reflow_the_header(self):
        for scale in (100, 150, 200):
            baseline = layout(GAME, self.font, scale)
            for total in ("/-", *("/" + str(i) for i in range(1, 10))):
                row = layout(GAME, self.font, scale, cp_total=total, cp_remaining="0")
                self.assertEqual(row["rects"], baseline["rects"])
                self.assertEqual(row["visible"]["cp_total"], row["sprites"]["cp_total"])
            wide = layout(GAME, self.font, scale, cp_total="/10")  # synthetic pressure case
            self.assertEqual(wide["rects"], baseline["rects"])
            self.assertGreater(wide["sprites"]["cp_total"][2], wide["visible"]["cp_total"][2])

    def test_general_extends_past_div_but_keeps_own_clip(self):
        a = layout(GAME, self.font, **BALTIC)
        self.assertEqual(a["separator_line"], [42, 229, 333, 2])
        self.assertEqual(a["rects"]["general_name"], [150, 207, 228, 26])
        self.assertEqual(a["visible"]["general_name"], [315, 207, 63, 26])
        self.assertEqual(a["ink_origins"]["general_name"], [315, 203])
        self.assertEqual(separator_overlap(self.font, a), 24)
        self.assertEqual(separator_overlap(self.font, layout(GAME, self.font, 100, **BALTIC)), 5)

    def test_title_only_css_moves_general_and_preserves_cp(self):
        for scale, width, name_y in ((100, 148, 130), (150, 222, 194), (200, 296, 259)):
            prior = layout(GAME, self.font, scale, **BALTIC)
            result = layout(GAME, self.font, scale, **BALTIC, css=CSS14)
            self.assertEqual(result, layout(GAME, self.font, scale, **BALTIC, title_px=14))
            self.assertEqual(result["sprites"]["hq_name"][2], width)
            self.assertEqual(result["visible"]["hq_name"], result["sprites"]["hq_name"])
            self.assertEqual(result["rects"]["general_name"][1], name_y)
            self.assertEqual(separator_overlap(self.font, result), 0)
            for key in ("cp_remaining", "cp_total"):
                self.assertEqual(prior["visible"][key], result["visible"][key])

    def test_lower_row_pressure_and_dynamic_labels_do_not_mutate_cached_window(self):
        base = layout(GAME, self.font)
        large = layout(GAME, self.font, styles={"main_row": {"width": 900, "height": 900}})
        self.assertEqual(large, base)
        base["rects"]["title_row"][2] = 0
        self.assertEqual(layout(GAME, self.font)["rects"]["title_row"][2], 351)

    def test_negative_bearing_and_empty_general(self):
        result = layout(GAME, self.font, title="jXYZ", general="")
        self.assertEqual(result["paint_text"]["hq_name"], " jXYZ")
        self.assertEqual(result["ink_origins"]["hq_name"], [300, 160])
        self.assertEqual(result["sprites"]["hq_name"], [304, 160, 74, 44])
        self.assertEqual(result["visible"]["general_name"][2:], [0, 0])


if __name__ == "__main__":
    unittest.main()
