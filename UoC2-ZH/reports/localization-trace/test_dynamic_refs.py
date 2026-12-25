"""Check dynamic key expansion with in-memory game resource fixtures."""

from io import StringIO
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dynamic_refs import collect


class DynamicRefsTest(unittest.TestCase):
    def setUp(self):
        self.game = Path("stock")
        self.packages = self.game / "_packages"
        self.west = self.packages / "base/data/campaigns/west.usc"
        self.france = self.packages / "base/data/campaigns/france.usc"
        self.tooltips = self.packages / "base/config/tooltips.yml"
        self.files = {
            self.west / "main.yml": "hq_renames:\n- [5, 14]\nmilestones:\n  victory: {}\n",
            self.west / "hqs.yml": "- id: 5\n  name_brief: first\n- id: 14\n  name_brief: second\n",
            self.france / "main.yml": "hq_renames: [[5, 14]]\nmilestones: {}\n",
            self.france / "hqs.yml": "- id: 14\n  name_brief: second\n",
            self.tooltips: (
                "widget_tooltips:\n"
                "  army_sheet:\n"
                "    order:\n"
                "      tooltip: auto\n"
                "      super: auto\n"
                "    explicit:\n"
                "      tooltip: id_tooltip_explicit\n"
                "      super: id_super_tooltip_explicit\n"
                "    disabled:\n"
                "      tooltip: null\n"
                "      super: auto\n"
                "    launch_now:\n"
                "      tooltip: auto\n"
                "  army:\n"
                "    sheet_launch_now:\n"
                "      tooltip: auto\n"
            ),
        }

    def collect(self, names):
        def open_file(path, *args, **kwargs):
            if path not in self.files:
                raise FileNotFoundError(path)
            return StringIO(self.files[path])

        def glob(path, pattern):
            self.assertEqual(path, self.packages)
            self.assertEqual(pattern, "*/data/campaigns/*.usc")
            return iter((self.west, self.france, self.west))

        with (patch.object(Path, "open", autospec=True, side_effect=open_file),
              patch.object(Path, "glob", autospec=True, side_effect=glob)):
            return collect(self.game, names)

    def assert_locations(self, refs, locations, function):
        self.assertEqual([(path, line) for path, line, _ in refs], locations)
        self.assertTrue(all(function in note for _, _, note in refs))

    def test_hq_notes_resolve_renames_and_shortened_campaign(self):
        names = {f"id_hq_army_text_{suffix}" for suffix in (
            "west_5_1", "west_5_5", "west_5_6", "west_14_1", "france_5_1",
        )}
        refs = self.collect(names)
        expected = [
            ("base/data/campaigns/france.usc/hqs.yml", 1),
            ("base/data/campaigns/west.usc/hqs.yml", 1),
            ("base/data/campaigns/west.usc/hqs.yml", 3),
        ]
        self.assertEqual(set(refs), {"id_hq_army_text_west_5_1", "id_hq_army_text_west_5_5"})
        for locations in refs.values():
            self.assert_locations(locations, expected, "CampaignCtrl._create_army_text")

    def test_milestone_description_and_details_share_record(self):
        names = {f"id_super_tooltip_milestone_{suffix}" for suffix in (
            "west_victory", "west_victory_details", "west_absent", "france_victory",
        )}
        refs = self.collect(names)
        self.assertEqual(set(refs), {
            "id_super_tooltip_milestone_west_victory", "id_super_tooltip_milestone_west_victory_details",
        })
        for locations in refs.values():
            self.assert_locations(locations, [("base/data/campaigns/west.usc/main.yml", 4)], "MilestoneInfo")

    def test_auto_tooltips_only_keep_requested_and_enabled_keys(self):
        names = {
            "id_tooltip_army_sheet_order",
            "id_tooltip_army_sheet_explicit",
            "id_super_tooltip_army_sheet_explicit",
            "id_tooltip_army_sheet_disabled",
            "id_tooltip_army_sheet_launch_now",
        }
        refs = self.collect(names)
        self.assertEqual(set(refs), {"id_tooltip_army_sheet_order", "id_tooltip_army_sheet_launch_now"})
        self.assert_locations(
            refs["id_tooltip_army_sheet_order"], [("base/config/tooltips.yml", 4)], "Tooltips.load_tooltips",
        )
        self.assert_locations(
            refs["id_tooltip_army_sheet_launch_now"],
            [("base/config/tooltips.yml", 13), ("base/config/tooltips.yml", 16)],
            "Tooltips.load_tooltips",
        )

    def test_auto_super_when_base_tooltip_uses_explicit_key(self):
        self.files[self.tooltips] = self.files[self.tooltips].replace(
            "super: id_super_tooltip_explicit", "super: auto",
        )
        refs = self.collect({"id_super_tooltip_army_sheet_explicit"})
        self.assert_locations(
            refs["id_super_tooltip_army_sheet_explicit"],
            [("base/config/tooltips.yml", 8)],
            "Tooltips.load_tooltips",
        )

    def test_auto_super_when_base_tooltip_is_null(self):
        refs = self.collect({"id_super_tooltip_army_sheet_disabled"})
        self.assert_locations(
            refs["id_super_tooltip_army_sheet_disabled"],
            [("base/config/tooltips.yml", 11)],
            "Tooltips.load_tooltips",
        )


if __name__ == "__main__":
    unittest.main()
