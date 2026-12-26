"""Native bonus-description format and finite coverage checks for Build 25892462."""
from collections import defaultdict
import unittest

from d2_cases import DEFAULT_ARCHIVE, DEFAULT_GAME, load_dictionary
from d2_counts import count_samples


class CountSamplesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = count_samples(DEFAULT_GAME, load_dictionary(DEFAULT_ARCHIVE))

    def test_stock_thresholds_and_inclusive_sampling_bounds(self):
        expected = {
            "destroy_max": {3},
            "loss_max_step": {1, 4, 5, 8, 10, 12, 15, 16, 22, 26, 30, 105, 125},
            "prisoners": {3, 5, 8, 10, 15, 20, 25, 30, 35, 40, 60, 70, 80, 100, 120, 135, 140, 200},
        }
        groups = defaultdict(set)
        for row in self.rows:
            groups[row["model"], row["threshold"]].add(row["count"])
        self.assertEqual(set(groups), {(k, n) for k, limits in expected.items() for n in limits})
        for (kind, limit), counts in groups.items():
            with self.subTest(kind=kind, threshold=limit):
                self.assertEqual(counts, set(range(1000)))

    def test_text_is_unique_and_separate_from_title_and_score(self):
        self.assertEqual(len(self.rows), 32000)
        self.assertEqual(len({r["name"] for r in self.rows}), len(self.rows))
        self.assertEqual({(r["panel"], r["suffix"], r["value"], r["strike"]) for r in self.rows},
                         {("description", "", "", False)})

    def test_current_digits_can_change_without_changing_threshold(self):
        texts = {(r["model"], r["threshold"], r["count"]): r["name"] for r in self.rows}
        for n in (0, 9, 10, 99, 100, 134, 135, 136, 200, 201, 999):
            self.assertEqual(texts["prisoners", 135, n], f"战俘数至少 135（当前：{n}）")
        self.assertEqual(texts["loss_max_step", 105, 100], "兵力点损失少于 105 个（当前：100）")
        self.assertEqual(texts["destroy_max", 3, 4], "摧毁数量少于 3（当前：4）")
        self.assertEqual(texts["loss_max_step", 125, 126], "兵力点损失少于 125 个（当前：126）")


if __name__ == "__main__":
    unittest.main()
