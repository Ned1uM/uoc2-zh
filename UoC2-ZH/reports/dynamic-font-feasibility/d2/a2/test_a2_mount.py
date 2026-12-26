"""Verify six mounted styles with named fixture faces and the native loader."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), str(HERE.parent), *sys.path]):
    import d2_isolation as a1
    import d2_isolation_test as fixtures
    import a2_mount as a2


EXPECTED = {
    "objective.objective_font": ("UoC2D2Obj2", "Bold", 16),
    "objective.bonus_name_font": ("UoC2D2Bonus2", "Bold", 14),
    "objective.bonus_description_font": ("UoC2D2Desc1", "Regular", 14),
    "objective.subtitle_font": ("UoC2D2Turn2", "Bold", 12),
    "score.objective_font": ("UoC2D2Score2", "Bold", 15),
    "score.objective_font_turns": ("UoC2D2Time2", "Regular", 15),
}


class MountContract(unittest.TestCase):
    def test_edition_is_private(self):
        self.assertIsNot(a2._engine, a1)
        self.assertEqual(a1.HERE, HERE.parent)
        self.assertEqual(a2._engine.HERE, HERE)
        self.assertEqual(a2.RELEASE, a1.RELEASE)
        self.assertEqual(a2._engine.STAGE, a1.STAGE)
        self.assertEqual(set(a1.FAMILIES), {"UoC2D2Obj1", "UoC2D2Bonus1", "UoC2D2Desc1", "UoC2D2Score1"})
        self.assertEqual(a2.D2, {field: spec[0] for field, spec in EXPECTED.items()})
        self.assertEqual(len(a1._extensions(dict.fromkeys(a1.FAMILIES, b"fixture"))), 6)
        entries = a2._engine._extensions(dict.fromkeys(a2.FAMILIES, b"fixture"))
        self.assertEqual(set(entries), {
            "config/ui/sheets/objective.patch.yml", "config/ui/sheets/score.patch.yml",
            *(f"assets/fonts/{name}-{weight}.ttf" for name, weight, _ in EXPECTED.values())})

    def test_refuse_missing_empty_and_old_faces(self):
        valid = dict.fromkeys(a2.FAMILIES, b"fixture")
        wrong = valid.copy()
        wrong["UoC2D2Score1"] = wrong.pop("UoC2D2Score2")
        for fonts in ({}, wrong, valid | {"UoC2D2Time2": b""}, valid | {"UoC2D2Score1": b"extra"}):
            with self.subTest(keys=list(fonts)), self.assertRaisesRegex(ValueError, "six nonempty"):
                a2.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, fonts)


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and fixtures.GAME.is_dir()
                     and all(path.is_file() for path in (fixtures.BASE, fixtures.D1, fixtures.WHEEL)),
                     "Requires Build 25892462, Python 3.14, FontTools wheel and paired archives")
class NativeMount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if a1._sha(fixtures.WHEEL.read_bytes()) != "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a":
            raise RuntimeError("Unexpected FontTools wheel")
        with patch.object(sys, "path", [str(fixtures.WHEEL), *sys.path]):
            cls.faces = {name: fixtures.marker(name, weight) for name, weight, _ in EXPECTED.values()}

    def test_swapped_new_fields_rejected(self):
        for new, other in (("UoC2D2Turn2", "UoC2D2Obj2"), ("UoC2D2Time2", "UoC2D2Desc1")):
            with self.subTest(new=new), self.assertRaisesRegex(ValueError, "Unexpected loaded face"):
                a2.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, self.faces | {new: self.faces[other]})

    def test_loaded_styles_and_two_withdrawals(self):
        paths_seen = []

        def mounted(paths, unit):
            paths_seen.append(Path(paths._user_packages_dir))
            self.assertEqual(unit["unit_font"]["font_family"], "UoC2D1Serif7")
            for name, weight, _ in EXPECTED.values():
                path = Path(paths.font_dir_abs(f"{name}-{weight}.ttf"))
                self.assertEqual(path.parent, paths_seen[0] / a1.ENHANCED / "assets/fonts")
                self.assertEqual(path.read_bytes(), self.faces[name])
            for name in set(a1.FAMILIES) - set(a2.FAMILIES):
                self.assertIsNone(paths.font_dir_abs(a1.filename(name)))

        result = a2.verify(fixtures.GAME, fixtures.BASE, fixtures.D1, self.faces, on_mounted=mounted)
        self.assertEqual(len(paths_seen), 1)
        self.assertFalse(paths_seen[0].parent.exists())
        self.assertEqual(result, json.loads(json.dumps(result)))
        self.assertEqual(set(result["sheet_changes"]), {k + ".font_family" for k in EXPECTED})
        self.assertTrue(result["withdrawn"] and result["d1_unchanged"] and result["mounted_callback"])
        states = result["states"]
        self.assertEqual(states["base"], states["base_restored"])
        self.assertEqual(states["d1"], states["d1_restored"])
        combined = states["d1_d2"]
        self.assertEqual(combined["unchanged_styles"], 24)
        self.assertEqual(combined["packages"], states["d1"]["packages"])
        for field, spec in EXPECTED.items():
            row = combined["opened"][field]
            self.assertEqual((row["family"], row["style"], row["size"]), spec)
            self.assertEqual(row["sha256"], a1._sha(self.faces[spec[0]]))


if __name__ == "__main__":
    unittest.main()
