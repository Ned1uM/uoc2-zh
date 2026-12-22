"""Check the exact initial-preserving rule policy and both archived initial-preserving titles."""

import json
import unittest

import d1_initial as initial


class InitialPolicyTest(unittest.TestCase):
    def test_preserve_initial_in_plain_and_prefixed_exact_rules(self):
        features = "\n".join((
            "  ignore sub @All alpha' head final, alpha' head final @All;",
            "  sub alpha' head final by alpha.extra;",
            "  ignore sub @All blank alpha' head final, blank alpha' head final @All;",
            "  sub blank alpha' head final by alpha.extra;",
            "  sub alpha' side by alpha.narrow;",
        ))
        cmap = {32: "blank", ord("A"): "alpha", ord("甲"): "head", ord("乙"): "final"}
        glyphs = {"alpha.extra", "head.extra"}
        expected = "\n".join((
            "  ignore sub @All alpha head' final, alpha head' final @All;",
            "  sub alpha head' final by head.extra;",
            "  ignore sub @All blank alpha head' final, blank alpha head' final @All;",
            "  sub blank alpha head' final by head.extra;",
            "  sub alpha' side by alpha.narrow;",
        ))
        self.assertEqual(initial.preserve_initials(features, cmap, glyphs, {"A甲乙": "extra"}), expected)
        with self.assertRaises(ValueError):
            initial.preserve_initials(features, cmap, {"alpha.extra"}, {"A甲乙": "extra"})
        with self.assertRaises(ValueError):
            initial.preserve_initials(features.splitlines()[0], cmap, glyphs, {"A甲乙": "extra"})


class ArchiveTest(unittest.TestCase):
    def test_clearances_and_actual_geometry(self):
        data = json.loads(initial.EVIDENCE.read_bytes())
        self.assertEqual(initial.load_selection(), {15938: "extra", 15939: "extra20tight"})
        self.assertEqual(len(data["preserved_prefix_titles"]), 22)
        self.assertEqual(len(data["other_a_controls"]), 2)
        self.assertEqual(data["boundary"], {"unrelated_strings": 72, "boundary_strings": 6,
                                            "exact_plain_and_literal_scales": 4})
        for n, widths in (("15938", [113, 170]), ("15939", [116, 175])):
            self.assertEqual([row["measured"][0] for row in data["actual"][n]], widths)
            for row in data["actual"][n]:
                self.assertEqual(row["measured"], row["drawn"])
            for before, after in zip(data["pairs"][n]["before"], data["pairs"][n]["after"], strict=True):
                self.assertEqual(before[:2], after[:2])
                self.assertTrue(any(min(row) < margin for row, margin in zip(before[2:], (2, 3), strict=True)))
                self.assertTrue(all(min(row) >= margin for row, margin in zip(after[2:], (2, 3), strict=True)))
            for row in data["components"][n]:
                self.assertTrue(row["a_intact"])
                self.assertTrue(row["first_han_intact"])
                self.assertGreaterEqual(row["min_gap"], 0)


if __name__ == "__main__":
    unittest.main()
