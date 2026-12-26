"""D3 Alpha 1 的 CSS 范围、原生级联和隔离回归。"""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import d3_css as probe


GAME = Path(os.environ.get("UOC2_GAME", "E:/Steam/steamapps/common/Unity of Command 2"))
AVAILABLE = sys.version_info[:2] == (3, 14) and (GAME / "lib/tools/css/css.pyc").is_file()
CSS = b"#hq_name {\n    font-size: 14px;\n}\n"


class CandidateScope(unittest.TestCase):
    def test_rejects_out_of_scope_or_ambiguous_candidates_before_loading(self):
        for bad in (
            None, b"", b"#hq_name {font-size: 14;}", CSS.replace(b"14", b"20"),
            CSS.replace(b"14", b"14.5"), CSS.replace(b"14", b"0"),
            CSS.replace(b"#hq_name", b"#hq_name text"), CSS.replace(b"#hq_name", b"#title_right"),
            CSS.replace(b"#hq_name", b"#hq_name, #cp_total"), CSS + CSS,
            CSS + b"#unused {color: #ffffff;}", CSS + b"#general_name {font-size: 16px;}",
            CSS.replace(b"14px;", b"14px; margin-top: 0px;"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probe.verify(Path("missing-game"), bad)

    def test_rejects_drift_before_decoding_bytecode(self):
        with patch.object(Path, "read_bytes", return_value=b"bad"), patch.object(probe.marshal, "loads") as load:
            with self.assertRaisesRegex(ValueError, "指纹"):
                probe.verify(GAME, CSS)
            load.assert_not_called()


@unittest.skipUnless(AVAILABLE, "需要 Python 3.14 和原版 Build 25892462")
class NativeCss(unittest.TestCase):
    def test_native_replay_is_limited_to_chinese_hq_name(self):
        before = set(sys.modules)
        report = probe.verify(GAME, CSS)
        self.assertEqual(json.loads(json.dumps(report)), report)
        self.assertEqual(report["css_sha256"], sha256(CSS).hexdigest())
        self.assertEqual(report["selector_hits"], ["hq_name"])
        self.assertEqual(report["changed_nodes"], ["hq_name", "hq_name/text"])
        self.assertTrue(report["unchanged_non_chinese"])
        self.assertEqual(report["nodes_checked"], 38)
        self.assertEqual(report["properties_checked"], 98)
        self.assertEqual(report["states"], ["default", "brass", "brass_suppressed", "suppressed"])
        for language, files in report["languages"].items():
            self.assertEqual(files, ["hq_sheet.css"] + (["hq_sheet_chi.css"] if language == "chi" else []))
        self.assertEqual(set(report["languages"]), {"chi", "eng", "ger", "rus", "jpn", "kor"})
        self.assertEqual(report["languages_without_stock_dictionary"], ["jpn", "kor"])
        self.assertEqual(report["stock_css_names_routed"], 83)
        self.assertEqual(set(report["scales"]), {"100", "150", "200"})
        self.assertEqual(report["scales"]["150"]["before"],
                         dict(hq_name=30, general_name=21, cp_remaining=51, cp_total=51))
        self.assertEqual(report["scales"]["150"]["after"],
                         dict(hq_name=21, general_name=21, cp_remaining=51, cp_total=51))
        self.assertEqual(report["scales"]["100"]["after"]["hq_name"], 14)
        self.assertEqual(report["scales"]["200"]["before"]["hq_name"], 40)
        self.assertEqual(report["scales"]["200"]["after"],
                         dict(hq_name=28, general_name=28, cp_remaining=68, cp_total=68))
        self.assertFalse(report["live_game_tested"])
        imported = set(sys.modules) - before
        self.assertFalse(any(name.startswith(("tinycss", "tools.css", "engine.ui")) for name in imported))

    def test_shared_styles_scaling_and_withdrawal(self):
        changed = probe.nodes(GAME, CSS.replace(b"14px", b"15px"))
        self.assertEqual(changed["hq_name/text"].get_property("font-size"), 22)
        self.assertIs(changed["hq_name/text"].parent, changed["hq_name"])
        self.assertEqual(changed["title_row"].style["width"], 351)
        self.assertEqual(changed["title_right"].style["flex"], 1)
        self.assertEqual(changed["cp_remaining"].style["padding-left"], 6)
        self.assertEqual(changed["general_name/text"].style["padding-top"], -4)
        self.assertNotEqual(changed["cp_total"].get_property("color", "brass_suppressed"),
                            changed["cp_total"].get_property("color", "suppressed"))
        for css, lang in ((None, "chi"), (CSS, "eng"), (CSS, "ger"), (CSS, "rus"), (CSS, "jpn"), (CSS, "kor")):
            other = probe.nodes(GAME, css, language=lang)
            self.assertEqual(other["hq_name/text"].get_property("font-size"), 30)
        self.assertEqual(changed["hq_name/text"].get_property("font-size"), 22)


if __name__ == "__main__":
    unittest.main()
