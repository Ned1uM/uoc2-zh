"""Cross-check the delivered archive, stable repertoire, review ledger and three canvases."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest

import d1_a5_select as select
import d1_serif_package as package

HERE = Path(__file__).resolve().parent
EDITION = package.A5
REPORT = HERE / "d1-a5.json"


def positions(version):
    with (HERE / f"d1-a{version}-positions.csv").open(encoding="utf8", newline="") as stream:
        return {int(row["n"]): {k: int(v) for k, v in row.items()} for row in csv.DictReader(stream)}


class Trial(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(REPORT.read_bytes())
        cls.pos = positions(5)

    def test_package_and_evidence(self):
        report = self.report
        meta = json.loads((EDITION.release / "manifest.json").read_bytes())
        blob = (EDITION.release / meta["archive"]).read_bytes()
        content = package.read_zip(blob, edition=EDITION)
        self.assertEqual(meta["version"], "D1 Alpha 5")
        self.assertFalse(meta["live_game_tested"] or report["live"] or report["installed"])
        self.assertTrue(report["cold_withdrawal"])
        self.assertEqual(meta["report_sha256"], sha256(REPORT.read_bytes()).hexdigest())
        self.assertEqual(meta["zip_sha256"], sha256(blob).hexdigest())
        self.assertEqual(meta["files_sha256"], {n: sha256(b).hexdigest() for n, b in content.items()})
        self.assertEqual(content[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif5\nunit_h: 16\n")
        self.assertEqual(content[package.LICENSE], (package.A4.release / package.LICENSE).read_bytes())
        self.assertEqual(package.make_zip(content[EDITION.font], edition=EDITION), blob)
        self.assertEqual(report["package"]["styles_checked"], 31)
        self.assertEqual(report["package"]["withdrawn"]["packages"], [package.BASE_PACKAGE])
        for group in ("inputs", "artifacts"):
            for name, digest in report[group].items():
                self.assertEqual(sha256((HERE / name).read_bytes()).hexdigest(), digest, name)

    def test_no_spelling_loss_or_marker_exception(self):
        review = self.report["review"]
        original = json.loads((HERE / "../../../translation_status.json").read_bytes())["entries"]
        entries = {r["n"]: r for r in original}
        roster = json.loads((HERE / "d1-roster.json").read_bytes())["pairs"]
        old = {int(n): entries[int(n)]["text"] for n in roster}
        titles = dict(old)
        for key, row in review["white"].items():
            self.assertEqual(row["key"], entries[int(key)]["k"])
            self.assertEqual(old[row["base_n"]], row["old"])
            self.assertEqual(titles.setdefault(row["test_n"], row["text"]), row["text"])
        self.assertEqual(len(titles), len(set(titles.values())))
        self.assertEqual(titles.keys(), self.pos.keys())
        choices, breaks, _, changed, _ = select.designs(old, titles)
        self.assertEqual((len(old), len(titles), len(breaks), len(changed)), (5392, 5642, 170, 57))
        self.assertEqual({n: p[2] for n, p in choices.items()}, titles)
        self.assertEqual({n: "".join(pair) for n, pair in breaks.items()}, {n: titles[n] for n in breaks})
        self.assertEqual(self.report["marker_scope"]["inactive_markers"], [])
        self.assertEqual(review["white"]["11235"]["test_n"], 11236)
        self.assertEqual(self.pos[13806], positions(4)[13806])
        self.assertGreaterEqual(self.pos[11236]["marker_150"], 3)
        self.assertEqual(self.report["selection"]["short"], 0)
        self.assertEqual(self.report["selection"]["codepoints"], 43029)
        self.assertEqual(self.report["selection"]["uvs"], 9)
        self.assertGreaterEqual(self.report["selection"]["available"], 0)

    def test_every_canvas(self):
        for scale in select.SCALES:
            summary = self.report["layout"]["scales"][str(scale)]
            self.assertEqual((summary["titles"], summary["direct"], summary["conditional"]), (5642, 9710, 1222))
            self.assertGreaterEqual(self.report["two_lines"]["min_body_gap"][str(scale)], scale//50)
            for key in ("frame", "subtitle", "marker"):
                low = min(row[f"{key}_{scale}"] for row in self.pos.values())
                self.assertGreaterEqual(low, scale//50)
                self.assertEqual(summary["min_"+key], low)
            for n, row in self.pos.items():
                self.assertLessEqual(row[f"hits_{scale}"]*100, 12*row[f"pixels_{scale}"], n)
            checks = self.report["checks"][str(22*scale//100)]
            self.assertEqual(checks["subset_equal"], 5642)
            self.assertEqual(checks["direct_reference_equal"], self.report["selection"]["rules"])
            self.assertGreater(checks["boundary_variants"], 100000)


class StableReplay(unittest.TestCase):
    enabled = False

    def test_compare_every_stable_title_from_both_zips(self):
        if not self.enabled:
            self.skipTest("Use --native on Steam Build 25892462")
        import d1_paint as paint
        import d1_serif as ab
        from test_d1_a3_double import _pixels

        def load(rt, work, edition):
            blob = (edition.release / f"{edition.name}.zip").read_bytes()
            return paint.isolated(rt, work, edition.family, package.read_zip(blob, edition=edition)[edition.font])

        with paint.runtime() as rt, paint.scratch_space() as work:
            _, _, titles = ab.inputs(rt, rt.p.FONT_DIR / ab.FONT)
            p, v4 = load(rt, work, package.A4)
            q, v5 = load(rt, work, EDITION)
            old, new = positions(4), positions(5)
            with paint.painter(rt, p) as first, paint.painter(rt, q) as second:
                for scale in select.SCALES:
                    count = Counter()
                    at = 236*scale//100, 16*scale//100
                    for n, name in titles.items():
                        a = _pixels(first(v4["unit_font"], name, scale, at))
                        b = _pixels(second(v5["unit_font"], name, scale, at))
                        if n == 11236:
                            self.assertLess(b[2]-b[0], a[2]-a[0])
                            continue
                        self.assertEqual((a[0], a[2], a[3]-a[1]), (b[0], b[2], b[3]-b[1]), n)
                        self.assertTrue(a[-1] == b[-1], f"Unexpected raster change at {n}/{scale}")
                        self.assertEqual(b[1]-a[1], new[n][f"top_{scale}"] - old[n][f"top_{scale}"], n)
                        count[b[1]-a[1]] += 1
                    self.assertEqual(count[0], 5251)
                    self.assertEqual(sum(count.values()), 5391)
                    print("Stable shifts", scale, dict(count), flush=True)


if __name__ == "__main__":
    if "--native" in sys.argv:
        sys.argv.remove("--native")
        StableReplay.enabled = True
    unittest.main()
