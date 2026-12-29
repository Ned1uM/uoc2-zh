"""同场景四套测量。仅使用本地资源，测试不写文件。"""
import unittest

from p3_shared import open_env, PROFILES, SCALES
import p3_panels as p


def margin(row, profile):
    m = row["metrics"][profile]
    return m["limit"]-m["used"]


class PanelComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = cls.enterClassContext(open_env())
        cls.rows, cls.stats = p.collect(cls.env)
        cls.mid = [r for r in cls.rows if r["scale"] == 150]

    def test_coverage(self):
        pairs = {(r["key"], r["control"]) for r in self.env.layouts if r["group"] == "panels"}
        self.assertEqual((len(pairs), self.stats["keys"], self.stats["controls"]), (2925, 1377, 10))
        self.assertEqual(self.stats["conditional_inputs"]["visible_by_level"],
                         dict.fromkeys(("classic", "normal", "easy", "hard"), 2810))
        for scale in SCALES:
            self.assertEqual({(r["key"], r["control"]) for r in self.rows if r["scale"] == scale}, pairs)
        self.assertEqual(self.stats["profile_checks"], 4*self.stats["checks_before_grouping"])
        self.assertGreater(self.stats["checks_before_grouping"], len(self.rows))
        self.assertEqual({r["key"] for r in self.rows if r.get("template_only")}, {"id_sheet_not_defined"})
        self.assertEqual(set(self.stats["conditional_inputs"]["literals"]), {"Rout Army Group North"})

    def test_representatives(self):
        # 同为正余量时第二行被合并。第五行保留另一种越界组合，后三行保留官中和精校的增减关系。
        samples = p.Samples(150)
        inputs = [(1, 4, 4, 4), (4, 1, 4, 4), (4, 4, -2, 4), (4, 4, 4, -2), (4, 4, -1, -1),
                  (4, -4, -3, 4), (4, -2, -2, 4), (4, -1, -2, 4)]
        for i, values in enumerate(inputs):
            metrics = {k: dict(text=str(i), used=10, limit=10+d)
                       for k, d in zip(PROFILES, values, strict=True)}
            samples.add("k", p.SCORE, "测试", metrics, dict(source=str(i), evidence="model"), note="")
        kept = samples.final()
        self.assertEqual({int(row["source"]) for row in kept}, set(range(len(inputs)))-{1})
        for row in kept:
            self.assertEqual({m["text"] for m in row["metrics"].values()}, {row["source"]})
            self.assertEqual(tuple(margin(row, v) for v in PROFILES), inputs[int(row["source"])])

    def test_name_and_deadline(self):
        key = "id_objective_name_brief_Krasnoarmeyskoye"
        inverse = next(r for r in self.mid if r["control"] == p.DEADLINE and
                       r["scene"] == "don/gallop" and r["objective_key"] == key)
        name = next(r for r in self.mid if r["control"] == p.PRIMARY and r["key"] == key and
                    r["scene"] == inverse["scene"] and r["deadline"] == inverse["deadline"]
                    and r["state"] == inverse["state"])
        self.assertEqual((inverse["turn"], inverse["deadline"]), (1, 5))
        self.assertEqual(inverse["metrics"]["base"]["limit"], -9)
        self.assertEqual(margin(name, "base"), -123)
        self.assertEqual(margin(name, "enhanced"), 4)
        self.assertEqual(len({inverse["metrics"][k]["used"] for k in PROFILES}), 4)
        for profile in PROFILES:
            self.assertEqual(margin(name, profile), margin(inverse, profile))
            self.assertEqual(inverse["metrics"][profile]["text"], self.env.tr("id_sheet_turn", profile, 5))

    def test_independent_sides(self):
        for row in self.mid:
            self.assertEqual(tuple(row["metrics"]), PROFILES)
            for profile, m in row["metrics"].items():
                available = 349 if profile=="enhanced" else 337
                cid = row["control"]
                if cid in (p.BONUS, p.PRIMARY, p.DESCRIPTION):
                    self.assertEqual(m["limit"] + m["rail"] + m.get("side_px", 0), available)
                elif cid == p.SCORE:
                    self.assertEqual(m["limit"]+m["side_px"]+m["value_px"], available)
                elif cid in (p.DEADLINE, p.VALUE):
                    self.assertEqual(m["limit"]+m["name_px"]+m["value_px"]+m["rail"], available)
                elif cid == p.TOTAL:
                    self.assertEqual(m["limit"]+m["side_px"]+m["gap"], available)
                    self.assertEqual(m["gap"], 4 if m["side"] else 0)
        for profile in PROFILES:
            report = self.stats["profiles"]["150"]["versions"][profile]
            self.assertEqual(report["icon_gap_min"], 1)
            self.assertLessEqual(report["award_max_px"]+report["award_x"], report["bonus_rect"])

    def test_score_and_descriptions(self):
        score = next(r for r in self.mid if r["control"] == p.SCORE and r["strike"]
                     and r["metrics"]["base"]["text"].startswith("Keep "))
        self.assertEqual(score["evidence"], "model")
        for profile, m in score["metrics"].items():
            text = "Keep "+self.env.tr(score["key"], profile)+" Alive"
            self.assertEqual(m["text"], text)
            self.assertEqual(m["used"], self.env.pxwidth(p.SCORE, 150, profile, text, strike=True))
            self.assertEqual(m["side"], "")
        for row in (r for r in self.mid if r["control"] == p.DESCRIPTION):
            if row["key"] == "id_sheet_take_by":
                self.assertGreater(row["args"][0], 0)
            if "阈值" in row["state"]:
                self.assertEqual(row["evidence"], "model")
                self.assertEqual(abs(row["args"][0]-row["args"][1]), 1)
            for k, m in row["metrics"].items():
                self.assertEqual(m["text"], self.env.tr(row["key"], k, *row["args"]))

    def test_nordland(self):
        key = "id_objective_name_brief_Clear_out_SS__Nordland_"
        for scale, original, enhanced in ((100,-163,1), (150,-231,3), (200,-327,2)):
            named = [r for r in self.rows if r["key"]==key and r["scale"]==scale]
            self.assertEqual(min(margin(r, "base") for r in named if r["control"]==p.SCORE), original)
            self.assertEqual(min(margin(r, "enhanced") for r in named if r["control"]==p.BONUS), enhanced)


if __name__ == "__main__":
    unittest.main()
