"""Independent checks on the exported files. Use the release ZIP, not a previous HTML preview."""
from collections import Counter, defaultdict
import csv
from hashlib import sha256
import json
import unittest
from zipfile import ZipFile

import build
from e1_inputs import BASE, HERE, load_packages, read_trace, yaml, probe


def table(name):
    with (HERE/name).open(encoding="utf-8-sig",newline="") as f:
        rows = list(csv.DictReader(f))
    if name in ("branches.csv","unresolved.csv"):
        for row in rows:
            for key, value in row.items():
                row[key] = value.replace(r"\n","\n").replace(r"\r","\r")
    return rows


def data(name):
    return json.loads((HERE/name).read_bytes())


class Crosswalk(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = table("branches.csv")
        cls.numbers = {int(r["n"]):r for r in cls.rows if r["n"]}
        cls.controls = data("controls.json")
        cls.summary = data("summary.json")
        cls.profiles = data("profiles.json")
        cls.routes = defaultdict(set)
        cls.all_routes = table("bindings.csv")
        for r in cls.all_routes:
            if r["confidence"]=="确认":
                cls.routes[r["key"]].add(r["control"])

    def ids(self,n):
        return self.routes[self.numbers[n]["key"]]

    def test_stable_leaf_text_number_and_line(self):
        with ZipFile(BASE) as file:
            content = file.read(probe.MEMBER)
        root = yaml.load(content, Loader=yaml.CSafeLoader)
        lines = content.decode("utf-8-sig").splitlines()
        paths = set()
        for r in self.rows:
            k,b = r["key"],r["branch"]
            self.assertEqual(root[k][b] if b else root[k],r["text"])
            prop = json.loads("{"+lines[int(r["line"])-1]+"}")
            self.assertEqual(prop,{b or k:r["text"]})
            self.assertNotIn((k,b),paths)
            paths.add((k,b))
        self.assertEqual(len(paths),16851)
        self.assertEqual({k for k,_ in paths},set(root))
        self.assertEqual(len(root),16796)
        self.assertEqual(set(self.numbers),set(range(1,16842)))
        self.assertEqual(Counter(r["kind"] for r in self.rows),{"英中":16805,"中文独有":36,"补缺":10})
        extra = [r for r in self.rows if not r["n"]]
        self.assertEqual(len(extra),10)
        self.assertTrue(all(r["kind"]=="补缺" and self.routes[r["key"]] for r in extra))

    def test_reference_integrity(self):
        old, _ = read_trace()
        ref = data("references.json")
        self.assertEqual(ref["files"],old["files"])
        self.assertEqual(ref["hits"],{k:v["hits"] for k,v in old["keys"].items() if v["hits"]})
        self.assertEqual(len(ref["manual"]),5)
        self.assertEqual(sum(self.summary["no_trace_by_key"].values()),1153)
        self.assertEqual(len(ref["hits"]),15643)

    def test_no_orphans_and_evidence_levels(self):
        styles={r["control"]:r for r in table("controls.csv")}
        self.assertEqual(set(styles),set(self.controls))
        for cid,v in self.controls.items():
            if v.get("parent"):
                self.assertIn(v["parent"],self.controls)
            self.assertEqual(styles[cid]["font_file"],v.get("font_file") or "")
        keys = {r["key"] for r in self.rows}
        candidates = defaultdict(set)
        for b in self.all_routes:
            self.assertIn(b["key"],keys)
            self.assertIn(b["control"],styles)
            self.assertTrue(b["source"] and b["condition"])
            self.assertIn(b["confidence"],{"确认","候选"})
            if b["confidence"]=="候选":
                candidates[b["key"]].add(b["control"])
        for r in self.rows:
            k = r["key"]
            self.assertEqual(int(r["confirmed"]),len(self.routes[k]))
            self.assertEqual(int(r["candidates"]),len(candidates[k]-self.routes[k]))
            state = ("已定位" if self.routes[k] else "候选" if candidates[k] else
                     "仅引用" if int(r["references"]) else "未定位")
            self.assertEqual(r["state"],state)
            self.assertEqual(bool(r["reason"]),state!="已定位")
        self.assertEqual(table("unresolved.csv"),[r for r in self.rows if r["state"]!="已定位"])
        self.assertEqual(self.summary["by_branch"],Counter(r["state"] for r in self.rows))
        self.assertEqual(sum(map(len,self.routes.values())),self.summary["confirmed_pairs"])
        self.assertEqual(sum(len(self.routes[r["key"]]) for r in self.rows),self.summary["confirmed_branch_pairs"])

    def test_plural_and_format(self):
        groups = defaultdict(dict)
        for r in self.rows:
            if r["branch"]:
                groups[r["key"]][r["branch"]] = r["text"]
                self.assertTrue(self.routes[r["key"]])
        self.assertEqual((len(groups),sum(map(len,groups.values()))),(22,77))
        self.assertTrue(all("default" in g and len(set(g.values()))==1 for g in groups.values()))
        self.assertEqual(self.numbers[9711]["params"],"{:%b %d, %Y}")
        self.assertEqual(build.params("{{x}} {0:>4} {unit!r} {}"),"{0:>4} {unit!r} {}")

    def test_ui08_and_tutorial_routes(self):
        c=self.controls
        self.assertIn("briefing#dispatch",self.ids(7894))
        self.assertNotIn("campaign_sidebar_game#situation",self.ids(7894))
        self.assertEqual(self.ids(7895),{"briefing#situation","campaign_sidebar_game#situation","main_dialog_new_game#situation"})
        for node,w in (("briefing#situation",666),("campaign_sidebar_game#situation",414),
                       ("tutorial_scripted#main_text",345),("tutorial_scripted#main_text@campaign",285)):
            self.assertEqual(c[node]["natural_wrap_width"],w)
            self.assertIsNone(c[node]["available_width"])
        self.assertEqual(self.ids(8990),{"tooltip_milestone#super_text"})
        self.assertIn("tooltip_card#footer_text",self.ids(9247))
        self.assertFalse(self.summary["live_game_tested"] or self.summary["full_text_measured"])

    def test_hq_same_translation_and_campaign_filter(self):
        c=self.controls["hq_sheet#hq_name"]
        self.assertEqual((c["size"],c["px"],c["layout_width"]),(20,30,228))
        self.assertEqual(c["font_file"],"assets/fonts/NotoSerifCJKsc-Bold.otf")
        self.assertFalse(c.get("enhanced"))
        self.assertEqual(self.numbers[4190]["text"],self.numbers[4197]["text"])
        self.assertNotIn("hq_sheet#hq_name",self.ids(4190))
        self.assertIn("hq_sheet#hq_name",self.ids(4197))
        self.assertNotIn("campaign_sidebar_game#hq_name_label",self.ids(4197))
        self.assertEqual(data("evidence.json")["sources"]["context"]["deployed_hqs"],2028)
        self.assertFalse(any(b["confidence"]=="确认" and "campaign_ctrl.pyc:1452" in b["source"] for b in self.all_routes))

    def test_role_sensitive_routes(self):
        armor = "tooltip_hq_menu_step#armor_text"
        self.assertNotIn(armor,self.routes["id_italian_name_brief"])
        self.assertIn(armor,self.routes["id_german_name_brief"])
        self.assertIn("tooltip_hq_menu_step#infantry_text",self.routes["id_italian_name_brief"])
        self.assertEqual(self.routes["id_card_no_recoup"],{"card:face_down_free#cost"})
        self.assertIn("map:combat#message_font",self.routes["idp_msg_combat_kia"])
        self.assertIn("message#text_content",self.routes["idp_n_enemy_units_located"])
        self.assertIn("transient_ding#text_content@positive",self.routes["id_enroute_units_available"])
        self.assertIn("banner#large_text@action",self.routes["id_air_attack_view"])
        self.assertIn("banner#large_text",self.routes["id_enroute_unit_info_view"])
        self.assertEqual(len(self.routes["id_press_any_key"]),3)
        self.assertIn("tooltip_hq_menu_spec#bullet",self.routes["id_super_tooltip_spec_flags_lci_special_bullet_1"])
        self.assertTrue(all(v.get("source") for k,v in self.controls.items() if k.startswith("cinematic:")))
        self.assertTrue(any(k.endswith("#text_sub") and v.get("paired_key") for k,v in self.controls.items()))

    def test_enhanced_reuse_and_no_assumed_width(self):
        d1=self.profiles["d1_by_key"]
        self.assertEqual(len(d1),6399)
        self.assertEqual(len({v["id"] for v in d1.values()}),5412)
        pairs={(v["id"],t) for v in d1.values() for source in ("direct","conditional") for t in v[source].split()}
        self.assertEqual(len(pairs),10631)
        self.assertEqual(d1[self.numbers[13556]["key"]]["size"],14)
        self.assertFalse(self.ids(16800))
        self.assertIn("sheet:unit#unit_font",self.ids(15397))
        self.assertEqual(self.controls["sheet:enroute_unit#unit_font"]["px"],44)
        self.assertEqual(self.controls["sheet:unit#unit_font"]["px"],33)
        self.assertEqual(self.ids(9925),{"sheet:objective#deadline","sheet:score#objective_font_turns"})
        primary = self.controls["sheet:objective#objective_font"]
        self.assertEqual((primary["width"],primary["enhanced"]["width"]),(255,267))
        self.assertIsNone(primary["available_width"])
        self.assertIn("sheet:objective#objective_font",self.ids(5947))
        self.assertEqual(len(self.profiles["d2_panel_examples"]),651)
        _,enhanced=load_packages()
        self.assertEqual({v["enhanced"]["font_file"] for v in self.controls.values() if v.get("enhanced") and
                          v["enhanced"]["font_file"].endswith(".ttf")},{k for k in enhanced if k.endswith(".ttf")})

    def test_manifest_and_embedded_index(self):
        sigs=data("sha256.json")
        self.assertEqual(len(sigs),10)
        for f,signature in sigs.items():
            self.assertEqual(sha256((HERE/f).read_bytes()).hexdigest(),signature)
        view = (HERE/build.VIEW).read_text("utf-8")
        before,after=(HERE/"index.template.html").read_text("utf-8").split("/*E1_DATA*/")
        self.assertTrue(view.startswith(before) and view.endswith(after))
        payload=view[len(before):-len(after)]
        self.assertNotIn("<",payload)
        index=json.loads(payload)
        self.assertEqual(index["summary"],self.summary)
        self.assertEqual(index["refs"],data("references.json"))
        self.assertEqual(index["controls"],self.controls)
        self.assertEqual(index["profiles"],self.profiles["d1_by_key"])
        self.assertEqual(index["examples"],self.profiles["d2_panel_examples"])
        self.assertEqual([r["text"] for r in index["rows"]],[r["text"] for r in self.rows])
        self.assertEqual([[k,*b] for k,v in index["bindings"].items() for b in v],
                         [list(b.values()) for b in self.all_routes])


if __name__=="__main__":
    unittest.main()
