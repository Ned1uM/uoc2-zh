"""Score margins, full-score spacing and off-screen geometry guardrails."""
from pathlib import Path
import sys
from types import SimpleNamespace as NS
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE), *sys.path]):
    import a4_score_geometry as geo
    import a4_baseline


def sample(left, right):
    title = geo.a3_nord.TITLES["score"]
    rows = [("header", 33, 64, 0, "塔林"), ("header", 33, 87, 0, "分数页"),
            ("left", left, 136.5, 282, (title,)), ("right", right-55, 136.5, 55, ("20/20",)),
            ("separator", left, 162, right-left, ())]
    for i in range(4):
        y = 187.5+i*30
        rows.extend([("left", left, y, 60, (f"label{i}",)), ("right", right-20, y, 20, ("12",))])
    rows.append(("right", right-180, 594, 180, ("总计", "+25%")))
    return rows, {"dummy": (10, 10, 1, 1)}


def compare(old, new):
    return geo._compare(old, new, 12, 361, 6, [136.5])


class ScoreGeometryTest(unittest.TestCase):
    def test_three_scales_include_borders(self):
        scales = (100, 150, 200)
        self.assertEqual([geo.budget(s, 12) for s in scales], [224, 337, 448])
        self.assertEqual([geo.budget(s) for s in scales], [232, 349, 464])

    def test_title_stays_put_while_body_and_values_shift_apart(self):
        self.assertEqual(compare(sample(18, 355), sample(12, 361)), [12])

    def test_reject_stale_value_anchor_wrong_center_changed_header_or_separator(self):
        for i, field, wrong in ((3, 1, 300), (2, 2, 136), (0, 1, 27), (4, 3, 337),
                                (-1, 1, 175), (3, 4, ("0/20",))):
            rows, hits = sample(12, 361)
            event = list(rows[i])
            event[field] = wrong
            rows[i] = tuple(event)
            with self.subTest(row=i, field=field), self.assertRaises(RuntimeError):
                compare(sample(18, 355), (rows, hits))

    def test_reject_intruding_hit_or_touching_value(self):
        before, after = sample(18, 355), sample(12, 361)
        after[1]["row"] = (12, 120, 349, 30)
        with self.assertRaisesRegex(RuntimeError, "hit rectangle"):
            compare(before, after)
        after = sample(12, 361)
        for rows, _ in (before, after):
            rows[2] = (*rows[2][:3], 294, rows[2][-1])
        with self.assertRaisesRegex(RuntimeError, "overlap"):
            compare(before, after)

    def test_only_private_a3_view_uses_old_padding(self):
        raw = {"side_padding": 8}
        rt = NS(iso=NS(load_style=lambda *args: ([], raw)))

        def reference(view, paths):
            self.assertEqual(view.iso.load_style(paths, "score.yml")[1]["side_padding"], 12)
            return {"ok": True}

        with (patch.object(geo.a3_geometry, "verify", reference),
              patch.object(a4_baseline, "load", return_value={"geometry": {"ok": True}})):
            _, active = geo._objective(rt, None)
            self.assertIs(active["score"], raw)
            self.assertEqual(rt.iso.load_style(None, "score.yml")[1]["side_padding"], 8)
            raw["side_padding"] = 12
            with self.assertRaisesRegex(RuntimeError, "padding"):
                geo._objective(rt, None)
