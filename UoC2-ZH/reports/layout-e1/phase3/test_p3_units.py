"""Validate the comparative probes against the frozen D1 and stock unit drawers."""

from collections import defaultdict
import ctypes as ct
import unittest

from p3_shared import PROFILES, open_env
from p3_units import collect


LONG = "id_unit_name_brief_17_dot__SS_minus_PzGr__singlequote_GvB_singlequote_"
PREFIXED = "id_unit_name_brief_FR_Sortavala_1"
ORDINARY = "sheet:unit#unit_font"
INCOMING = "sheet:enroute_unit#unit_font"


class Color(ct.Structure):
    _fields_ = [(field,ct.c_uint8) for field in "rgba"]


class Surface(ct.Structure):
    _fields_ = [
        ("flags",ct.c_uint32),("format",ct.c_void_p),("width",ct.c_int),("height",ct.c_int),
    ]


class UnitLayoutTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = open_env()
        cls.env = ctx.__enter__()
        cls.addClassCleanup(ctx.__exit__,None,None,None)
        cls.rows,cls.stats = collect(cls.env)
        cls.index = defaultdict(list)
        for row in cls.rows:
            cls.index[row["key"],row["control"],row["scale"]].append(row)

    def test_all_records_are_confirmed_controls_and_unique_by_state(self):
        confirmed = {(item["key"],item["control"]) for item in self.env.bindings if item["confidence"] == "确认"}
        ids = {(r["key"],r["control"],r["scale"],r["state"]) for r in self.rows}
        self.assertEqual(len(ids),len(self.rows))
        self.assertTrue(all((r["key"],r["control"]) in confirmed for r in self.rows))
        self.assertTrue(all(tuple(r["metrics"]) == PROFILES for r in self.rows))
        self.assertTrue(all(r["source"] and r["state"] for r in self.rows))
        self.assertEqual(self.stats["d1_keys_with_only_candidate_unit_title"],554)

    def test_frozen_pairs_and_later_deployment_stay_distinct(self):
        self.assertEqual((self.stats["frozen_keys"],self.stats["frozen_titles"],self.stats["frozen_pairs"]),(6399,5412,10631))
        counts = self.stats["counts"]
        self.assertEqual((counts["unit_titles"],counts["unit_frozen_pairs"]),(5480,8493))
        self.assertEqual((counts["enroute_unit_titles"],counts["enroute_unit_frozen_pairs"]),(1505,1733))
        conditioned = [r for r in self.rows if r.get("conditional") and r["scale"] == 150 and r["control"] == ORDINARY]
        self.assertEqual(len(conditioned),365)
        self.assertTrue(all(r["evidence"] == "bound" and r["control"] == ORDINARY for r in conditioned))
        self.assertTrue(all(not p["direct"] for r in conditioned for p in r["paired_types"]))
        subtitle, = self.index["id_ger_inf3_dlc9_brief","sheet:enroute_unit#unit_type_font",150]
        self.assertTrue(subtitle["conditional"])
        self.assertIn("冬季步兵",subtitle["state"])

    def test_title_is_two_design_lines_without_truncation(self):
        row, = self.index[LONG,ORDINARY,150]
        m = row["metrics"]
        self.assertEqual(row["evidence"],"bound")
        self.assertEqual(m["base"]["limit"],354)
        self.assertGreater(m["base"]["used"],m["base"]["limit"])
        self.assertEqual(m["enhanced"]["text"],m["base"]["text"])
        self.assertEqual("".join(m["enhanced"]["lines"]),m["base"]["text"])
        self.assertEqual(len(m["enhanced"]["lines"]),2)
        self.assertGreater(m["enhanced"]["ink_review"]["frame"],0)
        self.assertEqual(row["paired_types"][0]["key"],"id_ss_pzgr_42_brief")
        self.assertIn("未扣模型",m["en"]["limit_basis"])

    def test_enroute_is_inner_200_at_all_outer_scales(self):
        rows = [self.index[LONG,INCOMING,i][0] for i in (100,150,200)]
        self.assertTrue(all(r["scale_applied"] == 200 for r in rows))
        self.assertTrue(all(r["metrics"] == rows[0]["metrics"] for r in rows))
        self.assertEqual(rows[1]["viewport"],dict(canvas=[640,980],image=[480,735],viewport=[480,682],
                                                 source_bounds=[0,0,640,909]))
        self.assertEqual(rows[1]["metrics"]["enhanced"]["font_px"],44)

    def test_prefixed_original_glyph_bearing_matches_actual_sdl_surface(self):
        row, = self.index[PREFIXED,ORDINARY,150]
        metric = row["metrics"]["enhanced"]
        self.assertTrue(metric["prefixed_space"])
        raster = self.env.raster
        face = raster.handle(metric["font"],metric["font_px"])
        left,space = ct.c_int(),ct.c_int()
        raster.ttf.TTF_GlyphMetrics(face,ord(metric["text"][0]),ct.byref(left),None,None,None,None)
        raster.ttf.TTF_GlyphMetrics(face,ord(" "),None,None,None,None,ct.byref(space))
        render = raster.ttf.TTF_RenderUTF8_Shaded
        render.argtypes = ct.c_void_p,ct.c_char_p,Color,Color
        render.restype = ct.POINTER(Surface)
        free = raster.sdl.SDL_FreeSurface
        free.argtypes,free.restype = (ct.c_void_p,),None
        src = render(face,(" "+metric["text"]).encode(),Color(255,255,255,255),Color(0,0,0,255))
        self.assertTrue(src)
        try:
            self.assertEqual(src.contents.width-left.value-space.value,metric["used"])
        finally:
            free(src)

    def test_experience_and_movement_recompute_same_row_in_each_language(self):
        states = self.index["id_sheet_experience","sheet:unit#exp_font",150]
        row = next(r for r in states if r["state"].startswith("经验 0 "))
        m = row["metrics"]
        self.assertEqual((m["base"]["row_limit"],m["base"]["limit"]),(337,234))
        self.assertEqual(m["base"]["icon_px"],33.75)
        self.assertNotEqual(m["base"]["limit"],m["en"]["limit"])
        self.assertEqual(m["en"]["row_text"],["Experience:","0","green"])
        row = next(r for r in self.rows if r["control"] == "sheet:unit#movement_value_font" and r["scale"] == 150)
        self.assertTrue(all(m["strike"] and len(m["row_text"]) == 2 and m["icon_px"] > 0 for m in row["metrics"].values()))

    def test_reuses_actual_parameter_case_and_keeps_incoming_condition(self):
        key = "idp_sheet_out_of_supply_n_turns"
        ordinary = self.index[key,"sheet:unit#exp_font",150]
        enroute = self.index[key,"sheet:enroute_unit#exp_font",150]
        self.assertEqual({r["case_id"] for r in ordinary},{r["case_id"] for r in enroute})
        self.assertTrue(all(r["path"] == key+"/default" for r in ordinary+enroute))
        enroute_one = next(r for r in enroute if r["state"].endswith("2/3"))
        self.assertEqual(enroute_one["evidence"],"model")
        self.assertEqual(enroute_one["metrics"]["en"]["text"],"Out of supply: 1 Turn")
        self.assertEqual(enroute_one["metrics"]["official"]["text"],"补给不足：1回合")
        self.assertEqual(enroute_one["metrics"]["base"]["text"],"缺乏补给：1 回合")


if __name__ == "__main__":
    unittest.main()
