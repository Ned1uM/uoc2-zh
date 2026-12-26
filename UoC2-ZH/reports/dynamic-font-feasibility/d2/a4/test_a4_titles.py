"""Offline regression checks for the two panels' common title corpus."""
from collections import defaultdict
import unittest
from unittest.mock import patch

import a4_titles as corpus
from d2_cases import DEFAULT_ARCHIVE, DEFAULT_GAME, load_dictionary


class TitleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dictionary = load_dictionary(DEFAULT_ARCHIVE)
        cls.rows = corpus.titles(cls.dictionary)

    def test_one_per_source(self):
        paths = [r["source"] for r in self.rows]
        self.assertEqual(paths, sorted(set(paths)))
        self.assertEqual(len(paths), 411)
        self.assertEqual(sum(r["standalone"] for r in self.rows), 11)
        self.assertEqual(sum(bool(r["variant"]) for r in self.rows), 108)
        self.assertEqual(len({r["key"] for r in self.rows}), 275)
        self.assertEqual(len({r["name"] for r in self.rows}), 269)
        self.assertTrue(all(r["name"] == self.dictionary[r["key"]] for r in self.rows))
        self.assertTrue(all(any("\u4e00" <= c <= "\u9fff" for c in r["name"]) for r in self.rows))

    def test_variants_without_objectives_are_not_lost(self):
        root = DEFAULT_GAME / "_packages"
        absent = [r for r in self.rows if not (root / r["source"]).with_name("objectives.yml").is_file()]
        self.assertEqual(len(absent), 74)
        self.assertTrue(all(r["variant"] for r in absent))
        self.assertIn(("柳班进攻战", "kirishi"), {(r["name"], r["variant"]) for r in absent})
        originals = {(r["campaign"], r["scenario"]): r["key"] for r in self.rows if not r["variant"]}
        for row in self.rows:
            if row["variant"]:
                self.assertEqual(row["key"], originals[row["campaign"], row["scenario"]])

    def test_homonyms_stay_separate(self):
        keys = defaultdict(set)
        for row in self.rows:
            keys[row["name"]].add(row["key"])
        self.assertEqual({name for name, ids in keys.items() if len(ids) > 1},
                         {"北风行动", "布吕歇尔行动", "布良斯克", "克里米亚", "基辅", "新罗西斯克"})
        self.assertEqual({r["standalone"] for r in self.rows if r["name"] == "北风行动"}, {True, False})

    def test_fallback_and_missing_translation(self):
        self.assertEqual(corpus._name(self.dictionary, ""), "无名称")
        missing = self.dictionary.copy()
        key = self.rows[0]["key"]
        del missing[key]
        with self.assertRaisesRegex(ValueError, "Missing scenario header"):
            corpus.titles(missing)
        with self.assertRaisesRegex(ValueError, "differ from v1.5.3"):
            corpus.titles(self.dictionary | {key: ""})

    def test_input_drift_rejected(self):
        with patch.object(corpus, "fingerprint", return_value="0" * 64):
            with self.assertRaisesRegex(ValueError, "locale paths or bytes"):
                corpus.titles(self.dictionary)


if __name__ == "__main__":
    unittest.main()
