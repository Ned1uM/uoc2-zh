"""Portable checks on the shipped Alpha 4 archive, exact breaks and measured positions."""
from collections import Counter
import csv
from hashlib import sha256
import json
import struct
import unittest

import d1_a4 as build
from d1_a4_select import SCALES, choose, designs, shift
import d1_serif_package as package


HERE = build.HERE
EDITION = package.A4


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


class PlacementPolicy(unittest.TestCase):
    def probe(self, hits, marker=6, subtitle=6):
        def render(offset):
            return build.fit.Result(150, [10, 5, 150, 25], 5, 0, subtitle, marker, 2, hits[offset], 100,
                                    "example", False, "digest")
        return [render] * len(SCALES)

    def test_safe_preference_and_local_model_tradeoff(self):
        hits = {-319: 11, -273: 10, -228: 8, 0: 0}
        self.assertEqual(choose(self.probe(hits), tuple(hits))[0], -273)
        self.assertEqual(choose(self.probe(hits), (-319, 0))[0], -319)
        self.assertEqual(choose(self.probe(hits), (-273, -228))[0], -273)

    def test_emblem_exclusion_cannot_relax_other_constraints(self):
        self.assertIsNone(choose(self.probe({0: 10}, marker=-2), (0,)))
        self.assertIsNone(choose(self.probe({0: 13}, marker=-2), (0,), no_marker=True))
        self.assertIsNone(choose(self.probe({0: 10}, marker=-2, subtitle=3), (0,), no_marker=True))
        self.assertEqual(choose(self.probe({0: 10}, marker=-2), (0,), no_marker=True)[1][0].marker, -2)


class Alpha4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = read(HERE / build.REPORT)
        cls.stats = cls.report["selection"]
        roster = read(HERE / "d1-roster.json")["pairs"]
        cls.titles = {r["n"]: r["text"] for r in read(HERE / "../../../translation_status.json")["entries"]
                      if str(r["n"]) in roster}
        cls.plans, cls.breaks, _, cls.revisions = designs(cls.titles)
        with (HERE / build.POSITIONS).open(encoding="utf8", newline="") as stream:
            cls.rows = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(stream)]

    def test_version_and_archive(self):
        m = read(EDITION.release / "manifest.json")
        self.assertEqual((m["version"], m["channel"], m["language"], m["base_version"], m["build"]),
                         ("D1 Alpha 4", "alpha", "chi", "v1.5.1", 25892462))
        self.assertFalse(any((m["live_game_tested"], m["automatic_language_isolation"],
                              self.report["live"], self.report["installed"])))
        self.assertTrue(self.report["cold_withdrawal"])
        self.assertEqual(m["base_zip_sha256"], read(package.A3.release / "manifest.json")["base_zip_sha256"])
        self.assertEqual((EDITION.release / m["report"]).resolve(), HERE / build.REPORT)
        self.assertEqual(m["report_sha256"], digest(HERE / build.REPORT))
        for filename, value in {**self.report["inputs"], **self.report["artifacts"]}.items():
            self.assertEqual(digest(HERE / filename), value, filename)
        archive = EDITION.release / m["archive"]
        self.assertEqual(m["archive"], build.ARCHIVE)
        self.assertEqual(m["zip_sha256"], digest(archive))
        self.assertEqual(m["zip_sha256"], self.report["package"]["zip_sha256"])
        blob = archive.read_bytes()
        members = package.read_zip(blob, edition=EDITION)
        self.assertEqual({k: sha256(v).hexdigest() for k, v in members.items()}, m["files_sha256"])
        self.assertEqual(set(members), set(EDITION.files))
        for name in (package.LICENSE, package.INSTRUCTIONS):
            self.assertEqual(members[name], (EDITION.release / name).read_bytes())
        self.assertEqual(members[package.LICENSE], (package.A3.release / package.LICENSE).read_bytes())
        self.assertEqual(members[package.PATCH], EDITION.patch)
        face = members[EDITION.font]
        self.assertEqual(package.make_zip(face, edition=EDITION), blob)
        count = struct.unpack_from(">H", face, 4)[0]
        tables = {k: p for k, _, p, _ in struct.iter_unpack(">4sIII", face[12:12+count*16])}
        self.assertTrue({b"cmap", b"CFF ", b"GSUB", b"GPOS", b"hmtx"} <= tables.keys())
        self.assertEqual(struct.unpack_from(">H", face, tables[b"maxp"]+4)[0], 64904)
        self.assertEqual(struct.unpack_from(">hh", face, tables[b"hhea"]+4), (1151, -1080))
        self.assertEqual(self.stats["available"], 631)
        self.assertEqual((self.stats["codepoints"], self.stats["uvs"]), (43029, 9))

    def test_complete_names(self):
        self.assertEqual(len(set(self.titles.values())), 5392)
        self.assertEqual((self.stats["retained"], self.stats["short"], self.stats["two_lines"]), (5392, 0, 114))
        self.assertEqual(self.stats["full_size"], 3709)
        self.assertEqual(self.stats["generated_rules"], 198)
        self.assertEqual(self.report["two_lines"]["changed"], sorted(self.revisions))
        self.assertEqual(len(self.breaks), 114)
        self.assertEqual(self.report["two_lines"]["upper_longer"], 100)
        self.assertEqual(len(self.revisions), 24)
        self.assertEqual(self.breaks[11236], ("党卫军第17“古兹·冯·伯利辛根”", "装甲掷弹兵师"))
        self.assertEqual(self.plans[13806], (19, False, "第559国民掷弹兵师"))
        self.assertTrue(set(self.breaks).isdisjoint(build.ab.IDS))
        for n, pair in self.breaks.items():
            self.assertEqual("".join(pair), self.titles[n])
        for px in (22, 33, 44):
            check = self.report["checks"][str(px)]
            self.assertEqual(check["direct_reference_equal"], self.stats["rules"])
            self.assertEqual(check["subset_equal"], len(self.titles))
            self.assertGreater(check["boundary_variants"], 100000)

    def test_placement_and_safety(self):
        self.assertEqual(len(self.rows), len(self.titles))
        self.assertEqual({row["n"] for row in self.rows}, self.titles.keys())
        self.assertEqual([shift(-546, s) for s in SCALES], [12, 18, 24])
        self.assertEqual([shift(-319, s) for s in SCALES], [7, 10, 14])
        self.assertEqual([shift(55, s) for s in SCALES], [-2, -2, -3])
        counts = {tag: Counter() for tag in ("regular", "scaled", "paired")}
        for r in self.rows:
            n = r["n"]
            tag = "paired" if n in self.breaks else "regular" if self.plans[n][0] == 22 else "scaled"
            counts[tag][str(r["y_placement"])] += 1
            if tag == "regular":
                gap_at_stock = r["subtitle_100"] + shift(r["y_placement"], 100) - (28-16)
                self.assertLessEqual(gap_at_stock, 0)
            for s in SCALES:
                self.assertLess(r[f"top_{s}"], r[f"bottom_{s}"])
                self.assertGreaterEqual(min(r[f"frame_{s}"], r[f"subtitle_{s}"]), s//50)
                self.assertGreater(r[f"pixels_{s}"], 0)
                self.assertLessEqual(r[f"hits_{s}"]*100, 12*r[f"pixels_{s}"])
                if n != 11236:
                    self.assertGreaterEqual(r[f"marker_{s}"], s//50)
        self.assertEqual(counts, self.stats["placements"])
        for s in SCALES:
            stats = self.report["layout"]["scales"][str(s)]
            self.assertEqual((stats["titles"], stats["direct"], stats["conditional"]), (5392, 9357, 1185))
            self.assertGreaterEqual(self.report["two_lines"]["min_body_gap"][str(s)], s//50)
            self.assertEqual(list(stats["inactive_markers"]), ["11236"])
            self.assertLess(stats["inactive_markers"]["11236"], 0)
        self.assertEqual(self.report["marker_scope"]["inactive_markers"], [11236])
        self.assertFalse(self.report["marker_scope"]["third_party_and_player_renames_checked"])
        comparison = self.report["comparison"]
        self.assertEqual([comparison["13806"][str(s)]["dy"] for s in SCALES], [10, 14, 20])
        self.assertEqual([comparison["13806"][str(s)]["min_subtitle"] for s in SCALES], [4, 9, 12])
        self.assertEqual(comparison["11236"]["150"]["after"], [54, 5, 351, 54])

    def test_isolation_and_tooltip(self):
        p = self.report["package"]
        self.assertEqual(p["styles_checked"], 31)
        self.assertEqual(p["sheet_changes"], ["unit.unit_font.font_family", "unit.unit_h"])
        self.assertEqual(p["withdrawn"]["packages"], [package.BASE_PACKAGE])
        self.assertEqual(p["withdrawn"]["unit_h"], 28)
        self.assertEqual(self.report["layout"]["unit_h"], 16)
        self.assertFalse(p["resident_cross_language"]["automatic_isolation"])
        for case in self.report["tooltip"]["cases"]:
            self.assertEqual(case["internal"]["title_anchor_after_shadow"], [472, 32])
            self.assertEqual(case["internal"]["subtitle_anchor_after_shadow"], [472, 96])
            self.assertTrue(case["outer"]["viewport_covers_title_strip"])


if __name__ == "__main__":
    unittest.main()
