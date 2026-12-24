"""Cross-check Alpha 6 from archived bytes, including an optional set-based pixel replay."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import d1_a6_select as select
import d1_serif_package as package
from test_d1_a5 import positions

HERE = Path(__file__).resolve().parent
A6 = package.A6
REPORT = HERE / "d1-a6.json"
NATIVE = False


def load(edition):
    meta = json.loads((edition.release / "manifest.json").read_bytes())
    blob = (edition.release / meta["archive"]).read_bytes()
    return meta, blob, package.read_zip(blob, edition=edition)


class Trial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_bytes())
        cls.pos = positions(6)
        original = json.loads((HERE / "../../../translation_status.json").read_bytes())["entries"]
        entries = {r["n"]: r for r in original}
        roster = json.loads((HERE / "d1-roster.json").read_bytes())["pairs"]
        cls.titles = {int(n): entries[int(n)]["text"] for n in roster}
        for row in cls.report["review"]["white"].values():
            cls.titles.setdefault(row["test_n"], row["text"])
        cls.choices, cls.breaks, cls.prefixes = select.designs(cls.titles)

    def test_contents(self):
        meta, blob, files = load(A6)
        self.assertEqual(meta["version"], "D1 Alpha 6")
        self.assertFalse(meta["live_game_tested"] or self.report["installed"] or self.report["live"])
        self.assertEqual(meta["zip_sha256"], sha256(blob).hexdigest())
        self.assertEqual(meta["files_sha256"], {n: sha256(b).hexdigest() for n, b in files.items()})
        self.assertEqual(meta["report_sha256"], sha256(REPORT.read_bytes()).hexdigest())
        self.assertEqual(files[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif6\nunit_h: 16\n")
        self.assertEqual(files[package.LICENSE], (package.A5.release / package.LICENSE).read_bytes())
        self.assertEqual(package.make_zip(files[A6.font], edition=A6), blob)
        self.assertTrue(self.report["cold_withdrawal"])
        self.assertEqual(self.report["package"]["withdrawn"]["packages"], [package.BASE_PACKAGE])
        self.assertEqual(self.report["package"]["styles_checked"], 31)
        for group in ("artifacts", "inputs"):
            for name, digest in self.report[group].items():
                self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), digest, name)

    def test_spelling(self):
        white = self.report["review"]["white"]
        old = json.loads((HERE / "d1-a5.json").read_bytes())["review"]
        self.assertEqual(self.report["review"]["blue"], old["blue"])
        self.assertEqual(len(white), 500)
        self.assertLessEqual(old["white"].keys(), white.keys())
        changed = []
        for n, row in white.items():
            text = row["text"]
            self.assertEqual(self.titles[row["base_n"]], row["old"])
            self.assertEqual(self.titles[row["test_n"]], text)
            previous = old["white"].get(n, {}).get("text", row["old"])
            if previous != text:
                changed.append(text)
                self.assertEqual(text.count("战斗群"), previous.count("战斗群"))
                self.assertNotIn("）（", text)
                self.assertNotIn("部分兵力", text)
        self.assertEqual((len(changed), sum("（一部）" in t for t in changed)), (208, 192))
        self.assertEqual(white["11423"]["text"], "第1装甲师（一部）")
        self.assertEqual(white["16437"]["text"], "党卫军第21“斯坎德培”武装山地师（战斗群）")
        self.assertEqual(white["16422"]["text"], "党卫军第14“加利西亚第1”武装掷弹兵师（一部）")
        self.assertEqual(len(self.titles), 5815)
        self.assertEqual(len(set(self.titles.values())), 5815)
        self.assertEqual(self.pos.keys(), self.titles.keys())
        self.assertEqual({n: p[2] for n, p in self.choices.items()}, self.titles)
        self.assertEqual(self.report["selection"]["short"], 0)
        self.assertEqual(self.report["marker_scope"]["inactive_markers"], [])

    def test_common_height_and_limits(self):
        self.assertEqual(len(self.breaks), 158)
        singles = self.pos.keys() - self.breaks.keys()
        self.assertEqual({self.pos[n]["y_placement"] for n in singles}, {-319})
        self.assertEqual(self.pos[14335], positions(5)[14335])
        self.assertEqual(self.report["tracking"], {'党卫军第2“帝国”装甲师': 10, '党卫军第3“骷髅”装甲师': 10})
        for scale in (100, 150, 200):
            summary = self.report["layout"]["scales"][str(scale)]
            self.assertEqual((summary["titles"], summary["direct"], summary["conditional"]), (5815, 9913, 1283))
            self.assertLessEqual(summary["max_single_model_coverage"][0], .04)
            self.assertGreaterEqual(self.report["two_lines"]["min_body_gap"][str(scale)], scale//50)
            for key in ("frame", "subtitle", "marker"):
                low = min(row[f"{key}_{scale}"] for row in self.pos.values())
                self.assertEqual(summary["min_"+key], low)
                self.assertGreaterEqual(low, scale//50)
            for n, row in self.pos.items():
                self.assertLessEqual(row[f"hits_{scale}"]*100, (25 if n in singles else 12)*row[f"pixels_{scale}"], n)
            compare = self.report["comparison"]
            a, b = (compare[n][str(scale)] for n in ("16389", "16401"))
            self.assertEqual(a["bounds"], b["bounds"])
            self.assertEqual(a["kind"], b["kind"])
            self.assertEqual(a["kind"], "ss_pz_dlc8")
            pairs = {(n, kind): (hits, area) for n, kind, hits, area in summary["sample_model_coverage"]}
            for row in (a, b):
                hits, area = pairs[row["test_n"], row["kind"]]
                self.assertLessEqual(100 * hits, 4 * area)
                self.assertEqual(row["before_subtitle_bounds"], row["subtitle_bounds"])
            self.assertGreater(min(a["dy"], b["dy"]), 0)
            checks = self.report["checks"][str(22*scale//100)]
            self.assertEqual(checks["subset_equal"], 5815)
            self.assertEqual(checks["direct_reference_equal"], 5815+198+len(self.prefixes))
            self.assertGreater(checks["boundary_variants"], 100000)

    def test_transitions_by_title(self):
        delta = self.report["versus_alpha5"]
        self.assertEqual((delta["larger"], delta["same"], len(delta["smaller"])), (822, 4588, 60))
        self.assertEqual(delta["to_double"], [12276, 14698])
        self.assertEqual(len(delta["to_single"]), 12)
        self.assertEqual(len(self.report["two_lines"]["changed"]), 23)
        self.assertNotIn(11236, self.report["two_lines"]["changed"])
        self.assertEqual(self.report["selection"]["placements"]["scaled"], {"-319": 1749})
        self.assertEqual(self.report["selection"]["placements"]["regular"], {"-319": 3908})

    def test_review_dictionaries_in_memory(self):
        if not NATIVE:
            self.skipTest("Use --native with the verified YAML parser")
        import d1_paint as paint
        with paint.runtime() as rt:
            yaml = rt.p.yaml
            stable = yaml.load(package.base_dictionary(rt), Loader=yaml.CSafeLoader)
            dictionaries = []
            for version, count, digest in (
                    (5, 329, "29fa6d057d5a7d524a39ec81cc22bb9f4daf22744f29a18df89680d1909c8fad"),
                    (6, 512, "78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979")):
                review = json.loads((HERE / f"d1-a{version}.json").read_bytes())["review"]
                current = stable.copy()
                for row in (*review["white"].values(), *review["blue"].values()):
                    self.assertEqual(current[row["key"]], row["old"])
                    current[row["key"]] = row["text"]
                self.assertEqual(sum(current[k] != v for k, v in stable.items()), count)
                raw = yaml.dump(current, Dumper=yaml.CSafeDumper, encoding="utf-8",
                                allow_unicode=True, sort_keys=False, default_style='"', width=100000)
                self.assertEqual(sha256(raw).hexdigest(), digest)
                self.assertEqual(yaml.load(raw, Loader=yaml.CSafeLoader), current)
                dictionaries.append(current)
            a, b = dictionaries
            self.assertEqual(sum(a[k] != b[k] for k in stable), 208)

    def test_independent_masks(self):
        if not NATIVE:
            self.skipTest("Use --native on Steam Build 25892462")
        import d1_a3_reinforcement as menu
        import d1_clearance as gap
        import d1_paint as paint
        import d1_profiles as profiles
        from test_d1_a3_double import _pixels
        direct, conditional, _ = profiles.read_roster()
        pairs = {n: set(kinds) | conditional.get(n, set()) for n, kinds in direct.items()}
        for row in self.report["review"]["white"].values():
            for n in (row["base_n"], row["test_n"]):
                pairs.setdefault(n, set()).update(row["direct"], row["conditional"])
        self.assertEqual(sum(map(len, pairs.values())), 11196)
        with paint.runtime() as rt, paint.scratch_space() as work:
            def mounted(edition):
                return paint.isolated(rt, work, edition.family, load(edition)[2][edition.font])
            p, u = mounted(package.A5)
            q, v = mounted(A6)
            conf = rt.p.BASE / "config/constants.yml"
            asset_scale = rt.p.yaml.safe_load(conf.read_bytes())["asset"]["scale"]
            with paint.painter(rt, p) as before, paint.painter(rt, q) as after:
                for scale, layout in menu.layouts(rt).items():
                    masks, coverage = {}, []
                    at = layout["title_anchor_after_shadow"][0], 16*scale//100
                    self.assertTrue(_pixels(before(u["unit_font"], self.titles[14335], scale, at)) ==
                                    _pixels(after(v["unit_font"], self.titles[14335], scale, at)))
                    for n, text in self.titles.items():
                        row, _ = after(v["unit_font"], text, scale, at)
                        self.assertEqual(row["ink"]["bounds"][1::2],
                                         [self.pos[n][f"{k}_{scale}"] for k in ("top", "bottom")])
                        _, body = after(paint.without_shadow(v["unit_font"]), text, scale, at)
                        mask = gap.mask(body, 128)
                        self.assertEqual(sum(map(len, mask.values())), self.pos[n][f"pixels_{scale}"])
                        hits = []
                        for kind in pairs[n]:
                            if kind not in masks:
                                masks[kind] = gap.portrait_masks(rt, kind, layout, asset_scale, q)[128]
                            model = masks[kind]
                            count = gap.overlap(model, mask)
                            hits.append(count)
                            if n not in self.breaks:
                                area = sum(map(len, model.values()))
                                self.assertLessEqual(100*count, 4*area, (scale, n, kind))
                                coverage.append((count/area, n, kind, count, area))
                        self.assertEqual(max(hits), self.pos[n][f"hits_{scale}"])
                    expected = self.report["layout"]["scales"][str(scale)]
                    self.assertEqual(len(coverage), expected["tested_single_pairs"])
                    self.assertEqual(list(max(coverage)), expected["max_single_model_coverage"])
                    ids = {r[str(scale)]["test_n"] for r in self.report["comparison"].values()}
                    samples = sorted([n, k, h, a] for _, n, k, h, a in coverage if n in ids)
                    self.assertEqual(samples, expected["sample_model_coverage"])
                    print("Replay", scale, max(coverage), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--native", action="store_true")
    parser.add_argument("--baseline", type=Path)
    args, rest = parser.parse_known_args()
    NATIVE = args.native
    if args.baseline:
        import d1_candidates as native
        native.p.INSTALLED = args.baseline.resolve(strict=True)
    unittest.main(argv=[sys.argv[0], *rest])
