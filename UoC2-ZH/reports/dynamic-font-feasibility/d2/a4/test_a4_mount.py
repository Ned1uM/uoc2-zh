"""Check Alpha 4's stable pair, exact patch scope, shared headings and cold rollback."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), str(HERE.parent), str(HERE.parent / "a2"),
                                str(HERE.parent / "a3"), *sys.path]):
    import d2_isolation as a1
    import d2_isolation_test as fixtures
    import a2_mount as a2
    import a3_mount as a3
    import a4_mount as a4


EXPECTED = {
    "objective.objective_font": ("UoC2D2Obj4", "Bold", 16),
    "objective.bonus_name_font": ("UoC2D2Bonus4", "Bold", 14),
    "objective.bonus_description_font": ("UoC2D2Info4", "Regular", 14),
    "objective.subtitle_font": ("UoC2D2Obj4", "Bold", 12),
    "objective.title_font": ("UoC2D2Score4", "Bold", 25),
    "score.objective_font": ("UoC2D2Score4", "Bold", 15),
    "score.objective_font_turns": ("UoC2D2Info4", "Regular", 15),
    "score.title_font": ("UoC2D2Score4", "Bold", 25),
}
FACES = {name: weight for name, weight, _ in EXPECTED.values()}
LEGACY = {module.filename(family) for module in (a1, a2, a3) for family in module.FAMILIES}


class MountContract(unittest.TestCase):
    def test_four_faces_in_an_isolated_edition(self):
        self.assertEqual([a1.HERE, a2._engine.HERE, a3._engine.HERE, a4._engine.HERE],
                         [HERE.parent, HERE.parent / "a2", HERE.parent / "a3", HERE])
        self.assertEqual(a4.D2, {k: row[0] for k, row in EXPECTED.items()})
        self.assertEqual({f"UoC2D2{name}.ttf" for name in a4.RETIRED}, LEGACY)
        self.assertEqual(len(a4.FAMILIES), 4)
        entries = a4._engine._extensions(dict.fromkeys(FACES, b"fixture"))
        self.assertEqual(set(entries), {
            "config/ui/sheets/objective.patch.yml", "config/ui/sheets/score.patch.yml",
            *(f"assets/fonts/{name}-{weight}.ttf" for name, weight in FACES.items())})
        for engine in (a1, a2._engine, a3._engine):
            self.assertEqual(len(engine._extensions(dict.fromkeys(engine.FAMILIES, b"fixture"))),
                             len(engine.FAMILIES) + 2)

    def test_stable_pair_and_reject_drift_from_candidate(self):
        manifest = a4.D1_ZIP.parent / "manifest.json"
        stable = a4._stable_pair()
        self.assertEqual(a4.D1_ZIP, a1.RELEASE / "enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip")
        self.assertEqual(stable["zip_sha256"], "7504ab7c696c3785bd21696c77ca5804c1f34fd2c0f0b501df37a5074c0a4f19")
        self.assertEqual(stable["base_zip_sha256"], "11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217")
        read = Path.read_bytes
        for key in ("channel", "base_yaml_sha256", "files_sha256", "source_candidate_zip_sha256", "report_sha256"):
            def altered(path):
                return json.dumps(stable | {key: "changed"}).encode() if path == manifest else read(path)

            with self.subTest(key=key), patch.object(Path, "read_bytes", altered):
                with self.assertRaisesRegex(ValueError, "Wrong stable D1 pairing"):
                    a4._stable_pair()

    def test_refuse_missing_empty_nonbyte_and_extra_faces(self):
        valid = dict.fromkeys(FACES, b"fixture")
        for bad in ({}, valid | {"UoC2D2Info4": b""}, valid | {"UoC2D2Obj4": "text"},
                    valid | {"UoC2D2Score3": b"old"}):
            with self.subTest(keys=list(bad)), self.assertRaisesRegex(ValueError, "four nonempty"):
                a4.verify(fixtures.GAME, fixtures.BASE, a4.D1_ZIP, bad)

    def test_reject_extra_or_duplicate_keys_on_either_panel(self):
        read = Path.read_bytes
        for sheet in ("objective", "score"):
            for extra in (b"side_padding: 8\n", b"title_font:\n  font_family: UoC2D2Score4\n",
                          b"row_h: 29\n", b"small_title_size: 17\n"):
                def altered(path):
                    return read(path) + (extra if path.name == sheet + ".patch.yml" else b"")

                with self.subTest(sheet=sheet, extra=extra), patch.object(Path, "read_bytes", altered):
                    with self.assertRaisesRegex(ValueError, "Unexpected fields"):
                        a4._engine._extensions(dict.fromkeys(FACES, b"fixture"))

    def test_only_two_padding_changes_during_joint_load(self):
        original = {"unit": {"unit_h": 18}, "objective": {"side_padding": 12, "row_h": 30},
                    "score": {"side_padding": 12, "small_title_size": 18,
                              "subtitle_font": {"font_family": "A"}}}
        fields = a1.D1 | a4.D2
        for key in fields:
            sheet, style = key.split(".")
            original[sheet][style] = {"font_family": "A"}
        patched = deepcopy(original)
        patched["unit"]["unit_h"] = 16
        for panel in ("objective", "score"):
            patched[panel]["side_padding"] = 8
        for key, family in fields.items():
            sheet, style = key.split(".")
            patched[sheet][style]["font_family"] = family
        a4._engine._check_config(patched, original, fields)
        for sheet, key, value in (("objective", "side_padding", 12), ("score", "side_padding", 12),
                                  ("objective", "row_h", 29), ("score", "small_title_size", 19),
                                  ("score", "subtitle_font", {"font_family": "UoC2D2Obj4"}),
                                  ("objective", "title_font", {"font_family": "UoC2D2Obj4"}),
                                  ("unit", "unit_h", 17)):
            bad = deepcopy(patched)
            bad[sheet][key] = value
            with self.subTest(sheet=sheet, key=key), self.assertRaises(ValueError):
                a4._engine._check_config(bad, original, fields)
        for panel in ("objective", "score"):
            self.assertEqual(original[panel]["side_padding"], 12)
            for keep in ({}, a1.D1):
                restored = deepcopy(original)
                if keep:
                    restored["unit"] = patched["unit"]
                restored[panel]["side_padding"] = 8
                with self.subTest(panel=panel, keep=keep), self.assertRaises(ValueError):
                    a4._engine._check_config(restored, original, keep)


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and fixtures.GAME.is_dir()
                     and all(path.is_file() for path in (fixtures.BASE, a4.D1_ZIP, fixtures.WHEEL)),
                     "Requires Build 25892462, Python 3.14, FontTools wheel and stable archives")
class NativeMount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if a1._sha(fixtures.WHEEL.read_bytes()) != "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a":
            raise RuntimeError("Unexpected FontTools wheel")
        with patch.object(sys, "path", [str(fixtures.WHEEL), *sys.path]):
            cls.faces = {name: fixtures.marker(name, weight) for name, weight in FACES.items()}

    def test_reject_wrong_family_and_weight(self):
        for wrong in ({"UoC2D2Score4": self.faces["UoC2D2Bonus4"]},
                      {"UoC2D2Info4": fixtures.marker("UoC2D2Info4", "Bold")}):
            with self.subTest(keys=list(wrong)), self.assertRaisesRegex(ValueError, "Unexpected loaded face"):
                a4.verify(fixtures.GAME, fixtures.BASE, a4.D1_ZIP, self.faces | wrong)

    def test_shared_headings_and_two_withdrawals(self):
        seen = []

        def mounted(paths, unit):
            seen.append(Path(paths._user_packages_dir))
            self.assertEqual(unit["unit_font"]["font_family"], "UoC2D1Serif7")
            self.assertEqual(unit["unit_h"], 16)
            for name, weight in FACES.items():
                path = Path(paths.font_dir_abs(f"{name}-{weight}.ttf"))
                self.assertEqual(path.parent, seen[0] / a1.ENHANCED / "assets/fonts")
                self.assertEqual(path.read_bytes(), self.faces[name])
            for old in LEGACY:
                self.assertIsNone(paths.font_dir_abs(old))

        report = a4.verify(fixtures.GAME, fixtures.BASE, a4.D1_ZIP, self.faces, on_mounted=mounted)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].parent.exists())
        self.assertEqual((report["base_version"], report["d1_version"]), ("v1.5.3", "v1.0.0"))
        self.assertEqual(set(report["sheet_changes"]), {k + ".font_family" for k in EXPECTED}
                         | {"objective.side_padding", "score.side_padding"})
        self.assertTrue(report["withdrawn"] and report["d1_unchanged"] and report["mounted_callback"])
        self.assertEqual(report["styles_checked"], 31)
        self.assertEqual(report["resident_languages"], list(a1.LANGUAGES))
        self.assertFalse(report["live_game_tested"])
        states = report["states"]
        self.assertEqual(states["base"], states["base_restored"])
        self.assertEqual(states["d1"], states["d1_restored"])
        for name, state in states.items():
            for panel in ("objective", "score"):
                self.assertEqual(state[panel + "_side_padding"], 8 if name == "d1_d2" else 12)
        combined = states["d1_d2"]
        self.assertEqual(combined["unchanged_styles"], 22)
        self.assertEqual(combined["packages"], states["d1"]["packages"])
        opened = combined["opened"]
        self.assertEqual(len({opened[key]["path"] for key in EXPECTED}), 4)
        for field, spec in EXPECTED.items():
            row = opened[field]
            self.assertEqual((row["family"], row["style"], row["size"]), spec)
            self.assertEqual(row["sha256"], a1._sha(self.faces[spec[0]]))
            self.assertTrue(row["path"].endswith("/" + a4.filename(spec[0])))


if __name__ == "__main__":
    unittest.main()
