"""Offline tests of the committed D1 Alpha 2 ZIP, title decisions and coverage."""
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import struct
import unittest

import d1_serif_alpha as build
import d1_serif_fit as fit
import d1_serif_package as package
import d1_serif_security as security

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_bytes())


def digest(data):
    return sha256(data).hexdigest()


class Selection(unittest.TestCase):
    def test_generated_range_retains_identity(self):
        texts = set()
        for code, nation in security.NATIONS.items():
            for i in range(1, 100):
                size, half, display = security.plan(code, i)
                self.assertIn(nation, display)
                self.assertIn("警卫", display)
                self.assertIn("队", display)
                self.assertEqual(build.identifiers(display), [str(i)])
                self.assertFalse(half)
                self.assertTrue(14 <= size <= 16)
                texts.add(display)
        self.assertEqual(len(texts), 198)

    def test_preserve_numbers(self):
        self.assertEqual(build.identifiers("梅塔克萨斯防线（11–13）"),
                         build.identifiers("梅塔克萨斯防线（11、12、13）"))
        self.assertNotEqual(build.identifiers("第10师"), build.identifiers("第1师"))
        self.assertNotEqual(build.identifiers("第1、2连"), build.identifiers("第12连"))

    def test_choose_verified_neighbors_only(self):
        plans = {3: (21, False, "甲乙"), 4: (20, False, "甲乙丙"), 5: (22, True, "（甲）")}
        near = {3: (20, False, "甲乙")}
        self.assertEqual(fit.pack(plans, near, 5), {3})
        self.assertEqual(fit.pack(plans, near, 7), set())
        with self.assertRaises(RuntimeError):
            fit.pack(plans, {}, 5)

    def test_threshold_is_inclusive_at_both_scales(self):
        def check(margin, hits, scale):
            return fit.Result(100, [], margin, 0, 5, 8, -20, hits, 100, "a", False, "").ok(scale)
        self.assertTrue(check(2, 12, 100))
        self.assertFalse(check(2, 12, 150))
        self.assertFalse(check(3, 13, 150))
        self.assertTrue(check(3, 12, 150))


class Alpha2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read(package.RELEASE/"manifest.json")
        cls.data = read(HERE/build.REPORT)
        cls.stats = cls.data["selection"]
        roster = read(HERE/"d1-roster.json")["pairs"]
        cls.titles = {r["n"]: r["text"] for r in read(HERE/"../../../translation_status.json")["entries"]
                      if str(r["n"]) in roster}
        with (HERE/build.DECISIONS).open(encoding="utf8", newline="") as stream:
            cls.rows = list(csv.DictReader(stream))

    def test_archive(self):
        m, d = self.manifest, self.data
        self.assertEqual((m["version"], m["build"], m["language"]), ("D1 Alpha 2", 25892462, "chi"))
        self.assertFalse(m["live_game_tested"] or d["live"] or d["installed"] or m["automatic_language_isolation"])
        self.assertEqual(m["base_zip_sha256"], read(HERE/"../../../release/d1-alpha1/manifest.json")["base_zip_sha256"])
        self.assertEqual(m["archive"], build.ARCHIVE)
        self.assertEqual((package.RELEASE/m["report"]).resolve(), HERE/build.REPORT)
        self.assertEqual(m["report_sha256"], digest((HERE/build.REPORT).read_bytes()))
        for name, expected in {**d["artifacts"], **d["inputs"]}.items():
            self.assertEqual(digest((HERE/name).read_bytes()), expected, name)
        archive = (package.RELEASE/m["archive"]).read_bytes()
        self.assertEqual(m["zip_sha256"], digest(archive))
        content = package.read_zip(archive)
        self.assertEqual(m["files_sha256"], {k: digest(b) for k, b in content.items()})
        self.assertEqual(m["files_sha256"], d["package"]["files_sha256"])
        self.assertEqual(package.make_zip(content[package.FONT]), archive)
        self.assertEqual(content[package.PATCH], b"unit_font:\n  font_family: UoC2D1Serif\nunit_h: 14\n")
        self.assertIn(b"SIL OPEN FONT LICENSE Version 1.1", content[package.LICENSE])
        self.assertIn(b"Adobe Systems Incorporated", content[package.LICENSE])
        face = content[package.FONT]
        count = struct.unpack_from(">H", face, 4)[0]
        tables = {k: (offset, size) for k, _, offset, size in struct.iter_unpack(">4sIII", face[12:12+16*count])}
        self.assertTrue({b"cmap", b"CFF ", b"GPOS", b"GSUB", b"hmtx"}.issubset(tables))
        self.assertEqual(struct.unpack_from(">H", face, tables[b"maxp"][0]+4)[0], self.stats["glyphs"])
        self.assertEqual(self.stats["glyphs"], 63922+self.stats["blank"]+self.stats["variants"])
        self.assertLessEqual(self.stats["glyphs"], 65535)

    def test_names(self):
        s = self.stats
        names = build.short_names(self.titles)
        spelling = [names.get(n, t) for n, t in self.titles.items()]
        self.assertEqual(len(set(spelling)), 5392)
        ids = {int(row["n"]) for row in self.rows}
        self.assertEqual(len(ids), len(self.rows))
        self.assertTrue(ids <= self.titles.keys())
        self.assertEqual({int(r["n"]) for r in self.rows if int(r["short"])}, set(names))
        self.assertEqual((len(names), len(ids)), (121, 1854))
        self.assertEqual(s["adjacent"], sum(int(r["neighbor"]) for r in self.rows))
        self.assertEqual(s["rules"], len(ids)+s["prefix_rules"]+s["generated_rules"])
        self.assertEqual(s["generated_rules"], 198)
        self.assertEqual(s["prefix_rules"], 2)
        self.assertEqual(len(ids)+s["full_size_unmodified"], 5392)
        tiers = Counter(r["size"] for r in self.rows)
        tiers["22"] += s["full_size_unmodified"]
        self.assertEqual(dict(tiers), s["tiers"])
        for row in self.rows:
            n = int(row["n"])
            self.assertTrue(14 <= int(row["size"]) <= 22)
            self.assertEqual(bool(int(row["half"])), bool(set(names.get(n, self.titles[n])) & set("“”（）")))
            for scale in ("100", "150"):
                for k in ("margin", "subtitle", "marker"):
                    self.assertGreaterEqual(int(row[k+"_"+scale]), int(scale)//50)
                self.assertLessEqual(100*int(row["strong_hits_"+scale]), 12*int(row["strong_pixels_"+scale]))

    def test_rendering_and_scope(self):
        d, s = self.data, self.stats
        self.assertEqual((s["codepoints"], s["uvs"]), (43029, 9))
        self.assertEqual(d["subset_sha256"], read(HERE/"d1-serif.json")["fonts"]["subset"]["sha256"])
        self.assertEqual(set(d["checks"]), {"22", "33", "44"})
        for values in d["checks"].values():
            self.assertEqual((values["subset_equal"], values["untouched"], values["targeted"]), (5392, 3538, 1854))
            self.assertEqual(values["direct_reference_equal"], s["rules"])
            self.assertGreaterEqual(values["boundary_variants"], 37000)
            self.assertGreater(values["nested_positives"], 0)
            self.assertEqual(values["registered_tactical"], ["第517伞兵团战斗队"])
        aux = d["layout"]["auxiliary"]
        self.assertEqual(aux["tactical"]["outside_left_edge"], {})
        self.assertEqual(len(aux["generated"]["outside_left_edge"]), 2)
        self.assertEqual(len(aux["fallback"]["outside_left_edge"]), 5)
        for group in ("generated", "fallback"):
            self.assertTrue(all("ERR:" in t for t in aux[group]["outside_left_edge"]))
        bounds = aux["generated_range"]["bounds"]
        self.assertEqual(set(bounds), set(security.TYPES))
        for code, scales in bounds.items():
            for scale, row in scales.items():
                self.assertEqual(row["titles"], 99)
                self.assertEqual(set(row["types"]), set(security.TYPES[code]))
                self.assertLessEqual(row["max_model_fraction"], .12)
                self.assertGreaterEqual(row["min_marker"], int(scale)//50)
        for scale, row in d["layout"]["scales"].items():
            self.assertEqual((row["titles"], row["direct"], row["conditional"]), (5392, 9357, 1185))
            self.assertGreaterEqual(min(row[k] for k in ("min_frame", "min_marker", "min_subtitle")), int(scale)//50)
            self.assertLessEqual(row["max_model_fraction"][0], .12)
            self.assertGreaterEqual(row["min_anchor"], 0)
        self.assertEqual(d["package"]["styles_checked"], 31)
        self.assertTrue(d["cold_withdrawal"])
        self.assertEqual(d["package"]["sheet_changes"], ["unit.unit_font.font_family", "unit.unit_h"])
        self.assertFalse(d["package"]["resident_cross_language"]["automatic_isolation"])
        for n, widths in zip(build.ab.IDS, ([88, 132], [160, 240], [155, 232], [162, 243], [178, 267]), strict=True):
            sample = d["layout"]["samples"][str(n)]
            self.assertEqual(sample["widths"], widths)
            self.assertEqual(sample["display"], self.titles[n])


if __name__ == "__main__":
    unittest.main()
