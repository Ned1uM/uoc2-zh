"""只读核验随仓库交付的索引，无需游戏或已安装的 Mod。"""
from collections import Counter
import csv
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import zipfile

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class TraceTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (HERE / "汉化词条索引.html").read_text("utf8")
        cls.data = json.JSONDecoder().raw_decode(html.split("const D=", 1)[1])[0]
        cls.keys = cls.data["keys"]
        cls.evidence = json.loads((HERE / "离线证据.json").read_text("utf8"))

    def test_numbers_and_plural_forms_are_unambiguous(self):
        entries = [(n, k + ("/" + b if b else "")) for k, r in self.keys.items() for n, b in r["n"]]
        source = rows(REPORTS / "comparison.csv")
        self.assertEqual(sorted(entries), [(int(r["序号"]), r["键路径"]) for r in source])
        self.assertEqual(len(source), 16841)
        self.assertEqual(len(set(n for n, _ in entries)), 16841)

    def test_candidate_does_not_replace_released_text(self):
        changes = rows(REPORTS / "recheck-152/changes.csv")
        military = rows(REPORTS / "v1.5.3-military.csv")
        self.assertEqual((len(changes), len(military)), (118, 179))
        changes += [{**r, "复查译文": r["v1.5.3-rc.1"]} for r in military]
        self.assertEqual(sum("draft" in r for r in self.keys.values()), len(changes))
        for edit in changes:
            item = self.keys[edit["键路径"]]
            self.assertEqual(item["preview"], " ".join(edit["v1.5.2"].replace("↵", "\n").split())[:32])
            self.assertEqual(item["draft"], edit["复查译文"].replace("↵", "\n"))
            self.assertTrue(item["hits"] or item.get("call"))
        extra = {k: r["preview"] for k, r in self.keys.items() if not r["n"]}
        self.assertEqual(extra, {r["补缺键"]: r["补入文本"] for r in rows(REPORTS / "recheck-152/supplements.csv")})
        self.assertEqual(len(extra), 10)

    def test_shipped_candidate_matches_every_change_and_addition(self):
        folder = REPORTS.parent / "release/v1.5.3-rc.1"
        package = folder / "UoC2_ZH_Proofread-v1.5.3-rc.1.zip"
        import hashlib
        with zipfile.ZipFile(package) as z:
            member, = z.namelist()
            payload = z.read(member)
        self.assertEqual(hashlib.sha256(payload).hexdigest(), self.evidence["candidate_yaml_sha256"])
        lines = payload.decode("utf-8-sig").splitlines()
        changed = {k: item for k, item in self.keys.items() if "draft" in item or not item["n"]}
        self.assertEqual(len(changed), 307)
        for key, item in changed.items():
            text = item.get("draft", item["preview"])
            self.assertEqual(json.loads("{" + lines[item["candidate_line"] - 1] + "}"), {key: text})

    def test_dynamic_evidence_is_separate_from_literal_and_tutorial_hits(self):
        dynamic = Counter()
        unlinked = 0
        for k, r in self.keys.items():
            hits = r["hits"]
            unlinked += not hits
            if any(h[3:] == ["dynamic"] for h in hits):
                self.assertTrue(all(h[3:] == ["dynamic"] for h in hits))
                dynamic["army" if k.startswith("id_hq_army_text_") else
                        "milestone" if k.startswith("id_super_tooltip_milestone_") else "auto"] += 1
                for pos, line, reason, _ in hits:
                    self.assertTrue(self.data["files"][pos].endswith(".yml") and line > 0 and reason)
        self.assertEqual(dynamic, {"army": 174, "milestone": 299, "auto": 325})
        self.assertEqual(unlinked, 1153)
        self.assertFalse(self.keys["id_combat_sheet_defender_armor_bonus"]["hits"])
        self.assertEqual(self.data["totals"], self.evidence["totals"])
        self.assertEqual(len(self.keys) - unlinked, self.data["totals"]["keys_with_references"])

    def test_replay_and_score_records_match_all_outputs(self):
        self.assertEqual(len(self.evidence["checks"]), 84)
        self.assertEqual(self.data["scores"], self.evidence["score_labels"])
        scores = rows(HERE / "计分面板英文拼接.csv")
        self.assertEqual(len(scores), 26)
        self.assertEqual(Counter(r["模型"] for r in scores), {"unit_kill": 23, "unit_survive": 3})
        for item, record in zip(scores, self.data["scores"], strict=True):
            self.assertEqual((item["短名键"], item["计分函数离线输出"], item["原始文件（相对 _packages）"],
                              int(item["目标编号"]), int(item["引用行"])),
                             (record["key"], record["text"], record["file"], record["id"], record["line"]))
            self.assertIn(record, self.keys[record["key"]]["score"])

    def test_changed_game_input_stops_before_index_rebuild(self):
        spec = importlib.util.spec_from_file_location("localization_trace", HERE / "trace.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        source = self.evidence["source"]
        tool.check_source(source)
        for part in ("other_modules", "config_sha256"):
            changed = {**source, part: {**source[part], next(iter(source[part])): "0" * 64}}
            with self.subTest(part=part), patch.object(tool, "provenance", return_value=changed):
                with self.assertRaisesRegex(ValueError, "来源指纹"):
                    tool.build()

    def test_release_input_is_identifiable_without_local_installation(self):
        import hashlib
        folder = REPORTS.parent / "release/v1.5.2"
        meta = json.loads((folder / "manifest.json").read_text("utf8"))
        with zipfile.ZipFile(folder / meta["archive"]) as z:
            digest = hashlib.sha256(z.read("UoC2_ZH_Proofread/localization/chi/strings.yml")).hexdigest()
        self.assertEqual(self.evidence["source"].get("release_yaml_sha256"), digest)
        self.assertNotIn("installed_match", self.evidence["source"])


if __name__ == "__main__":
    unittest.main()
