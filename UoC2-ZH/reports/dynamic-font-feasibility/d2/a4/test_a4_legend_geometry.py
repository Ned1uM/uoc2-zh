"""Shared map-legend geometry. The hit origin includes one native border."""
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parent), *sys.path]):
    import a4_legend_geometry as legend


def sample():
    rows, hits = [], {}
    for i, label in enumerate(("空地", "沙漠")):
        x = 12+171*i
        icon = (("icon/legend_DES", 0, -7.5, 30, 30),) if i else ()
        rows.append((x, 120, 171, label, 36, 7.5, 44, icon))
        hits[label] = (x+1, 113, 171, 30)
    return rows, hits, []


def check(data):
    return legend._check(data, ["空地", "沙漠"], 150, 12, 375, 630)


class LegendGeometryTest(unittest.TestCase):
    def test_two_terrain_columns_and_missing_clear_icon(self):
        self.assertEqual(check(sample())[0], 91)

    def test_touching_right_edge_is_allowed_but_one_pixel_over_is_not(self):
        data = sample()
        rows = data[0]
        rows[0] = (*rows[0][:6], 135, ())
        self.assertEqual(check(data), (0, "空地"))
        rows[0] = (*rows[0][:6], 136, ())
        with self.assertRaisesRegex(RuntimeError, "outside its row"):
            check(data)

    def test_reject_icon_collision_and_stale_hit_box(self):
        data = sample()
        rows = data[0]
        rows[1] = (*rows[1][:7], (("icon/legend_DES", 0, -7.5, 37, 30),))
        with self.assertRaisesRegex(RuntimeError, "image outside"):
            check(data)
        data = sample()
        data[1]["空地"] = (19, 113, 165, 30)
        with self.assertRaisesRegex(RuntimeError, "anchors diverged"):
            check(data)

    def test_paired_alignment_cannot_hide_a_highlight_collision(self):
        rows, hits, lines = sample()
        rows[1] = (182, *rows[1][1:])
        hits["沙漠"] = (183, 113, 171, 30)
        with self.assertRaisesRegex(RuntimeError, "Overlapping"):
            check((rows, hits, lines))
