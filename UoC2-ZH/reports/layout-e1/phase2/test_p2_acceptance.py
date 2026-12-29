"""独立核对本轮成品、正式源、跨语种实参与几何。只读，无游戏窗口。"""
from collections import Counter
import base64
import csv
import gzip
from hashlib import sha256
import json
import re
import unittest

from p2_shared import E1,HERE,open_env
from p2_build import VIEW,PACK,provenance


def read(name):
    return json.loads((HERE/name).read_bytes())


def records(name):
    with (HERE/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        context=open_env()
        cls.env=context.__enter__()
        cls.addClassCleanup(context.__exit__,None,None,None)
        cls.data=json.loads(gzip.decompress((HERE/PACK).read_bytes()))
        cls.cases=cls.data["cases"]
        cls.layouts=cls.data["layouts"]
        cls.primary=[r for r in cls.layouts if r["scale"]==150]
        cls.stats=cls.data["summary"]

    def test_files_and_viewer(self):
        sums=read("sha256.json")
        self.assertEqual(len(sums),8)
        for f,digest in sums.items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),digest,f)
        before,after=(HERE/"viewer.template.html").read_text("utf8").split("/*P2_DATA*/")
        html=(HERE/VIEW).read_text("utf8")
        self.assertTrue(html.startswith(before) and html.endswith(after))
        self.assertEqual(base64.b64decode(json.loads(html[len(before):-len(after)]),validate=True),(HERE/PACK).read_bytes())
        self.assertEqual(self.stats,read("summary.json"))
        self.assertEqual(len(records("arguments.csv")),len(self.cases))
        self.assertEqual(len(records("runs.csv")),len(self.data["spans"]))
        self.assertEqual(len(records("widths-150.csv")),len(self.primary))
        self.assertFalse(self.stats["live_game_tested"] or self.stats["full_text_measured"] or self.stats["shipped_changes"])

    def test_crosswalk_and_reporting(self):
        confirmed={(r["key"],r["control"]) for r in self.env.bindings if r["confidence"]=="确认"}
        self.assertEqual({c for _,c in confirmed},{r["control"] for r in records("controls.csv")})
        self.assertEqual(len(records("controls.csv")),1080)
        sampled=set()
        for r in self.layouts:
            self.assertTrue(r["source"] and r["state"])
            self.assertIn(r["control"],self.data["controls"])
            for k in provenance(r):
                self.assertIn((k,r["control"]),confirmed)
            if r["width"] is not None:
                self.assertEqual(r["width"],r["row_width"]-r["reserved"])
                self.assertLessEqual(0,r["width"])
                if r["scale"]==150 and r["evidence"]=="replay":
                    sampled.add(r["control"])
        cov=self.stats["coverage"]
        self.assertEqual(cov["first_stage"]["branches"],931)
        self.assertEqual(cov["sampled"]["controls"],len(sampled))
        self.assertEqual(cov["layout_rows"],len(self.layouts))
        self.assertEqual(sum(cov["controls_by_status"].values()),1080)
        self.assertEqual(Counter(r["scale"] for r in self.layouts),{s:len(self.primary) for s in (100,150,200)})

    def test_official_templates_and_original_types(self):
        data=self.env
        for row in data.rows.values():
            if not row["params"]:
                continue
            for lang in ("text","official","en"):
                if lang=="en" and row["kind"]=="中文独有":
                    continue
                v=data.values[lang][row["key"]]
                branch=row["branch"]
                if branch:
                    v=v[int(branch) if lang=="en" and branch.isdigit() else branch]
                self.assertEqual(v,row[lang])
        actual=[c for c in self.cases if c["evidence"] not in ("probe","unresolved")]
        self.assertEqual(len({c["key"] for c in actual}),181)
        for c in actual:
            for lang,t in c["translations"].items():
                self.assertIn(t["status"],("ok","unused"))
                self.assertNotIn("ERR:",t["result"])
                if lang=="en":
                    self.assertIsNone(re.search("[一-鿿]",t["result"]),c["key"])
        self.assertTrue(any(c["key"]=="id_date" and c["types"]==["date"] for c in actual))
        self.assertEqual({c["translations"]["en"]["result"] for c in actual if c["key"]=="id_transient_message_reorg"},
                         {"+3 Soviet infantry available in: 1 TURN","+3 Soviet infantry available in: 2 TURNS"})

    def test_plural_selection_is_not_inferred_from_spelling(self):
        probes=[c for c in self.cases if c["evidence"]=="probe"]
        self.assertEqual(len(probes),110)
        real={c["path"] for c in self.cases if c["evidence"]!="probe" and c["path"]}
        self.assertEqual(len({c["path"] for c in probes}-real),55)
        for c in probes:
            self.assertEqual(c["translations"]["text"]["branch"],"default" if c["types"][0]=="int" else c["args"][0])
        ex=[c for c in probes if c["key"]=="idp_n_turns" and str(c["args"][0])=="1"]
        self.assertEqual({c["translations"]["en"]["result"] for c in ex},{"1 turn","1 turns"})
        self.assertEqual({c["translations"]["text"]["result"] for c in ex},{"1 回合"})
        self.assertFalse({r["id"] for r in self.data["spans"]} & {c["id"] for c in probes})

    def test_native_sdl_against_historical_rows(self):
        # No expected width is derived from the new D2 panel collector.
        examples=json.loads((E1/"profiles.json").read_bytes())["d2_panel_examples"]
        checked=Counter()
        for r in examples:
            field="sheet:score#objective_font_turns" if "score" in r["control"] else "sheet:objective#deadline"
            for term in ("score","suffix"):
                if r[term]:
                    self.assertEqual(self.env.width(field,r["scale"],True,r[term]),r[term+"_px"])
                    checked[field]+=1
        self.assertEqual(sum(checked.values()),378)
        self.assertEqual([self.env.style("tooltip_difficulty#bullet",s)["width"] for s in (100,150,200)],[280,420,560])
        self.assertEqual([self.env.width("sheet:objective#objective_font",150,x,"克拉斯诺格瓦尔杰伊斯克")
                          for x in (False,True)],[264,180])

    def test_composed_messages(self):
        grouped=[r for r in self.primary if r["group"]=="combined"]
        theater,=[r for r in grouped if r["args"]==[1,1]]
        self.assertEqual((theater["run_px"],theater["width"],len(theater["lines"])),(506,300,2))
        self.assertEqual("".join(self.env.lookup(k,1) for k in theater["keys"]),theater["sample"])
        self.assertEqual(len([r for r in grouped if r["control"]=="briefing#goodies"]),14)
        q=[r for r in self.primary if r["group"]=="notifications" and r["control"]=="message#text_content"]
        self.assertGreater(len(q),10)
        for r in q:
            self.assertIsNone(r["width"])
            self.assertEqual(r["icon"],57)
            self.assertEqual(r["row_width"],max(330,r["run_px"]+57))
        c=next(c for c in self.cases if c["key"]=="id_combat_sheet_defender_suppression_reason" and c.get("joined_keys"))
        self.assertIn("堡垒, 森林",c["translations"]["text"]["result"])
        self.assertIn([313],[r["base"] for r in self.data["spans"] if r["id"]==c["id"] and r["scale"]==150])

    def test_shortcuts_and_fixed_columns(self):
        rows=[r for r in self.primary if r["control"]=="game_main_menu#menu_item"]
        self.assertEqual({r["shortcut_sample"] for r in rows if r["state"].startswith("原版默认") and r["shortcut_sample"]},
                         {"ctrl-S","ctrl-shift-S","ctrl-B"})
        self.assertTrue(all(r["width"] is None and r["evidence"]=="model" for r in rows))
        for q in (r for r in self.layouts if r["group"]=="hq"):
            self.assertEqual(q["width"],{100:152,150:228,200:304}[q["scale"]])
            self.assertEqual(q["reserved"],q["cp_remaining"]+q["cp_total"]+q["spacing"])
        self.assertEqual(read("evidence.json")["details"]["hq"]["distinct_cp_pairs"],55)

    def test_unit_fractional_icon_net(self):
        single=[r for r in self.primary if r["control"]=="sheet:unit#exp_font" and r.get("kind")=="supply"]
        self.assertEqual({(r["row_width"],r["icon_px"],r["width"]) for r in single},
                         {(337,21.75,315),(337,36.0,295)})
        for row in self.layouts:
            if row["group"]=="unit" and row["control"].startswith("sheet:enroute_unit#"):
                self.assertEqual(row["scale_applied"],200)
                self.assertEqual(row["row_width"],448)
