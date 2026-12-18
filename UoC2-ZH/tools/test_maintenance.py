"""Local, read-only checks. No installation, staging or release writes."""
import unittest
from unittest.mock import patch
from pathlib import Path

import build_candidate as build
from candidate_checks import regression
from project_status import check_scope, load_project, scope_baseline, summary
from review_risk import risk, sample, sample_plan
from prepare import W, read


class MaintenanceTests(unittest.TestCase):
    def test_scope(self):
        check_scope({"a": [1, 2]}, [1, 2, 3], [2])
        with self.assertRaisesRegex(ValueError, "越界"):
            check_scope({"a": [1]}, [1, 2], [2])
        with self.assertRaisesRegex(ValueError, "不存在"):
            check_scope({"a": [3]}, [1, 2], [])

    def test_tampered_scope(self):
        with patch("project_status.sha", return_value="changed"):
            with self.assertRaisesRegex(ValueError, "指纹"):
                load_project()

    def test_writes_blocked(self):
        cfg, groups = load_project()
        base = scope_baseline(cfg)
        with self.assertRaisesRegex(ValueError, "版本"):
            build.run("invalid", base, True)
        with patch.object(build, "candidate_data") as prepare, patch.object(Path, "mkdir") as mkdir:
            with patch.object(Path, "exists", return_value=True):
                with self.assertRaises(FileExistsError):
                    build.run(cfg["candidate"], base, False)
            with patch.object(Path, "exists", return_value=False), patch.object(
                build, "load_project", return_value=({**cfg, "stable": base, "stage": "awaiting_game_test"}, groups)
            ):
                with self.assertRaisesRegex(ValueError, "不允许"):
                    build.run(cfg["candidate"], base, False)
            prepare.assert_not_called()
            mkdir.assert_not_called()

    def test_stable_status(self):
        cfg, _ = load_project()
        if cfg["stage"] == "stable":
            summary()
            with self.assertRaisesRegex(ValueError, "来源候选"):
                scope_baseline({**cfg, "candidate": "v0.0.0-rc.1"})

    def test_order_and_links(self):
        text = {r["n"]: r["text"] for r in read(W / "translation_status.json")["entries"]}
        regression(text)
        for n, wrong in [(9906, "最迟第{1}回合占领，守至第{0}回合"),
                         (9893, "最迟第 {} 回合消灭单位"), (9148, "丢失目标"), (7877, "全部登陆"),
                         (12743, "第32军"), (11634, "美军第1装甲师R战斗指挥部"),
                         (13261, "第3坦克集团军（后备军）"), (2816, "155毫米“长腿汤姆”榴弹炮"),
                         (4556, "第1坦克军")]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                regression({**text, n: wrong})

    def test_risk(self):
        row = dict(en="Open", text="打开", module="menus")
        for fields, level in [({}, "P2"), ({"text": "{"}, "P0"), ({"en": "{}"}, "P0"),
                              ({"en": "Do not open"}, "P1"), ({"module": "units"}, "P3"),
                              ({"module": "objectives"}, "P1"), ({"en": "Code 13"}, "P1")]:
            self.assertEqual(risk({**row, **fields})[0], level)

    def test_sample_excludes_changes(self):
        source = [dict(n=n, k=str(n), en="Open", text="打开", zh="打开", module="menus")
                  for n in range(1, 4)]
        replies = [dict(n=1, note="按钮"), dict(n=2, note="改译", text="开启"),
                   dict(n=3, note="查语境", state="存疑")]
        plan = dict(task="A", pilot_passed=True, evidence="test", percent=10, groups={"a": [1]})
        rows = {r["n"]: r for r in source}
        self.assertEqual(sample_plan(plan, rows, source, replies), ([1], [2, 3]))
        with self.assertRaisesRegex(ValueError, "不可抽检"):
            sample_plan({**plan, "groups": {"a": [1, 2]}}, rows, source, replies)

    def test_sample(self):
        a = sample("test", {"a": list(range(1, 104))}, 10)
        self.assertEqual(len(a), 11)
        self.assertEqual(a, sample("test", {"a": list(range(103, 0, -1))}, 10))
        self.assertEqual(len(sample("test", {"a": list(range(1, 104))}, 20)), 21)
        self.assertEqual(sample("test", {"a": [1, 2]}, 10), [1, 2])
        self.assertIn(501, sample("test", {"a": list(range(1, 500)), "b": [501]}, 10))
        with self.assertRaises(ValueError):
            sample("test", {"a": [1], "b": [1]}, 10)


if __name__ == "__main__":
    unittest.main()
