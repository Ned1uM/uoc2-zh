"""Offline invariants for the shipped D1 Alpha 3 evidence and isolated archive."""
from collections import Counter
import csv
from hashlib import sha256
import json
import struct
import unittest

import d1_a3 as build
import d1_a3_double as double
import d1_serif_package as package

HERE = build.HERE
EDITION = build.EDITION


def digest(data):
    return sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


class Alpha3(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = read(HERE / build.REPORT)
        cls.stats = cls.record["selection"]
        roster = read(HERE / "d1-roster.json")["pairs"]
        cls.titles = {r["n"]: r["text"] for r in read(HERE / "../../../translation_status.json")["entries"]
                      if str(r["n"]) in roster}
        cls.paired = build.read_breaks(cls.titles)
        with (HERE / build.SELECTED).open(encoding="utf8", newline="") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_installation_boundary(self):
        manifest = read(EDITION.release / "manifest.json")
        data = self.record
        self.assertEqual((manifest["build"], manifest["version"], manifest["channel"], manifest["language"]),
                         (25892462, "D1 Alpha 3", "alpha", "chi"))
        self.assertFalse(manifest["automatic_language_isolation"] or manifest["live_game_tested"]
                         or data["installed"] or data["live"])
        self.assertTrue(data["cold_withdrawal"])
        self.assertEqual(manifest["base_zip_sha256"], read(package.RELEASE / "manifest.json")["base_zip_sha256"])
        self.assertEqual((EDITION.release / manifest["report"]).resolve(), HERE / build.REPORT)
        self.assertEqual(manifest["report_sha256"], digest((HERE / build.REPORT).read_bytes()))
        for filename, sha in {**data["artifacts"], **data["inputs"]}.items():
            self.assertEqual(digest((HERE / filename).read_bytes()), sha)
        self.assertEqual(manifest["archive"], build.ARCHIVE)
        archive = (EDITION.release / build.ARCHIVE).read_bytes()
        self.assertEqual(digest(archive), manifest["zip_sha256"])
        self.assertEqual(manifest["zip_sha256"], data["package"]["zip_sha256"])
        with self.assertRaises(ValueError):
            package.read_zip(archive)  # wrong edition
        members = package.read_zip(archive, edition=EDITION)
        self.assertEqual({k: digest(v) for k, v in members.items()}, manifest["files_sha256"])
        self.assertEqual(set(members), set(EDITION.files))
        self.assertEqual(members[package.LICENSE], (package.RELEASE / package.LICENSE).read_bytes())
        self.assertEqual(members[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif3\nunit_h: 14\n")
        font = members[EDITION.font]
        self.assertEqual(package.make_zip(font, edition=EDITION), archive)
        count = struct.unpack_from(">H", font, 4)[0]
        tables = {tag: pos for tag, _, pos, _ in struct.iter_unpack(">4sIII", font[12:12+16*count])}
        self.assertTrue({b"cmap", b"CFF ", b"GPOS", b"GSUB", b"hmtx"}.issubset(tables))
        glyphs = struct.unpack_from(">H", font, tables[b"maxp"] + 4)[0]
        self.assertEqual(glyphs, self.stats["glyphs"])
        self.assertEqual(glyphs, 63035 + self.stats["variants"] + len(self.paired) + 1)
        self.assertEqual(glyphs + self.stats["available"], 65535)
        self.assertGreater(self.stats["available"], 0)

    def test_breaks_and_preservation(self):
        stats = self.stats
        self.assertEqual(len(set(self.titles.values())), 5392)
        self.assertEqual((stats["retained"], stats["short"], stats["two_lines"]), (5392, 0, 114))
        self.assertEqual(len(self.paired), stats["two_lines"])
        double._validate({self.titles[n]: pair for n, pair in self.paired.items()}, 14)
        self.assertEqual(set(self.paired), {int(r["n"]) for r in self.rows if int(r["two_lines"])})
        self.assertEqual(len(self.rows), len({int(r["n"]) for r in self.rows}))
        self.assertEqual(len(self.rows) + stats["full_size_unmodified"], 5392)
        self.assertTrue(set(self.paired).isdisjoint(build.ab.IDS))
        self.assertTrue(set(self.paired) <= set(build.prior.short_names(self.titles)))
        counts = Counter(r["size"] for r in self.rows)
        counts["22"] += stats["full_size_unmodified"]
        self.assertEqual(counts, stats["tiers"])
        for row in self.rows:
            n = int(row["n"])
            self.assertEqual(int(row["short"]), 0)
            self.assertIn(int(row["size"]), range(14, 23))
            self.assertEqual(int(row["half"]), int(bool(set(self.titles[n]) & set("“”（）"))))
            if n in self.paired:
                self.assertEqual((row["size"], row["prefix"]), ("14", "0"))
            for s in build.SCALES:
                self.assertGreaterEqual(min(int(row[f"{k}_{s}"]) for k in ("margin", "subtitle", "marker")), s//50)
                self.assertLessEqual(int(row[f"strong_hits_{s}"])*100, 12*int(row[f"strong_pixels_{s}"]))

    def test_raster_and_tooltip(self):
        record, stats = self.record, self.stats
        self.assertEqual((stats["codepoints"], stats["uvs"]), (43029, 9))
        self.assertEqual(stats["rules"], len(self.rows) + stats["prefix_rules"] + 198)
        self.assertEqual(len(record["alpha2_comparison"]["tooltip_failed"]), 51)
        for s, px in zip(build.SCALES, (22, 33, 44), strict=True):
            summary = record["layout"]["scales"][str(s)]
            self.assertEqual((summary["titles"], summary["direct"], summary["conditional"]), (5392, 9357, 1185))
            self.assertGreaterEqual(min(summary[k] for k in ("min_frame", "min_marker", "min_subtitle")), s//50)
            self.assertGreaterEqual(summary["min_anchor"], 0)
            self.assertLessEqual(summary["max_model_fraction"][0], .12)
            self.assertGreaterEqual(record["two_lines"]["min_body_gap"][str(s)], s//50)
            raw = record["checks"][str(px)]
            self.assertEqual(raw["direct_reference_equal"], stats["rules"])
            self.assertEqual(raw["subset_equal"], 5392)
            self.assertEqual(raw["targeted"], len(self.rows))
            self.assertEqual(raw["untouched"], stats["full_size_unmodified"])
            self.assertGreaterEqual(raw["boundary_variants"], 41000)
        tooltip = record["tooltip"]
        self.assertFalse(tooltip["screen_placement_tested"] or tooltip["live_game_tested"])
        self.assertEqual([item["outer"]["requested_scale_percent"] for item in tooltip["cases"]], [100, 150])
        for item in tooltip["cases"]:
            self.assertTrue(item["outer"]["viewport_covers_title_strip"])
            internal = item["internal"]
            self.assertEqual(internal["title_font_family_yaml"], EDITION.family)
            self.assertEqual(internal["title_font_size_px"], 44)
            self.assertEqual(internal["title_anchor_after_shadow"], [472, 28])
            self.assertEqual(internal["subtitle_anchor_after_shadow"], [472, 96])


if __name__ == "__main__":
    unittest.main()
