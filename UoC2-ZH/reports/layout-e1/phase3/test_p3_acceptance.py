"""Cross-check the actual deliverables without loading the generator or any game code."""
from collections import Counter, defaultdict
from pathlib import Path
import base64
import csv
import gzip
import hashlib
import json
import unittest

ROOT=Path(__file__).resolve().parent
PROFILES=("en","official","base","enhanced")
ISSUES={"超宽","超出上界","孤立标点","截行"}


def table(name):
    with (ROOT/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def as_cell(value):
    return "" if value is None else str(value).replace("\r",r"\r").replace("\n",r"\n")


def unpack(data):
    return json.loads(gzip.decompress(base64.b64decode(data,validate=True)))


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.summary=json.loads((ROOT/"summary.json").read_bytes())
        cls.evidence=json.loads((ROOT/"evidence.json").read_bytes())
        html=(ROOT/"排版风险扫描.html").read_text(encoding="utf8")
        left,right=(ROOT/"viewer.template.html").read_text(encoding="utf8").split("/*P3_DATA*/")
        if not (html.startswith(left) and html.endswith(right)):
            raise ValueError("查看器模板与成品不同步")
        cls.data=json.loads(html[len(left):-len(right)])
        cls.index=unpack(cls.data["index"])
        cls.leaves={x["path"]:x for x in cls.index["rows"]}
        cls.numbers={x["n"]:x for x in cls.leaves.values() if x["n"]}
        cls.positions=table("positions.csv")

    def test_hashes_and_scope(self):
        pins=json.loads((ROOT/"sha256.json").read_bytes())
        self.assertEqual(set(pins),{"排版风险扫描.html","summary.json","branches.csv","positions.csv",
                                   "risks-150.csv","records.jsonl.gz","evidence.json"})
        for file,digest in pins.items():
            self.assertEqual(hashlib.sha256((ROOT/file).read_bytes()).hexdigest(),digest)
        self.assertEqual(self.summary,self.index["summary"])
        self.assertFalse(self.summary["live_game_tested"] or self.summary["modified_game"])
        self.assertEqual((self.summary["build"],self.summary["base"],self.summary["enhanced"]),
                         (25892462,"v1.5.3","v1.1.0"))
        self.assertEqual(len(self.evidence["latin"]),16)
        self.assertEqual(self.evidence["groups"]["panels"]["profile_checks"],940824)
        self.assertEqual(self.evidence["groups"]["units"]["frozen_pairs"],10631)

    def test_inventory_including_unmeasured_and_candidates(self):
        leaves=table("../branches.csv")
        report=table("branches.csv")
        self.assertEqual((len(leaves),len(report),len(self.leaves),len(self.numbers)),(16851,16851,16851,16841))
        good,other=defaultdict(set),defaultdict(set)
        for b in table("../bindings.csv"):
            (good if b["confidence"]=="确认" else other)[b["key"]].add(b["control"])
        expected=set()
        for old,new in zip(leaves,report,strict=True):
            key=old["key"]
            path=key+("/"+old["branch"] if old["branch"] else "")
            self.assertEqual(new["path"],path)
            x=self.leaves[path]
            for field in ("state","reason","text","module","key","en","official","branch"):
                self.assertEqual(old[field],as_cell(x[field]))
            self.assertEqual(x["controls"],sorted(good[key]))
            self.assertEqual(x["candidates"],sorted(other[key]-good[key]))
            self.assertEqual(x["scope"]["150"],new["basis150"])
            for c in x["controls"]+x["candidates"]:
                expected.add((path,c,"确认" if c in good[key] else "候选"))
        actual={(x["path"],x["control"],x["binding"]) for x in self.positions}
        self.assertEqual(len(actual),len(self.positions))
        self.assertEqual(actual,expected)
        self.assertEqual(sum(x[2]=="确认" for x in actual),38921)
        self.assertEqual(set(self.index["controls"]),{x[1] for x in expected})
        self.assertEqual(len({x[1] for x in expected if x[2]=="确认"}),1080)
        self.assertEqual(len({x["key"] for x in leaves}),16796)
        for scale,counters in self.summary["scales"].items():
            self.assertEqual(Counter(x["scope"][scale] for x in self.leaves.values()),counters["branches"])

    def test_every_embedded_record_and_risk_id(self):
        args=json.loads(gzip.decompress((ROOT.parent/"phase2/data.json.gz").read_bytes()))["cases"]
        risk=table("risks-150.csv")
        risk_by_id={int(row["id"]):row for row in risk}
        self.assertEqual(len(risk),len(risk_by_id))
        ids=defaultdict(list)
        seen=Counter()
        flagged=defaultdict(set)
        positions=Counter()
        titles=set()
        wide=defaultdict(set)
        total=0
        with gzip.open(ROOT/"records.jsonl.gz","rb") as stream:
            for j,block in enumerate(self.data["blocks"]):
                decoded=unpack(block)
                self.assertEqual(j*self.data["size"],total)
                for row in decoded:
                    self.assertEqual(row,json.loads(next(stream)))
                    self.assertEqual(row["id"],total)
                    total+=1
                    paths=row["paths"]
                    scale=str(row["scale"])
                    control=row["control"]
                    seen[scale]+=1
                    if row.get("case_id"):
                        sample=args[row["case_id"]-1]
                        self.assertIn(sample["path"],paths)
                        if sample["evidence"]=="probe":
                            self.assertEqual(row["evidence"],"probe")
                    for path in paths:
                        ids[path].append(row["id"])
                        field="candidates" if row.get("candidate") else "controls"
                        self.assertIn(control,self.leaves[path][field])
                        if scale=="150":
                            positions[path,control]+=1
                    alerts=[]
                    for profile in PROFILES:
                        m=row["metrics"][profile]
                        if not m:
                            continue
                        if row.get("candidate") or row["evidence"] in {"probe","advance"}:
                            self.assertIsNone(m["limit"])
                            self.assertNotIn(m["issue"],ISSUES)
                        if m.get("limit") is not None and m["used"] is not None:
                            self.assertEqual(m["gap"],m["limit"]-m["used"])
                        if row["evidence"]=="bound":
                            self.assertNotIn(row["change"],{"增强消除","未见异常"})
                        if control=="hq_sheet#hq_name" and scale=="150":
                            if profile=="base":
                                titles.add(m["text"])
                            if m["used"]>m["limit"]:
                                wide[profile].add(m["text"])
                        if m["issue"] in ISSUES:
                            alerts.append(profile)
                            for category in (row["evidence"],"any_basis"):
                                flagged[scale,category,profile].update(paths)
                    if scale=="150" and alerts:
                        entry=risk_by_id.pop(row["id"])
                        self.assertEqual(entry["paths"].split(),paths)
                        self.assertEqual(entry["control"],control)
                        for p in PROFILES:
                            for f in ("used","limit","gap","issue","text"):
                                value=(row["metrics"][p] or {}).get(f)
                                self.assertEqual(entry[p+"_"+f],as_cell(value))
            self.assertFalse(stream.read(1))
        self.assertFalse(risk_by_id)
        self.assertEqual(len(titles),288)
        self.assertEqual([len(wide[p]) for p in PROFILES],[40,43,35,35])
        self.assertEqual(wide["base"],wide["enhanced"])
        self.assertEqual(total,self.summary["records"])
        for path,x in self.leaves.items():
            self.assertEqual(x["ids"],ids[path])
        for item in self.positions:
            self.assertEqual(int(item["rows150"]),positions[item["path"],item["control"]])
        for scale,stats in self.summary["scales"].items():
            self.assertEqual(seen[scale],stats["records"])
            for category in ("replay","model","bound","any_basis"):
                for p in PROFILES:
                    self.assertEqual(len(flagged[scale,category,p]),stats[category]["profiles"][p]["any"]["branches"])

    def sample(self,n,control,scale=150):
        blocks={}
        for i in self.numbers[n]["ids"]:
            k,o=divmod(i,self.data["size"])
            if k not in blocks:
                blocks[k]=unpack(self.data["blocks"][k])
            row=blocks[k][o]
            if row["control"]==control and row["scale"]==scale:
                yield row

    def test_d1_d2_and_hq_are_separate(self):
        unit=next(self.sample(11236,"sheet:unit#unit_font"))
        m=unit["metrics"]
        self.assertEqual((unit["evidence"],m["base"]["used"],m["base"]["limit"],m["enhanced"]["used"]),
                         ("bound",687,354,263))
        self.assertEqual(unit["change"],"增强后未超上界")
        one=next(self.sample(5947,"sheet:objective#objective_font"))
        self.assertEqual([one["metrics"][p]["gap"] for p in PROFILES],[5,-37,-123,4])
        for z,gap in ((100,1),(150,3),(200,2)):
            self.assertEqual(min(r["metrics"]["enhanced"]["gap"] for r in
                self.sample(5608,"sheet:objective#bonus_name_font",z)),gap)
        hq,=self.sample(4197,"hq_sheet#hq_name")
        self.assertEqual([(hq["metrics"][p]["used"],hq["metrics"][p]["limit"]) for p in PROFILES],
                         [(130,238),(317,228),(317,228),(317,228)])
        general,=self.sample(3372,"hq_sheet#general_name")
        self.assertEqual(general["metrics"]["enhanced"]["gap"],-10)

    def test_line_wrap_and_notification_branch(self):
        msg=next(r for r in self.sample(9341,"tooltip_enroute_hq#text_range") if r["args"]==[10,2])
        m=msg["metrics"]
        self.assertEqual([len(m[p]["lines"]) for p in PROFILES],[1,2,2,2])
        self.assertEqual(m["base"]["lines"][-1],"）")
        self.assertEqual((m["base"]["issue"],m["base"]["clipped"]),("孤立标点",False))
        self.assertEqual(msg["origin"],"精校新增")
        for i in range(1,5):
            leaf=self.leaves[f"idp_n_enemy_units_located/{i}"]
            self.assertEqual(set(leaf["scope"].values()),{"仅探针"})
        self.assertNotEqual(self.leaves["idp_n_enemy_units_located/default"]["scope"]["150"],"仅探针")

    def test_combat_alignment_is_not_a_clip(self):
        normal=next(r for r in self.sample(9986,"sheet:combat#info_font") if "堡垒与森林" in r["state"])
        self.assertEqual(normal["metrics"]["base"]["used"],313)
        for n in (10001,10002):
            item,=self.sample(n,"sheet:combat#info_font")
            self.assertTrue(item["conditional"])
            m=item["metrics"]["base"]
            self.assertEqual((m["alignment_span"],m["used"],m["limit"],m["group_start"],m["group_end"]),
                             (313,323,373,25,348))
            self.assertEqual(m["issue"],"未超上界")
            if item.get("replaces_case")==14:
                self.assertIn("新兵",m["text"])


if __name__=="__main__":
    unittest.main()
