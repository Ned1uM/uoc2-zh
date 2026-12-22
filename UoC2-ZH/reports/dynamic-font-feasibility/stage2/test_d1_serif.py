"""Validate the A/B evidence using only the standard library and committed inputs."""
import hashlib
import json
from pathlib import Path
import struct
import unittest

HERE = Path(__file__).resolve().parent
IDS = ("15007", "15830", "11865", "11866", "10798")
MARKS = "“”（）"


def read(name):
    return json.loads((HERE / name).read_bytes())


class SerifArchive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = read("d1-serif.json")

    def test_baselines_and_mapping(self):
        d = self.data
        self.assertEqual((d["build"], d["stable"], d["language"]), (25892462, "v1.5.1", "chi"))
        self.assertIs(d["live"], False)
        self.assertIs(d["installed"], False)
        self.assertIs(d["restored"], True)
        alpha = read("../../../release/d1-alpha1/manifest.json")
        self.assertEqual(d["alpha1_sha256"], alpha["files_sha256"]["assets/fonts/UoC2D1Alpha-Bold.ttf"])
        original = read("../probe-evidence.json")["before_hashes"]
        fonts = d["fonts"]
        self.assertEqual(fonts["original"]["sha256"], original["_packages/base/assets/fonts/NotoSerifCJKsc-Bold.otf"])
        self.assertEqual(fonts["original"]["glyphs"], 65535)
        self.assertEqual({f["cmap"] for f in fonts.values()}, {43029})
        self.assertLess(fonts["subset"]["glyphs"], fonts["selected"]["glyphs"])
        self.assertLess(fonts["selected"]["glyphs"], 65535)
        self.assertEqual(len({f["sha256"] for f in fonts.values()}), 4)

    def test_titles_and_switches(self):
        d = self.data
        texts = {str(r["n"]): r["text"] for r in read("../../../translation_status.json")["entries"]}
        pairs = read("d1-roster.json")["pairs"]
        self.assertEqual(set(d["cases"]), set(IDS))
        for n, case in d["cases"].items():
            self.assertEqual(texts[n], case["title"])
            self.assertIn(case["type"], pairs[n])
        self.assertEqual([d["cases"][n]["unit_id"] for n in IDS], [21, 3, 22, 1, 4])
        self.assertEqual(set(d["checks"]), {"22", "33"})
        for values in d["checks"].values():
            self.assertEqual(values["subset_equal"], len(pairs))
            self.assertEqual(values["untouched"] + values["targeted"], len(pairs))
            self.assertEqual(values["targeted"], values["direct_reference_equal"])
            self.assertEqual(values["targeted"], 3)
            self.assertEqual(values["switches"], 5)
            self.assertEqual(values["same_glyph_aliases"], {"U+2F08": True, "U+2EE2": True})
            self.assertGreaterEqual(values["boundary_variants"], 50)
            self.assertGreaterEqual(values["auxiliary"], 33)

    def test_spacing_and_geometry(self):
        d = self.data
        tables = d["results"]
        self.assertEqual(d["scales"], [100, 150])
        self.assertEqual(set(tables), {"base", "alpha1", "full", "selected"})
        for scale in d["scales"]:
            for n in IDS:
                k = str(scale)
                case = d["cases"][n]
                base, older, full, row = (tables[t][n][k] for t in ("base", "alpha1", "full", "selected"))
                self.assertEqual(older["model_body_hits"], 0)
                self.assertTrue(row["fits_without_model"])
                a, b, c, e = row["ink_bounds"]
                self.assertEqual([a-1, b-1], [row["left_margin"], row["top_margin"]])
                self.assertEqual(row["right_anchor_margin"], (236 if scale == 100 else 355) - c)
                self.assertGreater(e, b)
                self.assertGreater(c, a)
                self.assertGreaterEqual(min(row["left_margin"], row["right_margin"], row["top_margin"],
                                            row["subtitle_gap"], row["marker_gap"]), scale//50)
                self.assertEqual(row["subtitle_hits"] + row["marker_hits"], 0)
                self.assertLessEqual(row["model_strong_hits"], row["model_body_hits"])
                self.assertLessEqual(row["model_strong_hits"], row["strong_pixels"])
                self.assertAlmostEqual(row["model_body_hit_fraction"], row["model_body_hits"]/row["body_pixels"])
                if n in IDS[:2]:
                    self.assertEqual((case["design"], case["halt"]), (22, False))
                    self.assertEqual(base, row)
                    self.assertEqual(full, row)
                else:
                    self.assertTrue(case["halt"])
                    self.assertLess(row["width"], full["width"])
                    self.assertLess(full["width"], base["width"])
                    self.assertNotEqual(row["sha256"], full["sha256"])
                    count = sum(ch in MARKS for ch in case["title"])
                    expected = case["design"] * scale / 100 * count / 2
                    self.assertAlmostEqual(full["width"] - row["width"], expected, delta=count + 1)
                    self.assertLess(row["model_strong_hits"], base["model_strong_hits"])
            self.assertLess(tables["base"]["10798"][str(scale)]["left_margin"], 0)

    def test_compare_anchors_and_larger_centauro(self):
        d = self.data
        self.assertEqual(d["title_y"], 14)
        controls = d["anchor_controls"]
        self.assertEqual({name: row["y"] for name, row in controls.items()},
                         {"alpha1": 18, "candidate": 18, "original": 28})
        extra = d["additional_10798"]
        for scale in d["scales"]:
            k = str(scale)
            for n in IDS:
                current = d["results"]["selected"][n][k]
                historical = controls["candidate"]["samples"][n][d["scales"].index(scale)]
                self.assertLessEqual(current["model_strong_hits"], historical[3])
            for step in (16, 18):
                full = extra[f"full{step}"]["measurements"][k]
                half = extra[f"half{step}"]["measurements"][k]
                # The two rendered extents round independently at the pixel boundary.
                self.assertAlmostEqual(full["width"] - half["width"], step * scale / 50, delta=1)
                expected_widths = {(100, 16): (236, 203), (150, 16): (353, 305),
                                   (100, 18): (265, 229), (150, 18): (398, 344)}
                self.assertEqual((full["width"], half["width"]), expected_widths[scale, step])
                self.assertGreater(half["left_margin"], 0)
                self.assertLess(half["marker_gap"], 0)
                self.assertGreater(half["marker_hits"], 0)
                self.assertFalse(half["fits_without_model"])

    def test_boards(self):
        images = self.data["images"]
        self.assertEqual(set(images), {"d1-serif-100.png", "d1-serif-150.png"})
        for scale in (100, 150):
            name = f"d1-serif-{scale}.png"
            blob = (HERE/name).read_bytes()
            self.assertEqual(blob[:8], b"\x89PNG\r\n\x1a\n")
            self.assertEqual(hashlib.sha256(blob).hexdigest(), images[name])
            w, h = struct.unpack(">II", blob[16:24])
            self.assertGreaterEqual(w, 900 if scale == 100 else 1200)
            self.assertGreaterEqual(h, 600)


if __name__ == "__main__":
    unittest.main()
