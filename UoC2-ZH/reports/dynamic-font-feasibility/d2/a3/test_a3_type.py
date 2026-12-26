"""Geometry, selection and exact-match guards without fonts or a game install."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import a3_type as layout
    import a3_report as report
    from a3_extremes import LOCKED, NORDLAND, PLACE


TURN = " （第 7 回合）"
LONG = " （第 14 回合）"
POINTS = " (50)"


def sample(panel, name, suffix="", value="", strike=False):
    return dict(panel=panel, name=name, suffix=suffix, value=value, strike=strike)


class Widths:
    """Different fixture advances expose accidental reuse of A3 during A2 replay."""
    def __init__(self, **widths):
        self.values = widths

    def width(self, style, px, text, strike=False):
        if not text:
            return 0
        if text in (TURN, LONG, POINTS, "-/50"):
            values = {
                "Bold": (114, 124), "old_turn": (83, 93), "turn": (82, 92),
                "Regular": (135, 145, 36, 44), "old_time": (97, 107, 36, 44),
                "time": (96, 106, 36, 44),
            }
            return values[style][(TURN, LONG, POINTS, "-/50").index(text)]
        return self.values[style]


class GeometryTests(unittest.TestCase):
    def test_only_a3_objective_fields_use_the_wider_area(self):
        raster = Widths(Bold=110, Regular=110, old_primary=110, old_bonus=110,
                        old_description=110, primary=110, bonus=110, description=110)
        for scale, old, current in ((100, 169, 177), (150, 255, 267), (200, 338, 354)):
            for panel in ("primary", "bonus", "description"):
                row = sample(panel, "短名")
                for edition in ("original", "a2"):
                    self.assertEqual(layout.gap(raster, row, scale, edition), old - 110)
                self.assertEqual(layout.gap(raster, row, scale, "a3"), current - 110)

    def test_score_deducts_suffix_and_separate_value_without_padding_gain(self):
        raster = Widths(Bold=250, old_score=170, score=180)
        for scale, room in ((100, 224), (150, 337), (200, 448)):
            timed = sample("score", PLACE, LONG, "-/50")
            self.assertEqual(layout.gap(raster, timed, scale, "original"), room - 250 - 145 - 44)
            self.assertEqual(layout.gap(raster, timed, scale, "a2"), room - 170 - 107 - 44)
            self.assertEqual(layout.gap(raster, timed, scale, "a3"), room - 180 - 106 - 44)
            due = sample("score", PLACE, POINTS, "-/50")
            self.assertEqual(layout.gap(raster, due, scale, "a3"), room - 180 - 36 - 44)

    def test_report_reconstructs_a2_and_rejects_one_pixel_shortfall(self):
        rows = [sample("primary", PLACE, TURN)]
        baseline = {"minimum_gap_after": 255 - 166 - 83}
        raster = Widths(Bold=264, old_primary=166, primary=181)
        result = report.measure(raster, rows, "primary", 150, baseline)
        self.assertEqual(result["minimum_gap_before"], 255 - 264 - 114)
        self.assertEqual(result["minimum_gap_after"], 4)
        self.assertEqual((result["original_budget"], result["budget"]), (255, 267))
        with self.assertRaisesRegex(ValueError, "reconstructed A2"):
            report.measure(raster, rows, "primary", 150, {"minimum_gap_after": 18})
        raster.values["primary"] += 1
        with self.assertRaisesRegex(ValueError, "Insufficient margin"):
            report.measure(raster, rows, "primary", 150, baseline)


class SelectionTests(unittest.TestCase):
    def test_tightest_a2_deadline_controls_each_field_in_any_order(self):
        rows = [sample(p, PLACE, suffix, "-/50" if p == "score" else "", not suffix)
                for p in ("primary", "score") for suffix in (TURN, LONG, "")]
        rows.append(sample("score", PLACE, POINTS, "-/50"))
        for order in (rows, rows[::-1], rows + rows):
            targets = layout.select(Widths(Bold=300), order)
            self.assertEqual(targets["primary"], {PLACE: 267 - 93 - 4})
            self.assertEqual(targets["score"], {PLACE: 337 - 107 - 44 - 9})

    def test_description_and_exact_latin_bonus_keep_the_proven_line_budget(self):
        latin = "Rout Army Group North"
        rows = [sample("bonus", n) for n in (latin, latin + "!", "新标题")]
        rows.append(sample("description", "说明"))
        targets = layout.select(Widths(Bold=264, Regular=260), rows)
        self.assertEqual(targets["bonus"], {latin: 255 - 3})
        self.assertEqual(targets["description"], {"说明": 255 - 3})
        wider = layout.select(Widths(Bold=265, Regular=252), rows)
        self.assertEqual(wider["bonus"]["新标题"], 267 - 3)
        self.assertEqual(wider["description"], {})

    def test_special_margins_are_scoped_to_exact_field_and_title(self):
        primary = {name for panel, name in LOCKED if panel == "primary"}
        self.assertEqual(len(primary), 6)
        exceptions = {"primary": dict.fromkeys(primary, 4),
                      "score": {PLACE: 9, "英国皇家空军阿米里亚机场": 9, "Destroy " + NORDLAND: 10}}
        for panel, margins in exceptions.items():
            standard = 6 if panel == "primary" else 12
            for text, margin in margins.items():
                self.assertEqual(layout.margin(panel, text), margin)
                self.assertEqual(layout.margin("bonus", text), 3)
                for near in ("甲" + text, text + "乙", " " + text, text + " "):
                    self.assertEqual(layout.margin(panel, near), standard)
        self.assertEqual(layout.margin("score", NORDLAND), 12)

    def test_private_compiler_and_deadline_labels_do_not_expand_matches(self):
        rows = [sample("primary", PLACE, suffix) for suffix in (TURN, TURN, POINTS, TURN + " ")]
        rows.append(sample("score", PLACE, LONG))
        self.assertEqual(layout._labels(rows, "primary"), [TURN])
        self.assertEqual(layout._labels(rows, "score"), [LONG])
        original = layout.a2.plan
        engine = layout._compiler("primary", rows)
        self.assertIs(layout.a2.plan, original)
        run = tuple(range(len(PLACE)))
        self.assertNotEqual(list(engine.plan(PLACE, run, 90)), list(original(PLACE, run, 90)))
        text, run = PLACE + "乙", run + (len(run),)
        self.assertEqual(list(engine.plan(text, run, 90)), list(original(text, run, 90)))


if __name__ == "__main__":
    unittest.main()
