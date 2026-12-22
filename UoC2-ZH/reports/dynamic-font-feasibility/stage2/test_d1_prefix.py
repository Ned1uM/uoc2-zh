"""Portable verification of D1's prefix policy and archived replay results."""

from collections import Counter
import hashlib
import json
import unittest

import d1_prefix as prefix


class PrefixPolicyTest(unittest.TestCase):
    def test_expansion_is_explicit_and_preserves_the_original_dictionary(self):
        original = {"A甲": "extra", "A乙": "narrow", "γ甲": "extra20"}
        self.assertEqual(
            prefix.expanded_rules(original, {"A甲": "extra"}),
            {**original, " A甲": "extra"},
        )
        self.assertNotIn(" A甲", original)
        self.assertNotIn("  A甲", prefix.expanded_rules(original, {"A甲": "extra"}))

    def test_reject_conflicting_unsupported_and_independent_prefix_rules(self):
        for ordinary, aliases in (
            ({"A甲": "extra"}, {"A甲": "narrow"}),
            ({}, {"A甲": "extra"}),
            ({"A甲": "extra16"}, {"A甲": "extra16"}),
            ({"A甲": "control"}, {"A甲": "control"}),
            ({"A甲": "extra", " A甲": "extra"}, {"A甲": "extra"}),
            ({" A甲": "extra"}, {" A甲": "extra"}),
            ({"　A甲": "extra"}, {"　A甲": "extra"}),
        ):
            with self.subTest(ordinary=ordinary, aliases=aliases):
                with self.assertRaises(ValueError):
                    prefix.expanded_rules(ordinary, aliases)

    def test_preservation_changes_only_the_two_exact_alias_lines(self):
        original = "\n".join((
            "  ignore sub @All alpha' other, alpha' other @All;",
            "  ignore sub @All blank' alpha other, blank' alpha other @All;",
            "  sub alpha' other by alpha.extra;",
            "  sub blank' alpha other by blank.extra;",
            "  sub @Shape_extra @Base_extra' by @Shape_extra;",
        ))
        cmap = {32: "blank", ord("A"): "alpha", ord("甲"): "other"}
        glyphs = {"blank.extra", "alpha.extra"}
        expected = original.replace("blank' alpha other", "blank alpha' other")
        expected = expected.replace("by blank.extra", "by alpha.extra")
        self.assertEqual(prefix.keep_prefix_advance(original, cmap, glyphs, {"A甲": "extra"}), expected)
        with self.assertRaises(ValueError):
            prefix.keep_prefix_advance(original, {**cmap, 160: "blank"}, glyphs, {"A甲": "extra"})
        with self.assertRaises(ValueError):
            prefix.keep_prefix_advance(original, cmap, {"blank.extra"}, {"A甲": "extra"})
        with self.assertRaises(ValueError):
            prefix.keep_prefix_advance("", cmap, glyphs, {"A甲": "extra"})


class ArchiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = json.loads(prefix.EVIDENCE.read_bytes())
        cls.selected = prefix.load_selection()

    def test_scope_and_references(self):
        rows = self.rows
        widths, negatives = prefix.archive_inputs()
        self.assertEqual(rows["targets"], sorted(widths))
        self.assertEqual(len(widths), 24)
        self.assertEqual(len(set.union(*negatives.values())), 57)
        self.assertEqual(len(rows["compared_non_targets"]), 35)
        self.assertTrue(set(rows["compared_non_targets"]).isdisjoint(widths))
        self.assertEqual({15938, 15939}, set(widths) - set(self.selected))
        self.assertEqual(Counter(self.selected.values()), {"narrow": 4, "extra": 16, "extra20": 2})
        self.assertEqual(len(rows["alternate_space_selected"]), 11)
        self.assertEqual((rows["master_chars"], rows["y"], rows["gaps"]), (662, 18, [2, 3]))
        self.assertFalse(rows["live"])
        for name, digest in rows["references_sha256"].items():
            self.assertEqual(hashlib.sha256((prefix.HERE / name).read_bytes()).hexdigest(), digest)

    def test_every_tier_choice_and_portrait_pair(self):
        rows = self.rows
        totals = Counter()
        for n in rows["targets"]:
            selected = self.selected.get(n)
            trials = rows["trials"][str(n)]
            possible = [
                row["tier"] for row in trials
                if row["rect_match"] and all(min(metrics) >= limit
                                             for metrics, limit in zip(row["gaps"], prefix.MARGIN, strict=True))
            ]
            self.assertEqual(possible, [selected] if selected else [])
            pairs = rows["pairs"][str(n)]
            for before, after in zip(pairs["baseline"], pairs["selected"], strict=True):
                self.assertEqual(before[:2], after[:2])
                self.assertFalse(all(min(metrics) >= limit
                                     for metrics, limit in zip(before[2:], prefix.MARGIN, strict=True)))
                totals["pairs"] += 1
                totals["pass"] += all(min(metrics) >= limit
                                      for metrics, limit in zip(after[2:], prefix.MARGIN, strict=True))
                if selected is None:
                    self.assertEqual(before, after)
            if selected is None:
                extra20 = next(row for row in trials if row["tier"] == "extra20")
                self.assertEqual([drawn - measured for drawn, measured
                                  in zip(extra20["drawn"], extra20["measured"], strict=True)], [0, 1])
        self.assertEqual(totals, {"pairs": 26, "pass": 24})
        self.assertEqual(rows["pair_counts"]["direct_pass_after"], 24)

    def test_literal_space_ambiguity_and_non_target_controls(self):
        rows = self.rows
        boundary = rows["boundary"]
        self.assertEqual(boundary["unrelated_strings"], 105)
        self.assertEqual(boundary["target_extra_neighbor_strings"], 66)
        self.assertEqual(boundary["unselected_strings"], 2)
        self.assertEqual(boundary["plain_scales_checked"], 44)
        self.assertEqual(boundary["same_sdl_input"], 44)
        self.assertEqual(boundary["literal_one_space_changes"], 44)
        self.assertEqual(boundary["strict_outside_guard"], 16)
        self.assertEqual(set(map(int, rows["literal"])), set(self.selected))
        for variants in rows["literal"].values():
            for row in variants:
                self.assertTrue(row["auto_prefix"] and row["literal_changes"] and row["plain_literal_same_shape"])
                self.assertEqual(row["measured"], row["painted"])
                self.assertEqual(row["literal_bounds_delta"], [0] * 4)


if __name__ == "__main__":
    unittest.main()
