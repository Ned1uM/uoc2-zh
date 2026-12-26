"""D3 offline path selection. The sample bytes carry no layout claim."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import d3_mount as mount


GAME = Path(os.environ.get("UOC2_GAME", r"E:\Steam\steamapps\common\Unity of Command 2"))
BASE = mount.rc.BASE
CANDIDATE = mount.rc.FOLDER / mount.rc.ZIP
SAMPLE = b"/* D3 path probe */\n"
MEMBER = "config/ui/css/hq_sheet_chi.css"


class MountContract(unittest.TestCase):
    def test_only_the_private_loader_uses_d3_scratch(self):
        self.assertEqual(mount.ENGINE.HERE, Path(__file__).resolve().parent)
        self.assertEqual(mount.a4_mount._engine.HERE, mount.ENGINE.HERE.parent / "d2/a4")
        self.assertIsNot(mount.ENGINE, mount.a4_mount._engine)
        self.assertEqual(mount.CSS, MEMBER)

    def test_refuse_empty_or_nonbyte_payload_before_any_mount(self):
        with patch.object(mount.ENGINE, "_scratch") as scratch:
            for css in (None, "", b"", b" \t\n", bytearray(SAMPLE)):
                with self.subTest(css=css), self.assertRaisesRegex(ValueError, "CSS"):
                    mount.verify(GAME, BASE, CANDIDATE, css)
            scratch.assert_not_called()

    def test_css_source_and_bytes_are_checked_independently(self):
        base, active = Path("stock"), Path("candidate")
        original = {name: base / mount.CSS_DIR / name for name in ("hq_sheet.css", "sheet.css", "shared.css")}
        target = Path(MEMBER).name
        rt = SimpleNamespace(p=SimpleNamespace(BASE=base, sha=lambda _: "expected"))
        for overrides, digest, error in (
                ({}, "expected", "HQ CSS source"),
                ({target: base / MEMBER}, "expected", "HQ CSS source"),
                ({target: active / MEMBER}, None, "HQ CSS source"),
                ({target: active / MEMBER}, "different", "CSS bytes differ"),
                ({"hq_sheet_eng.css": active / MEMBER}, None, "localized HQ"),
                ({"shared.css": active / MEMBER}, None, "stock CSS source")):
            paths = SimpleNamespace(ui_css_dir_abs=(original | overrides).get)
            with (self.subTest(overrides=overrides, digest=digest),
                  patch.object(Path, "glob", return_value=original.values()),
                  self.assertRaisesRegex(ValueError, error)):
                mount._css_state(rt, paths, active, digest)

    @unittest.skipUnless(BASE.is_file(), "Requires main v1.5.3 ZIP")
    def test_refuse_unpaired_archives_before_loading_native_code(self):
        wrong = Path(__file__)
        with patch.object(mount.ENGINE, "_runtime") as runtime:
            for first, second in ((wrong, CANDIDATE), (BASE, wrong)):
                with self.subTest(first=first.name), self.assertRaisesRegex(ValueError, "Wrong archive"):
                    mount.verify(GAME, first, second, SAMPLE)
            runtime.assert_not_called()


@unittest.skipUnless(sys.version_info[:2] == (3, 14) and sys.dont_write_bytecode
                     and (GAME / "lib/uoc2/paths.pyc").is_file() and BASE.is_file() and CANDIDATE.is_file(),
                     "Requires Build 25892462, both release ZIPs and Python 3.14 -B")
class NativeMount(unittest.TestCase):
    def test_selected_file_only_combined_rollback_and_no_machine_paths(self):
        seen = []
        state = mount.ENGINE._state

        def observe(rt, ttf, root, *args):
            self.assertEqual(root.parent, mount.ENGINE.HERE)
            self.assertEqual(rt.p.INSTALLED, root / "reference")
            active = root / "user" / mount.ENGINE.ENHANCED
            seen.append((root, (active / MEMBER).is_file(), (root / "withdrawn" / MEMBER).is_file()))
            return state(rt, ttf, root, *args)

        with patch.object(mount.ENGINE, "_state", observe):
            report = mount.verify(GAME, BASE, CANDIDATE, SAMPLE)
        root = seen[0][0]
        self.assertEqual([item[0] for item in seen], [root] * 6)
        self.assertEqual([item[1] for item in seen], [False, False, True, False, True, False])
        self.assertEqual([item[2] for item in seen], [False] * 5 + [True])
        self.assertFalse(root.exists())
        serialized = json.dumps(report)
        self.assertNotIn(root.name, serialized)
        self.assertNotRegex(serialized, r"[A-Za-z]:[/\\]")
        reference = json.loads((mount.rc.HERE / "acceptance.json").read_bytes())
        for key in ("build", "base_zip_sha256", "candidate_zip_sha256", "styles_checked"):
            self.assertEqual(report[key], reference[key])
        self.assertTrue(report["d1_d2_unchanged"] and report["d3_withdrawn"] and report["withdrawn"])
        self.assertFalse(report["live_game_tested"])
        expected = sha256(SAMPLE).hexdigest()
        self.assertEqual(report["added_sha256"], {MEMBER: expected})
        states = report["states"]
        self.assertEqual(states["base"]["stock_css_checked"], 93)
        self.assertEqual(states["base"], states["base_restored"])
        self.assertEqual(states["d1_d2"], states["d1_d2_restored"])
        self.assertEqual(states["d1_d2_d3"], states["d1_d2_d3_remounted"])
        for name, row in states.items():
            control = reference["states"]["base" if name.startswith("base") else "d1_d2"]
            self.assertEqual({k: row[k] for k in control}, control)
            self.assertEqual(row["hq_sheet_chi_sha256"], expected if "d3" in name else None)
            self.assertEqual(row["stock_css_sha256"], states["base"]["stock_css_sha256"])
        self.assertEqual(states["d1_d2_d3"], states["d1_d2"] | {"hq_sheet_chi_sha256": expected})


if __name__ == "__main__":
    unittest.main()
