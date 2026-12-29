"""Regression coverage for the approved append-only v1.5.3 supplement extension."""

from hashlib import sha256
import unittest
from unittest.mock import patch

import preflight
import supplements


BUILD = 25892462
LEGACY = supplements.SUPPLEMENT_SHA256
CUMULATIVE = supplements.CUMULATIVE_SUPPLEMENT_SHA256
KEY = "id_portugese_brief"
VERSION = "director-integration"


class SupplementExtensionTest(unittest.TestCase):
    def test_legacy_table_is_unchanged_and_extension_has_one_key(self):
        old = supplements.reviewed_supplements(BUILD, LEGACY)
        new = supplements.reviewed_supplements(BUILD, CUMULATIVE)
        self.assertEqual(len(old), 10)
        self.assertNotIn(KEY, old)
        self.assertEqual(new, old | {KEY: "葡萄牙"})
        with patch.object(supplements, "EXTENSION_TABLE") as extension:
            self.assertEqual(supplements.reviewed_supplements(BUILD, LEGACY), old)
            extension.read_bytes.assert_not_called()

    def test_only_the_cumulative_transition_is_allowed(self):
        approve = supplements.supplement_fingerprint
        self.assertEqual(approve("v1.5.3-rc.1", None, LEGACY), LEGACY)
        self.assertEqual(approve(VERSION, LEGACY, CUMULATIVE), CUMULATIVE)
        self.assertEqual(approve(VERSION, LEGACY, None), LEGACY)
        self.assertEqual(approve(VERSION, CUMULATIVE, None), CUMULATIVE)
        for inherited, approval in ((None, CUMULATIVE), (LEGACY, LEGACY),
                                    (CUMULATIVE, CUMULATIVE), (CUMULATIVE, LEGACY),
                                    (LEGACY, "unknown"), ("unknown", None)):
            with self.subTest(inherited=inherited, approval=approval), self.assertRaises(ValueError):
                approve(VERSION, inherited, approval)
        with self.assertRaises(ValueError):
            approve("v1.5.3-rc.1", LEGACY, CUMULATIVE)

    def test_extension_cannot_replace_a_historical_supplement(self):
        older = supplements.reviewed_supplements(BUILD, LEGACY)
        old_key = next(iter(older))
        bad = f"补缺键,补入文本\n{old_key},替换\n".encode("utf8")
        digest = sha256(supplements.SUPPLEMENT_TABLE.read_bytes() + bad).hexdigest()
        with (patch.object(supplements, "EXTENSION_TABLE") as extension,
              patch.object(supplements, "CUMULATIVE_SUPPLEMENT_SHA256", digest)):
            extension.read_bytes.return_value = bad
            with self.assertRaisesRegex(ValueError, "覆盖"):
                supplements.reviewed_supplements(BUILD, digest)

    def test_files_and_build_are_pinned(self):
        with self.assertRaisesRegex(ValueError, "版本变化"):
            supplements.reviewed_supplements(BUILD + 1, CUMULATIVE)
        for name in ("SUPPLEMENT_TABLE", "EXTENSION_TABLE"):
            with self.subTest(table=name), patch.object(supplements, name) as table:
                table.read_bytes.return_value = b"changed"
                with self.assertRaisesRegex(ValueError, "清单"):
                    supplements.reviewed_supplements(BUILD, CUMULATIVE)

    def test_preflight_roundtrip_and_native_key_collisions(self):
        tag = supplements.STRING_TAG
        leaf = ("已有", "stock.yml", 1, tag)
        stock = {"eng": {("id_existing",): leaf}, "chi": {("id_existing",): leaf}}
        row = dict(n=1, k="id_existing", en="已有", zh="已有", text="修订")
        status = dict(build=BUILD, entries=[row], supplements_sha256=CUMULATIVE)
        approved = supplements.reviewed_supplements(BUILD, CUMULATIVE)
        with patch.object(preflight, "scan", return_value=stock):
            _, data, _, _ = preflight.render(status=status)
        decoded = preflight.parse(data, "cumulative test")
        supplements.check_dictionary_keys(decoded, stock["chi"], approved)
        self.assertEqual(decoded[(KEY,)][0], "葡萄牙")
        self.assertEqual(decoded[("id_existing",)][0], "修订")
        for bad in (decoded | {("id_other",): ("越界", 0, tag)},
                    decoded | {(KEY,): ("错误译文", 0, tag)},
                    decoded | {(KEY,): ("葡萄牙", 0, "tag:yaml.org,2002:int")},
                    {path: value for path, value in decoded.items() if path != (KEY,)}):
            with self.assertRaises(ValueError):
                supplements.check_dictionary_keys(bad, stock["chi"], approved)
        grouped = stock["chi"] | {(KEY, "default"): leaf}
        with self.assertRaisesRegex(ValueError, "覆盖"):
            supplements.check_dictionary_keys(decoded, grouped, approved)
        for lang in ("eng", "chi"):
            with self.subTest(lang=lang), self.assertRaisesRegex(ValueError, "原版已有"):
                supplements.check_stock_keys(stock | {lang: stock[lang] | {(KEY, "default"): leaf}}, approved)


if __name__ == "__main__":
    unittest.main()
