"""Verify the published D1 Alpha 1 archive without the game or FontTools."""

import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import unittest
from zipfile import ZIP_STORED, ZipFile

HERE = Path(__file__).resolve().parent
RELEASE = HERE.parents[2] / "release"
ALPHA = RELEASE / "d1-alpha1"
STABLE = RELEASE / "v1.5.1"
PACKAGE = "UoC2-ZH-D1-Alpha1"
BASE = "UoC2_ZH_Proofread"
ARCHIVE = PACKAGE + ".zip"
PATCH = "config/ui/sheets/unit.patch.yml"
FONT = "assets/fonts/UoC2D1Alpha-Bold.ttf"
PATCH_BYTES = b"unit_font:\n  font_family: UoC2D1Alpha\nunit_h: 18\n"
FILES = {PATCH, FONT, "OFL.txt", "README.txt"}
OFL_SHA = "9401f4050f1b66c26b6ccdc8b0e14a3c1cc37aac122eda84386f25854a9bec72"
BASE_ARCHIVE = f"{BASE}-v1.5.1.zip"
BASE_YAML = f"{BASE}/localization/chi/strings.yml"
LANGUAGES = {"chi", "eng", "jpn", "kor", "rus", "ger"}


def digest(data):
    return sha256(data).hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def indexed_csv(path):
    with path.open(encoding="utf8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    by_n = {row["n"]: row for row in rows}
    if len(by_n) != len(rows) or any(not n.isdecimal() for n in by_n):
        raise ValueError(f"Invalid or repeated primary title ID in {path.name}")
    return by_n


def zip_contents(blob, root, expected):
    """Verify the actual entries instead of trusting the manifest's inventory."""
    qualified = {f"{root}/{name}" for name in expected}
    with ZipFile(BytesIO(blob)) as archive:
        entries = archive.infolist()
        if (len(entries) != len(qualified) or {entry.orig_filename for entry in entries} != qualified
                or any(entry.is_dir() or entry.filename != entry.orig_filename for entry in entries)):
            raise ValueError("Unexpected ZIP inventory")
        return {entry.filename.removeprefix(root + "/"): archive.read(entry) for entry in entries}


class ExistingInputsTest(unittest.TestCase):
    def test_remaining_rows_match_previous_acceptance(self):
        acceptance = read_json(HERE / "d1-acceptance.json")
        remaining_path = HERE / "d1-remaining.csv"
        remaining = indexed_csv(remaining_path)
        names = indexed_csv(HERE / "d1-alpha-names.csv")
        failures = acceptance["failures"]
        counts = acceptance["counts"]
        self.assertEqual(digest(remaining_path.read_bytes()), acceptance["remaining_sha256"])
        self.assertEqual(set(remaining), set(failures))
        self.assertEqual(set(names), set(remaining))
        self.assertEqual(len(remaining), 54)
        self.assertEqual(sum(bool(row["display"]) for row in names.values()), 39)
        self.assertEqual(acceptance["margins"], [2, 3])
        self.assertIs(acceptance["live"], False)
        self.assertIs(acceptance["restored"], True)
        pair_deficit = counts["direct_pairs"] - counts["direct_pass"] + counts["segment_pairs"] - counts["segment_pass"]
        self.assertEqual(pair_deficit, 84)
        self.assertEqual(sum(int(row["failed_types"]) for row in remaining.values()), pair_deficit)
        for n, variant in names.items():
            with self.subTest(n=n):
                row = remaining[n]
                self.assertTrue(row["title"] and variant["reason"])
                self.assertNotEqual(variant["display"], row["title"])
                types = failures[n]["types"]
                self.assertEqual(int(row["failed_types"]), len(types))
                for i, scale in enumerate((100, 150)):
                    self.assertEqual(int(row[f"gap_{scale}"]), min(value[i][0] for value in types.values()))
                    self.assertEqual(int(row[f"body_hits_{scale}"]), failures[n]["max_hits"][i][1])

    def test_reject_changed_archive_inventory(self):
        result = BytesIO()
        with ZipFile(result, "w", ZIP_STORED) as archive:
            archive.writestr(f"{PACKAGE}/{PATCH}", PATCH_BYTES)
            archive.writestr(f"{PACKAGE}/../extra", b"unexpected")
        with self.assertRaises(ValueError):
            zip_contents(result.getvalue(), PACKAGE, {PATCH})


class ReleaseArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = read_json(ALPHA / "manifest.json")
        cls.report_path = HERE / "d1-alpha.json"
        cls.report = read_json(cls.report_path)
        cls.package = cls.report["package"]
        cls.stable = read_json(STABLE / "manifest.json")

    def test_manifest_zip_and_detached_files(self):
        m, package = self.manifest, self.package
        self.assertEqual(m["build"], 25892462)
        self.assertEqual(m["channel"], "alpha")
        self.assertEqual(m["version"], "D1 Alpha 1")
        self.assertEqual(m["archive"], ARCHIVE)
        self.assertEqual(m["report_sha256"], digest(self.report_path.read_bytes()))
        self.assertIs(m["live_game_tested"], False)
        self.assertIs(package["live_game_tested"], False)
        self.assertEqual(package["build"], m["build"])
        self.assertEqual(package["package"], PACKAGE)

        blob = (ALPHA / ARCHIVE).read_bytes()
        self.assertEqual(digest(blob), m["zip_sha256"])
        self.assertEqual(package["zip_sha256"], m["zip_sha256"])
        data = zip_contents(blob, PACKAGE, FILES)
        self.assertEqual({name: digest(value) for name, value in data.items()}, package["files_sha256"])
        self.assertEqual(data[PATCH], PATCH_BYTES)
        self.assertEqual(data[FONT][:4], b"\x00\x01\x00\x00")
        self.assertEqual(data["OFL.txt"], (ALPHA / "OFL.txt").read_bytes())
        self.assertEqual(digest(data["OFL.txt"]), OFL_SHA)
        self.assertEqual(data["README.txt"], (ALPHA / "README.txt").read_bytes())
        instructions = data["README.txt"].decode("utf-8-sig")
        self.assertIn(".uoc2", instructions)
        self.assertIn("v1.5.1", instructions)
        self.assertRegex(instructions, r"(?i)离线|offline")
        self.assertRegex(instructions, r"(?:尚未|未曾|没有)(?:启动游戏实测|进行实机测试|实机)")
        self.assertNotRegex(instructions, r"(?i)已通过实机|已完成实机|已验证实机|live gameplay tested successfully")

    def test_stable_archive_and_dictionary_fingerprints(self):
        stable, m = self.stable, self.manifest
        self.assertEqual(stable["build"], m["build"])
        self.assertEqual(stable["version"], m["base_version"])
        self.assertEqual(m["base_version"], "v1.5.1")
        self.assertEqual(stable["channel"], "stable")
        self.assertEqual(stable["archive"], BASE_ARCHIVE)
        self.assertEqual(stable["zip_sha256"], m["base_zip_sha256"])
        self.assertIs(stable["game_tested"], True)
        blob = (STABLE / BASE_ARCHIVE).read_bytes()
        self.assertEqual(digest(blob), m["base_zip_sha256"])
        data = zip_contents(blob, BASE, {"localization/chi/strings.yml"})
        self.assertEqual(digest(data["localization/chi/strings.yml"]), stable["yaml_sha256"])

    def test_package_activation_withdrawal_and_language_boundary(self):
        package = self.package
        withdrawn = package["withdrawn"]
        self.assertEqual(package["styles_checked"], 31)
        self.assertCountEqual(package["font_styles_opened"], ["unit.unit_font", "unit.unit_type_font", "unit.value_font"])
        self.assertCountEqual(package["sheet_changes"], ["unit.unit_font.font_family", "unit.unit_h"])
        self.assertEqual(withdrawn["packages"], [BASE])
        self.assertEqual(withdrawn["unit_h"], 28)
        self.assertTrue(withdrawn["title"]["opened"])
        self.assertTrue(withdrawn["title"]["path"].startswith("$GAME/"))
        self.assertNotEqual(withdrawn["title"]["sha256"], package["files_sha256"][FONT])

        rows = package["prestart"]
        self.assertEqual(len(rows), len(LANGUAGES))
        self.assertEqual({row["effective"] for row in rows}, LANGUAGES)
        chinese = next(row for row in rows if row["effective"] == "chi")
        for row in [*rows, *package["uncertain_prestart"], withdrawn]:
            self.assertEqual(row["base_dictionary_path"], f"$USER_PACKAGES/{BASE_YAML}")
            self.assertEqual(row["base_dictionary_sha256"], self.stable["yaml_sha256"])
        for row in rows:
            with self.subTest(language=row["effective"]):
                language = row["effective"]
                self.assertEqual((row["requested"], row["confirmed"]), (language, language))
                self.assertIs(row["exposed"], language == "chi")
                if language != "chi":
                    self.assertEqual(row["packages"], [BASE])
                    self.assertEqual(row["unit_h"], withdrawn["unit_h"])
                    self.assertEqual(row["unit_inputs"], withdrawn["unit_inputs"])
                    self.assertTrue(row["title"]["opened"])
                    self.assertTrue(row["title"]["path"].startswith("$GAME/"))
                else:
                    self.assertCountEqual(row["packages"], [BASE, PACKAGE])
                    self.assertEqual(row["unit_h"], 18)
                    self.assertEqual(row["unit_inputs"], [*withdrawn["unit_inputs"], f"$USER_PACKAGES/{PACKAGE}/{PATCH}"])
                    self.assertEqual(row["title"]["sha256"], package["files_sha256"][FONT])
                    self.assertEqual(row["title"]["path"], f"$USER_PACKAGES/{PACKAGE}/{FONT}")
                    self.assertTrue(row["title"]["opened"])
                    self.assertEqual(row["other_fonts_sha256"], withdrawn["other_fonts_sha256"])

        uncertain = package["uncertain_prestart"]
        self.assertCountEqual([(row["requested"], row["confirmed"]) for row in uncertain],
                              [(None, "chi"), ("chi", None), ("chi", "jpn")])
        for row in uncertain:
            self.assertIs(row["exposed"], False)
            baseline = next(item for item in rows if item["effective"] == row["effective"])
            for field in ("packages", "unit_inputs", "unit_h", "title", "other_fonts_sha256"):
                self.assertEqual(row[field], (withdrawn if row["effective"] == "chi" else baseline)[field])

        resident = package["resident_cross_language"]
        self.assertIs(resident["automatic_isolation"], False)
        self.assertEqual(set(resident["active_languages"]), LANGUAGES)
        self.assertEqual(resident["active_title"], chinese["title"])
        self.assertEqual(resident["startup_disabled_stays_disabled"], withdrawn["title"])

    def test_fifty_four_adjustments_and_final_acceptance_totals(self):
        acceptance = read_json(HERE / "d1-acceptance.json")
        remaining = indexed_csv(HERE / "d1-remaining.csv")
        names = indexed_csv(HERE / "d1-alpha-names.csv")
        counts, prior = self.report["counts"], acceptance["counts"]
        self.assertEqual(set(counts), set(prior))
        self.assertEqual(counts["titles_pass"], 5392)
        self.assertEqual(counts["titles_clear"], counts["titles_pass"])
        self.assertEqual(counts["titles_pass"] - prior["titles_pass"], len(remaining))
        recovered_pairs = 0
        for group in ("direct", "segment"):
            self.assertEqual(counts[group + "_pairs"], prior[group + "_pairs"])
            self.assertEqual(counts[group + "_pass"], counts[group + "_pairs"])
            recovered_pairs += counts[group + "_pass"] - prior[group + "_pass"]
        self.assertEqual(recovered_pairs, sum(int(row["failed_types"]) for row in remaining.values()))

        changes = self.report["changes"]
        self.assertEqual(set(changes), set(remaining))
        self.assertEqual(set(changes), set(names))
        self.assertEqual(len(changes), 54)
        self.assertEqual(sum(row["original"] != row["display"] for row in changes.values()), 39)
        for n, value in changes.items():
            with self.subTest(n=n):
                self.assertEqual(value["original"], remaining[n]["title"])
                self.assertEqual(value["display"], names[n]["display"] or remaining[n]["title"])
                self.assertEqual(len(value["widths"]), 2)
                self.assertTrue(all(type(size) is int and size > 0 for size in value["widths"]))
                self.assertEqual(len(value["clearance"]), 2)
                for limits, margin in zip(value["clearance"], acceptance["margins"], strict=True):
                    self.assertEqual(len(limits), 3)
                    self.assertTrue(all(type(number) is int and number >= margin for number in limits))

    def test_full_coverage_and_precise_title_guards(self):
        r = self.report
        self.assertEqual(r["codepoints"], 9440)
        self.assertEqual(r["fallback_count"], 27)
        self.assertEqual(r["diagnostic_overflow"], 5)
        self.assertIs(r["restored"], True)
        self.assertIs(r["live"], False)
        for key in ("inputs", "images"):
            for filename, sha in r[key].items():
                self.assertEqual(Path(filename).name, filename)
                self.assertEqual(digest((HERE / filename).read_bytes()), sha)
        self.assertEqual(r["rules"], dict(exact_per_size=55, boundaries_per_size=770,
                                         auxiliary_per_size=33, pixels=[22, 33, 44], plain_per_ui_size=3804))
        repair = r["coverage_repair"]
        self.assertEqual((repair["n"], repair["title"], repair["tier"]), (15509, "哈特内克战斗群", "narrow"))
        self.assertEqual(repair["old_clearance"][0][0], 0)
        for gaps, required in zip(repair["clearance"], r["margins"], strict=True):
            self.assertGreaterEqual(min(gaps), required)

    def test_display_labels_retain_ids_and_are_unique(self):
        entries = read_json(HERE.parents[2] / "translation_status.json")["entries"]
        texts = {row["n"]: row["text"] for row in entries}
        pairs = read_json(HERE / "d1-roster.json")["pairs"]
        labels = {int(n): texts[int(n)] for n in pairs}
        for n, item in self.report["changes"].items():
            self.assertIn(int(n), item["ids"])
            self.assertTrue(all(texts[k] == item["original"] for k in item["ids"]))
            name = item["display"]
            labels[int(n)] = name
            self.assertEqual(len(item["deltas"]), len(name))
            self.assertEqual(item["deltas"][-1], 0)
            for i in range(len(name)-1):
                if name[i:i+2].isdecimal():
                    self.assertEqual(item["deltas"][i], 0)
        self.assertEqual(len(set(labels.values())), 5392)


if __name__ == "__main__":
    unittest.main()
