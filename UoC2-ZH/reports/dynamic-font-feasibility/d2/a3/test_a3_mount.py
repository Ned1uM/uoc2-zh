"""Alpha 3 patch allowlist, shared font bindings and native rollback."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), str(HERE.parent), str(HERE.parent / "a2"), *sys.path]):
    import d2_isolation as a1
    import d2_isolation_test as fixtures
    import a2_mount as a2
    import a3_mount as a3


EXPECTED = {
    "objective.objective_font": ("UoC2D2Obj3", "Bold", 16),
    "objective.bonus_name_font": ("UoC2D2Bonus3", "Bold", 14),
    "objective.bonus_description_font": ("UoC2D2Info3", "Regular", 14),
    "objective.subtitle_font": ("UoC2D2Obj3", "Bold", 12),
    "score.objective_font": ("UoC2D2Score3", "Bold", 15),
    "score.objective_font_turns": ("UoC2D2Info3", "Regular", 15),
}
FACES = {name: weight for name, weight, _ in EXPECTED.values()}
LEGACY = {module.filename(family) for module in (a1, a2) for family in module.FAMILIES}


class MountContract(unittest.TestCase):
    def test_isolated_editions_and_four_files(self):
        self.assertEqual([a1.HERE, a2._engine.HERE, a3._engine.HERE],
                         [HERE.parent, HERE.parent / "a2", HERE])
        self.assertEqual(a3.D2, {k: row[0] for k, row in EXPECTED.items()})
        self.assertEqual({f"UoC2D2{name}.ttf" for name in a3.RETIRED}, LEGACY)
        self.assertEqual(len(a3.FAMILIES), 4)
        entries = a3._engine._extensions(dict.fromkeys(FACES, b"fixture"))
        self.assertEqual(set(entries), {
            "config/ui/sheets/objective.patch.yml", "config/ui/sheets/score.patch.yml",
            *(f"assets/fonts/{name}-{weight}.ttf" for name, weight in FACES.items())})
        for module in (a1, a2._engine):
            self.assertEqual(len(module._extensions(dict.fromkeys(module.FAMILIES, b"fixture"))),
                             len(module.FAMILIES) + 2)

    def test_refuse_missing_empty_and_extra_faces(self):
        valid = dict.fromkeys(FACES, b"fixture")
        for bad in ({}, valid | {"UoC2D2Info3": b""}, valid | {"UoC2D2Turn2": b"old"}):
            with self.subTest(keys=list(bad)), self.assertRaisesRegex(ValueError, "four nonempty"):
                a3.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, bad)

    def test_patch_rejects_extra_or_duplicate_keys(self):
        read = Path.read_bytes
        for sheet, extra in (("objective", b"side_padding: 8\n"), ("objective", b"row_h: 29\n"),
                             ("score", b"side_padding: 8\n")):
            def altered(path):
                return read(path) + (extra if path.name == sheet + ".patch.yml" else b"")

            with self.subTest(sheet=sheet, extra=extra), patch.object(Path, "read_bytes", altered):
                with self.assertRaisesRegex(ValueError, "Unexpected fields"):
                    a3._engine._extensions(dict.fromkeys(FACES, b"fixture"))

    def test_only_expected_geometry_with_d2(self):
        original = {"objective": {"side_padding": 12, "row_h": 30}, "score": {"side_padding": 12},
                    "unit": {"unit_h": 18}}
        fields = a1.D1 | a3.D2
        for key in fields:
            sheet, style = key.split(".")
            original[sheet][style] = {"font_family": "A"}
        patched = deepcopy(original)
        patched["unit"]["unit_h"] = 16
        patched["objective"]["side_padding"] = 8
        for key, family in fields.items():
            sheet, style = key.split(".")
            patched[sheet][style]["font_family"] = family
        a3._engine._check_config(patched, original, fields)
        self.assertEqual(original["objective"]["side_padding"], 12)
        for sheet, key, value in (("objective", "side_padding", 12), ("objective", "row_h", 29),
                                  ("score", "side_padding", 8), ("unit", "unit_h", 17)):
            bad = deepcopy(patched)
            bad[sheet][key] = value
            with self.subTest(sheet=sheet, key=key), self.assertRaises(ValueError):
                a3._engine._check_config(bad, original, fields)
        restored = deepcopy(original)
        restored["objective"]["side_padding"] = 8
        with self.assertRaises(ValueError):
            a3._engine._check_config(restored, original, {})


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and fixtures.GAME.is_dir()
                     and all(path.is_file() for path in (fixtures.BASE, fixtures.D1, fixtures.WHEEL)),
                     "Requires Build 25892462, Python 3.14, FontTools wheel and paired archives")
class NativeMount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if a1._sha(fixtures.WHEEL.read_bytes()) != "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a":
            raise RuntimeError("Unexpected FontTools wheel")
        with patch.object(sys, "path", [str(fixtures.WHEEL), *sys.path]):
            cls.faces = {name: fixtures.marker(name, weight) for name, weight in FACES.items()}

    def test_reject_wrong_family_and_weight(self):
        for wrong in ({"UoC2D2Obj3": self.faces["UoC2D2Bonus3"]},
                      {"UoC2D2Info3": fixtures.marker("UoC2D2Info3", "Bold")}):
            with self.subTest(keys=list(wrong)), self.assertRaisesRegex(ValueError, "Unexpected loaded face"):
                a3.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, self.faces | wrong)

    def test_shared_faces_and_two_withdrawals(self):
        seen = []

        def mounted(paths, unit):
            seen.append(Path(paths._user_packages_dir))
            self.assertEqual(unit["unit_font"]["font_family"], "UoC2D1Serif7")
            for name, weight in FACES.items():
                path = Path(paths.font_dir_abs(f"{name}-{weight}.ttf"))
                self.assertEqual(path.parent, seen[0] / a1.ENHANCED / "assets/fonts")
                self.assertEqual(path.read_bytes(), self.faces[name])
            for old in LEGACY:
                self.assertIsNone(paths.font_dir_abs(old))

        result = a3.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, self.faces, on_mounted=mounted)
        self.assertEqual(len(seen), 1)
        self.assertFalse(seen[0].parent.exists())
        self.assertEqual(set(result["sheet_changes"]),
                         {k + ".font_family" for k in EXPECTED} | {"objective.side_padding"})
        self.assertTrue(result["withdrawn"] and result["d1_unchanged"] and result["mounted_callback"])
        states = result["states"]
        self.assertEqual(states["base"], states["base_restored"])
        self.assertEqual(states["d1"], states["d1_restored"])
        for name, state in states.items():
            self.assertEqual(state["objective_side_padding"], 8 if name == "d1_d2" else 12)
        combined = states["d1_d2"]
        self.assertEqual(combined["unchanged_styles"], 24)
        self.assertEqual(combined["packages"], states["d1"]["packages"])
        opened = combined["opened"]
        self.assertEqual(len({opened[key]["path"] for key in EXPECTED}), 4)
        for field, spec in EXPECTED.items():
            row = opened[field]
            self.assertEqual((row["family"], row["style"], row["size"]), spec)
            self.assertEqual(row["sha256"], a1._sha(self.faces[spec[0]]))
            self.assertTrue(row["path"].endswith("/" + a3.filename(spec[0])))


if __name__ == "__main__":
    unittest.main()
