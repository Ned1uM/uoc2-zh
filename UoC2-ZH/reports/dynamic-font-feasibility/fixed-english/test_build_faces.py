"""对实际正式字体核对字形、边界、三档排字和完成划线。"""

from contextlib import ExitStack
from ctypes import c_int, c_void_p
from io import BytesIO
from itertools import islice
import unittest

import fixed_inputs as inputs


NORDLAND = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
TALLINN_GLYPHS = (
    "cid25216", "cid22679", "cid13945", "cid15195", "cid14136", "cid24531", "cid10398", "cid10400", "cid28818",
    "cid15024", "cid21600", "cid28832", "cid19469", "cid19625", "cid26269", "cid23706", "cid20258", "cid19114",
    "cid14135", "cid18675",
)
TALLINN_WIDTHS = {100: 159, 150: 233, 200: 318}
BASE_SIZES = {"Score": (15, 25), "Bonus": (14,)}


def tallinn_reference(original):
    """将已验 CIDs 逐个映射到临时码位，不借用原型的替换逻辑。"""
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(original), lazy=True, recalcBBoxes=False, recalcTimestamp=False) as font:
        cmaps = [table.cmap for table in font["cmap"].tables if table.isUnicode() and hasattr(table, "cmap")]
        occupied = set().union(*cmaps)
        available = (point for point in range(0xE000, 0xF900) if point not in occupied)
        codepoints = tuple(islice(available, len(TALLINN_GLYPHS)))
        mapping = dict(zip(codepoints, TALLINN_GLYPHS, strict=True))
        for cmap in cmaps:
            cmap.update(mapping)
        content = BytesIO()
        font.save(content)
        return content.getvalue(), "".join(map(chr, codepoints))


class FixedEnglish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = inputs.resources()
        cls.derived = inputs.build(cls.original)
        cls.mappings = inputs.rules()

    def test_preserves_resource_tables_and_original_lookup_order(self):
        from fontTools.ttLib import TTFont

        for role, name in inputs.ROLES.items():
            with (self.subTest(role=role),
                  TTFont(BytesIO(self.original[name]), lazy=True) as a,
                  TTFont(BytesIO(self.derived[name]), lazy=True) as b):
                self.assertEqual(a.reader.tables.keys(), b.reader.tables.keys())
                for table in a.reader.tables.keys() - {"GSUB", "head"}:
                    self.assertTrue(a.reader[table] == b.reader[table], f"{table} 表变化")
                self.assertEqual(a.reader["head"][:8], b.reader["head"][:8])
                self.assertEqual(a.reader["head"][12:], b.reader["head"][12:])

                # 从试验表摘掉新增项后，原始特性及查找重建为同一序列。
                original = a["GSUB"].table
                rebuilt = b["GSUB"].table
                ccmp = next(r.Feature for r in original.FeatureList.FeatureRecord if r.FeatureTag == "ccmp")
                anchor = min(ccmp.LookupListIndex)
                order = [*range(anchor), *range(anchor + 1, original.LookupList.LookupCount + 1)]
                rebuilt.LookupList.subset_lookups(order)
                rebuilt.FeatureList.subset_lookups(order)
                self.assertTrue(a.getTableData("GSUB") == b.getTableData("GSUB"), "正式查找未原样恢复")

    def test_build_is_deterministic(self):
        from build_faces import build_face

        for role, name in inputs.ROLES.items():
            with self.subTest(role=role):
                original = self.original[name]
                reverse = dict(reversed(tuple(self.mappings[role].items())))
                self.assertEqual(build_face(original, {}), original)
                self.assertTrue(build_face(original, reverse) == self.derived[name])

    def test_all_frozen_cases_against_original_pixels(self):
        from d1_context import bind, bind_game, font_handle, renderer

        sdl, ttf = bind_game(inputs.GAME)
        bind(ttf, "TTF_SetFontStyle", None, c_void_p, c_int)
        self.assertEqual(ttf.TTF_Init(), 0)
        self.addCleanup(ttf.TTF_Quit)
        draw = renderer(sdl, ttf)
        reference, equivalent = tallinn_reference(self.original[inputs.ROLES["Score"]])
        self.assertEqual(len(equivalent), len(NORDLAND))

        for role, name in inputs.ROLES.items():
            for size in BASE_SIZES[role]:
                for scale in inputs.SCALES:
                    with ExitStack() as stack:
                        px = size * scale // 100
                        before, after, witness = [stack.enter_context(font_handle(sdl, ttf, data, px))
                                                  for data in (self.original[name], self.derived[name], reference)]
                        plain_nordland = ()
                        for style in (0, 8):
                            for font in (before, after, witness):
                                ttf.TTF_SetFontStyle(font, style)
                            for source, target in self.mappings[role].items():
                                with self.subTest(role=role, px=px, strike=bool(style), source=source):
                                    got = draw(after, source)
                                    nord = source == "Destroy " + NORDLAND
                                    expected = draw(witness, equivalent) if nord else draw(before, target)
                                    self.assertEqual(got, expected)
                                    self.assertNotEqual(got, draw(before, source))
                                    if nord and size == 15:
                                        width = TALLINN_WIDTHS[scale]
                                        self.assertEqual(len(got[0]), width)
                                        if style == 0:
                                            plain_nordland = got
                                        else:
                                            rows = [a for a, b in zip(got, plain_nordland, strict=True) if a != b]
                                            self.assertEqual(rows, [b"\xff" * width])
                                    for text in (target, " " + source, "X" + source, source + "A营", source.swapcase()):
                                        self.assertEqual(draw(after, text), draw(before, text), text)


if __name__ == "__main__":
    unittest.main()
