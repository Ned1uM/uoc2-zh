"""D3 Alpha 2 mount contract. The full D1/D2 replay is run by d3_a2_mount.verify."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
D3, ROOT = HERE.parent, HERE.parents[1]
D2 = ROOT / "d2"
WHEEL = ROOT.parents[3] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"
with patch.object(sys, "path", [str(p) for p in (HERE, D3, ROOT / "stage2", D2, D2 / "a2", D2 / "a3",
                                                 D2 / "a4", ROOT / "v110", ROOT / "rc11", WHEEL)] + sys.path):
    import d3_a2_mount as mount
    import d3_carriers

CSS = b"#hq_name {font-family: UoC2D2Bonus4;}\n"
GAME = mount.replay_rc.a1.GAME
BASE = mount.rc.BASE
STABLE = mount.verify_stable.ARCHIVE


class MountContract(unittest.TestCase):
    def test_only_private_loader_uses_a2_scratch(self):
        self.assertEqual(mount.ENGINE.HERE, HERE)
        self.assertEqual(mount.d3_mount.ENGINE.HERE, D3)
        self.assertEqual(mount.a4_mount._engine.HERE, D2 / "a4")
        self.assertIsNot(mount.ENGINE, mount.a4_mount._engine)

    def test_rejects_out_of_scope_css_before_reading_archives(self):
        cases = (None, b"", CSS.decode(), b"#hq_name {font-size: 14px;}",
                 b"#hq_name, #general_name {font-family: UoC2D2Bonus4;}",
                 CSS + b"#cp_remaining {font-family: UoC2D2Bonus4;}",
                 CSS.replace(b";", b"; margin-bottom: -3px;"))
        with patch.object(mount, "_archives") as audit:
            for bad in cases:
                with self.subTest(css=bad), self.assertRaisesRegex(ValueError, "D3 CSS"):
                    mount.verify(GAME, BASE, STABLE, WHEEL, bad, b"OTTO")
            audit.assert_not_called()

    def test_rejects_malformed_font_input_before_reading_archives(self):
        with patch.object(mount, "_archives") as audit:
            for data in (None, b"", "OTTO", b"OTTO", b"body", bytearray(b"OTTO")):
                with self.subTest(data=data), self.assertRaisesRegex(ValueError, "OpenType"):
                    mount.verify(GAME, BASE, STABLE, WHEEL, CSS, data)
            audit.assert_not_called()


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and sys.dont_write_bytecode
                     and all(p.is_file() for p in (BASE, STABLE, WHEEL, GAME / "lib/uoc2/paths.pyc")),
                     "Requires the local Windows build, both release ZIPs and Python 3.14 -B")
class NativeMount(unittest.TestCase):
    def test_six_states_and_replay_callbacks_read_active_face(self):
        with ZipFile(STABLE) as archive:
            stable = archive.read(mount.ENGINE.ENHANCED + "/" + mount.FONT)
        with patch.object(sys, "path", [str(WHEEL), *sys.path]):
            derived = d3_carriers._add_rules(stable)
        observed, roots = [], []

        def observe(rt, work, base_zip, paths, sheets, dictionary, reference, inputs):
            selected = Path(paths.font_dir_abs(Path(mount.FONT).name))
            css = paths.ui_css_dir_abs(Path(mount.CSS).name)
            self.assertEqual(selected, work / "user" / mount.ENGINE.ENHANCED / mount.FONT)
            self.assertEqual(rt.p.INSTALLED, work / "reference")
            roots.append(work)
            observed.append((selected.read_bytes(), Path(css).read_bytes() if css else None))
            return {"callback": True}

        with (patch.object(mount, "_replay_inputs", return_value=None),
              patch.object(mount, "_replay_pair", side_effect=observe)):
            result = mount.verify(GAME, BASE, STABLE, WHEEL, CSS, derived)
        self.assertEqual(observed, [(derived, CSS), (stable, None)])
        self.assertEqual(len(set(roots)), 1)
        self.assertEqual(roots[0].parent, HERE)
        self.assertFalse(roots[0].exists())
        self.assertNotRegex(json.dumps(result), r"[A-Za-z]:[/\\]")
        states = result["states"]
        self.assertEqual(list(states), ["base", "d1_d2", "d1_d2_d3", "d1_d2_restored",
                                        "d1_d2_d3_remounted", "base_restored"])
        for before, after in (("base", "base_restored"), ("d1_d2", "d1_d2_restored"),
                              ("d1_d2_d3", "d1_d2_d3_remounted")):
            self.assertEqual(states[before], states[after])
        self.assertEqual(states["base"]["stock_css_checked"], 93)
        self.assertEqual(states["d1_d2_d3"]["hq_fonts"]["150"]["hq_name"],
                         dict(path="$ENHANCED/" + mount.FONT, px=30, sha256=mount.rc.digest(derived)))
        self.assertEqual(states["d1_d2_restored"]["shared_font_sha256"], mount.rc.digest(stable))
        self.assertEqual(states["d1_d2_restored"]["hq_fonts"], states["base"]["hq_fonts"])


if __name__ == "__main__":
    unittest.main()
