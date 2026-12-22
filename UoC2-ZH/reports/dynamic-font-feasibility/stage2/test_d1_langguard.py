"""Portable policy and archive checks. No game files, YAML library or Steam required."""
import itertools
import json
import unittest

import d1_langguard as guard


DATA = json.loads(guard.EVIDENCE.read_text("utf8"))
CASES = DATA["settings"]


class PreflightTests(unittest.TestCase):
    def test_exact_request_and_validated_code_only(self):
        codes = (None, False, 1, b"chi", "CHi", "chi ", "schinese", "tchinese", "eng", "chi")
        for request, validated in itertools.product(codes, repeat=2):
            status = guard.preflight(request, b"x", b"x", lambda _: validated)
            self.assertEqual(status == "candidate", request == validated == "chi")

    def test_missing_or_changed_bytes_never_parsed(self):
        for a, b in ((None, None), (b"", b""), (b"x", None), (b"x", b"y"), ("chi", "chi")):
            self.assertNotEqual(guard.preflight("chi", a, b, self.fail), "candidate")

    def test_invalid_reader_defaults_off(self):
        def invalid(_):
            raise ValueError
        self.assertEqual(guard.preflight("chi", b"x", b"x", invalid), "invalid_settings")


class ArchiveTests(unittest.TestCase):
    def test_synthetic_only(self):
        self.assertTrue(DATA["synthetic_settings_only"] and DATA["steam_and_writes_simulated"])
        for key in ("game_launched", "package_activation", "automatic_isolation_proven"):
            self.assertFalse(DATA[key])
        self.assertEqual(DATA["inputs_unchanged"]["sorted_sha256_map_digest"], guard.INPUT_DIGEST)
        self.assertEqual(len(CASES), 28)
        self.assertEqual(sum(v["settings_language"] == "chi" for v in CASES.values()), 13)
        self.assertEqual(sum(v["queried"] for v in CASES.values()), 12)
        self.assertEqual({k for k, v in CASES.items() if v["preflight"] == "candidate"},
                         {"chi_steam_english", "chi_ui150"})
        for row in CASES.values():
            if row["preflight"] == "candidate":
                self.assertEqual((row["request"], row["settings_language"], row["queried"], row["error"]),
                                 ("chi", "chi", False, None))

    def test_defaults_and_fallback(self):
        for case, lang in (("empty_mapping", "eng"), ("no_language", "eng"),
                           ("unknown", "zzz"), ("wrong_case", "CHI")):
            self.assertFalse(CASES[case]["queried"])
            self.assertEqual(CASES[case]["settings_language"], lang)
        steam = {"schinese": "chi", "tchinese": "chi", "german": "ger", "russian": "rus"}
        for row in CASES.values():
            if row["queried"]:
                self.assertEqual(row["settings_language"], steam.get(row["simulated_steam"], "eng"))
        for case in ("invalid_scale_en", "invalid_scale_zh", "empty_file", "missing_schinese",
                     "missing_tchinese", "missing_unknown", "missing_None", "nul_byte"):
            self.assertTrue(CASES[case]["queried"])

    def test_ambiguous_and_malformed(self):
        self.assertEqual(CASES["duplicate_chi_last"]["settings_language"], "chi")
        self.assertEqual(CASES["duplicate_eng_last"]["settings_language"], "eng")
        self.assertEqual(CASES["invalid_yaml"]["error"], "ParserError")
        self.assertEqual(CASES["invalid_utf8"]["error"], "UnicodeDecodeError")
        for key in ("duplicate_chi_last", "duplicate_eng_last", "duplicate_nested", "anchor",
                    "invalid_yaml", "invalid_utf8", "invalid_scale_en", "invalid_scale_zh"):
            self.assertEqual(CASES[key]["preflight"], "invalid_settings")
        self.assertEqual(CASES["changed"]["preflight"], "snapshot_changed")

    def test_filename_groups(self):
        fonts = DATA["fonts"]
        rows = fonts["matrix"]
        self.assertEqual(len({tuple(row["request"]) for row in rows}), 20)
        for row in rows:
            names = row["filenames"]
            self.assertEqual(set(names), set(guard.LANGS))
            self.assertEqual(names["chi"], names["jpn"])
            self.assertEqual(names["chi"], names["kor"])
            self.assertNotEqual(row["changed"], ["chi"])
        self.assertEqual(sum(fonts["chi_histogram"].values()), 31)
        self.assertEqual(len(set(fonts["chi_title_shared"]) - {guard.TITLE}), 26)
        self.assertEqual(fonts["chi_histogram"]["NotoSerifCJKsc-Regular.otf"], 2)

    def test_css_and_menu(self):
        css = DATA["css"]
        self.assertIn("options_chi.css", css["options"]["chi"])
        self.assertEqual(css["simulated_chi_sheet"]["eng"], ["sheet.css"])
        self.assertEqual(css["simulated_chi_sheet"]["chi"], ["sheet.css", "sheet_chi.css"])
        self.assertIn("adjust_font -> font_properties_no_css", css["static_calls"])
        events = DATA["menu"]["events"]
        self.assertLess(events.index(["simulated_save", "eng"]), events.index("read"))
        self.assertLess(events.index("read"), events.index(["set_language", "eng"]))
        self.assertIn(["signal_intercepted", "system.reload_windows"], events)


if __name__ == "__main__":
    unittest.main()
