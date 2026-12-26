"""Test D2 font accounting with tiny in-memory, synthetic byte payloads."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a3_resources as resources


class ResourceSizes(unittest.TestCase):
    def setUp(self):
        self.old = {name: bytes([i]) * 50 for i, name in enumerate(sorted(resources.A2))}
        self.new = {name: bytes([i+10]) * 45 for i, name in enumerate(sorted(resources.A3))}

    def test_stored_zip_counts_headers_and_preserves_payload(self):
        result = resources.measure(self.old, self.new)
        self.assertEqual(json.loads(json.dumps(result)), result)
        self.assertEqual(result["method"]["compression"], "ZIP_STORED")
        for edition, files in (("a2", self.old), ("a3", self.new)):
            row = result[edition]
            self.assertEqual(row["file_bytes"], {k: len(v) for k, v in files.items()})
            overhead = 22 + sum(30 + 46 + 2*len("UoC2-ZH-Enhanced/assets/fonts/" + k) for k in files)
            self.assertEqual(row["zip_overhead_bytes"], overhead)
            self.assertEqual(row["raw_bytes"], row["zip_payload_bytes"])
            self.assertEqual(row["zip_bytes"], row["raw_bytes"] + overhead)
        saved = result["saved"]
        self.assertEqual((saved["count"], saved["raw_bytes"], saved["raw_percent"]), (2, 120, 40.0))
        self.assertEqual(saved["zip_bytes"], result["a2"]["zip_bytes"] - result["a3"]["zip_bytes"])
        self.assertEqual(saved["zip_percent"], round(100 * saved["zip_bytes"] / result["a2"]["zip_bytes"], 2))

    def test_reject_incomplete_aliased_or_duplicate_fonts(self):
        name, other = sorted(self.new)[:2]
        partial = self.new.copy()
        data = partial.pop(name)
        for files in (partial, partial | {name.lower(): data}, partial | {"../" + name: data},
                      self.new | {other.upper(): data}, self.new | {name: b""},
                      self.new | {name: bytearray(data)}, self.new | {name: self.new[other]}):
            with self.assertRaises(ValueError):
                resources.measure(self.old, files)


if __name__ == "__main__":
    unittest.main()
