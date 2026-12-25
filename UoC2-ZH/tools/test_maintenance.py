"""Local, read-only checks. No installation, staging or release writes."""
import unittest
from unittest.mock import patch
from pathlib import Path

import build_candidate as build
from candidate_checks import regression
from project_status import check_scope, load_project, scope_baseline, summary
from review_risk import risk, sample, sample_plan
from prepare import W, read


class CycleTests(unittest.TestCase):
    def test_threshold(self):
        from review_cycle import target, gate
        self.assertEqual([target(n) for n in (7741,11103,14463)], [11102,14463,16805])
        for a,b in [(7741,11101),(14463,16804),(16805,16805)]:
            with self.assertRaises(ValueError):
                gate(a,b,"planning")
        gate(7741,11102,"planning")
        gate(14463,16805,"planning")
        gate(14463,16747,"planning",58)
        gate(16747,16747,"planning",58,1)
        with self.assertRaises(ValueError):
            gate(16747,16747,"planning",58)
        with self.assertRaises(ValueError):
            gate(14463,16747,"planning",57)
        with self.assertRaises(ValueError):
            gate(7741,11101,"planning",1)
        with self.assertRaises(ValueError):
            gate(7741,11102,"awaiting_game_test")

    def test_completed_corrections(self):
        from review_cycle import TOTAL, check_corrections, edit_digest
        old = {1: "旧译", 2: "未改"}
        rows = {1: dict(text="新译", review="待合并复核 R_a"),
                2: dict(text="未改", review="独立复核 R_b")}
        cfg = dict(stage="planning", build=1, stable="v1.0.0")
        scope = dict(version="v1.0.1-rc.1", base_tag=cfg["stable"], build=1,
                     scope={"units": [1]}, edits_sha256=edit_digest([(1, "旧译", "新译")]))
        def check(current=rows, merged=TOTAL, added=0, status=cfg, frozen=scope):
            check_corrections(current, merged, added, status, frozen, old)
        check()
        for args in [dict(merged=TOTAL-1), dict(added=1), dict(status=dict(cfg, stage="stable")),
                     dict(current={**rows, 2: dict(rows[2], review="待裁决")}),
                     dict(current={**rows, 1: dict(rows[1], text="未批准")}),
                     dict(current={**rows, 1: dict(rows[1], text="旧译")}),
                     dict(current={**rows, 2: dict(rows[2], review="待合并复核 R_b")}),
                     dict(frozen=dict(scope, base_tag="v0.9.0")), dict(frozen=dict(scope, build=2)),
                     dict(frozen=dict(scope, scope={"units": [1, 1]})),
                     dict(frozen=dict(scope, scope={"units": [1, 2]})),
                     dict(frozen=dict(scope, scope={"units": [2]}))]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                check(**args)

    def test_guards(self):
        import merge
        import review_cycle
        with patch.object(review_cycle, "snapshot", return_value=({},7741,1)), patch.object(merge, "base") as base:
            with self.assertRaisesRegex(ValueError,"节点"):
                merge.run()
            base.assert_not_called()
            with self.assertRaisesRegex(ValueError,"未合并"):
                build.run(None,None,False)
        pending = {1: {"review": "待合并复核 R_a"}}
        with patch("review_cycle.snapshot", return_value=(pending, 16805, 0)):
            with self.assertRaisesRegex(ValueError, "未合并"):
                build.run(None, None, False)
            with patch.object(merge, "sha", return_value="drift"), patch.object(merge, "base") as base:
                with self.assertRaisesRegex(ValueError, "范围指纹"):
                    merge.run(corrections=("v1.5.2-rc.1", "expected"))
                base.assert_not_called()

    def test_merge_in_memory(self):
        import json
        import merge
        from review_cycle import overlay, TOTAL, LEGACY
        # Synthetic rows only. Replace all file inputs and outputs.
        src = {n: dict(n=n,k=str(n),en="Go",zh="走",module="test") for n in range(1,TOTAL+1)}
        ids = sorted(LEGACY) + [n for n in src if n > 50 and n not in LEGACY]
        task = "R_v120_soviet_units"
        files = {Path("A00.jsonl"): range(1,51), Path("B01.jsonl"): range(51,TOTAL+1)}
        data = {p: [dict(n=n,text="走",state="保留",note="test") for n in ns] for p,ns in files.items()}
        decisions = [dict(n=n,note="ok") for n in ids[:11052]]
        decisions[-1]["text"] = "前进"
        data[Path(task+".jsonl")] = decisions
        old = set(ids[:7691])
        entries = [dict(row, batch="A00" if n<=50 else "B01",text="走",state="保留",
                        review="试译已确认" if n<=50 else "独立复核 "+task if n in old else "待独立复核",
                        review_note="ok" if n in old else "") for n,row in src.items()]
        rows, added = overlay(entries,7741,[(task,r) for r in decisions],[])
        def listing(path, pattern):
            if pattern != "*.jsonl":
                return []
            return list(files) if path.name == "batches" else [Path(task+".jsonl")]
        with (patch("review_cycle.snapshot",return_value=(rows,7741,added)),
              patch("project_status.load_project",return_value=({"stage":"planning"},{})),
              patch("check_queue.check"), patch.object(merge,"base",return_value=(src,{},[])),
              patch.object(Path,"glob",listing), patch.object(merge,"lines",side_effect=data.get),
              patch.object(merge,"sha"), patch.object(merge,"csvfile"),
              patch.object(Path,"write_text") as write, patch("builtins.print")):
            merge.sha.return_value = "test"
            merge.run()
        saved = json.loads(write.call_args_list[0].args[0])
        self.assertEqual(saved["reviewed"],11102)
        _, added = overlay(saved["entries"],11102,[(task,r) for r in decisions],[])
        self.assertEqual(added,0)

    def test_overlay(self):
        from review_cycle import overlay
        row = dict(n=1, en="Go {0}", text="去 {0}", zh="去 {0}", batch="A01",
                   review="待独立复核", state="保留", review_note="")
        item = dict(n=1, note="核对动作")
        def view(records, held=(), source=row, count=0):
            return overlay([source],count,[("R_test",r) for r in records],held)
        self.assertEqual(view([item])[1],1)
        self.assertEqual(view([], [dict(item,state="存疑")])[1],0)
        self.assertEqual(view([dict(item,text="前往 {0}")])[0][1]["text"],"前往 {0}")
        self.assertEqual(row["text"],"去 {0}")
        self.assertEqual(view([item],source=dict(row,review="独立复核 R_test",review_note=item["note"]),count=1)[1],0)
        old = dict(row,review="独立复核 R_test",review_note=item["note"])
        fixed, added = view([dict(item,text="前往 {0}",note="反馈复核")], source=old,count=1)
        self.assertEqual((fixed[1]["text"],added),("前往 {0}",0))
        for bad in [[item,item],[dict(item,text="去")],[dict(item,state="存疑")],
                    [dict(item,n=2)],[dict(item,note=" ")],[dict(item,text="去 {0}\n")]]:
            with self.assertRaises(ValueError):
                view(bad)
        with self.assertRaises(ValueError):
            view([item],[dict(item,state="存疑")])
        with self.assertRaises(ValueError):
            view([item],source=dict(row,review="待裁决",state="存疑"))


class MaintenanceTests(unittest.TestCase):
    def test_historical_status_uses_the_tag_after_the_working_status_changes(self):
        from subprocess import check_output

        version = "v1.5.2"
        manifest = read(W / "release" / version / "manifest.json")
        historical = check_output(["git", "show", f"{version}:UoC2-ZH/translation_status.json"], cwd=W)
        actual_read = Path.read_bytes

        def changed_working_status(path):
            return b"{}" if path == W / "translation_status.json" else actual_read(path)

        with patch.object(Path, "read_bytes", changed_working_status):
            frozen = build.release_status(version)
            self.assertEqual(frozen["reviewed"], manifest["english"])
            self.assertEqual(frozen["entries"][9892]["text"], "在第 {} 回合前消灭单位")
            self.assertEqual(build.digest(historical), manifest["status_sha256"])

    def test_candidate_adds_only_frozen_supplements(self):
        from check_scenario_refs import reviewed_supplements, SUPPLEMENT_SHA256
        from review_cycle import edit_digest

        tag = "tag:yaml.org,2002:str"
        key = ("id_keep",)
        extra = ("id_ff_spec_dlc10_full",)
        row = dict(n=1, k=key[0], en="Old", zh="旧译", text="新译", state="改译",
                   module="units", note="初审", review_note="独立复核", batch="B01")
        baseline = {key: ("旧译", 1, tag)}
        expected = {key: ("新译", tag), **{(k,): (v, tag) for k, v in reviewed_supplements().items()}}
        scope = dict(supplements_sha256=SUPPLEMENT_SHA256,
                     edits_sha256=edit_digest([(1, "旧译", "新译")]))
        status = dict(supplements_sha256=SUPPLEMENT_SHA256)
        info = dict(english=1, entries=1, zip_sha256="zip", yaml_sha256="yaml")
        with patch.object(build, "base", return_value=({1: row}, {}, [])), \
                patch.object(build, "baseline", return_value=(info, baseline)), \
                patch.object(build, "read", return_value=status), \
                patch.object(build, "render", return_value=([row], b"dictionary", expected, [])) as render:
            *_, result, _ = build.candidate_data("v1.5.2", 25892462, {"names": [1]}, scope=scope)
            self.assertEqual((result["entries"], result["dictionary_entries"], result["added_since_stable"]),
                             (1, 11, 10))
            for wrong in ({}, dict(scope, supplements_sha256="elsewhere"), dict(scope, edits_sha256="other")):
                with self.subTest(scope=wrong), self.assertRaises(ValueError):
                    build.candidate_data("v1.5.2", 25892462, {"names": [1]}, scope=wrong)
            for wrong in ({k: v for k, v in expected.items() if k not in {extra, key}},
                          {**expected, extra: ("错误覆盖", tag)},
                          {**expected, extra: ("西班牙民族联盟", "tag:yaml.org,2002:int")},
                          {**expected, key: ("新译", "tag:yaml.org,2002:int")},
                          {**expected, ("id_extra",): ("越界新增", tag)}):
                with self.subTest(keys=wrong.keys()), self.assertRaises(ValueError):
                    render.return_value = ([row], b"dictionary", wrong, [])
                    build.candidate_data("v1.5.2", 25892462, {"names": [1]}, scope=scope)

    def test_backlog_keeps_reviewed_temporary_names(self):
        states = [
            ("存疑", "旧待裁决"),
            ("改译", "暂译，待考。新证据不足。"),
            ("保留", "暂译，待考。沿用旧名称。"),
            ("改译", "已确认的军制"),
        ]
        rows = [dict(n=n, k=f"key{n}", en=f"Unit {n}", zh=f"原译{n}",
                     text=f"译文{n}" if state != "保留" else f"原译{n}",
                     state=state, module="units", note="初审", review_note=note, batch="B01")
                for n, (state, note) in enumerate(states, 1)]
        frozen = {row["n"]: row for row in rows}
        tag = "tag:yaml.org,2002:str"
        old = {(row["k"],): (row["zh"], 1, tag) for row in rows}
        expected = {(row["k"],): (row["text"], tag) for row in rows}
        old_info = dict(english=4, entries=4, zip_sha256="zip", yaml_sha256="yaml")
        with patch.object(build, "base", return_value=(frozen, {}, [])), \
                patch.object(build, "baseline", return_value=(old_info, old)), \
                patch.object(build, "read", return_value={}), \
                patch.object(build, "render", return_value=(rows, b"candidate", expected, [])):
            _, _, backlog, _, info, _ = build.candidate_data(
                "v1.5.0", 25892462, {"names": [1, 2, 4]})
        self.assertEqual([row[0] for row in backlog], [1, 2, 3])
        self.assertEqual(info["deferred"], 3)
        self.assertEqual(backlog[2][8], "暂译，待考。沿用旧名称。")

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
        # Exercise stage and version guards independently of unmerged reviews in this checkout.
        with patch("review_cycle.snapshot", return_value=({}, 16805, 0)), \
                patch.object(build, "candidate_data") as prepare, patch.object(Path, "mkdir") as mkdir:
            with patch.object(build, "load_project", return_value=({**cfg, "stage": "planning"}, groups)):
                for verify_only in (True, False):
                    with self.assertRaisesRegex(ValueError, "工作稿"):
                        build.run(cfg["candidate"], base, verify_only)
            with patch.object(build, "load_project", return_value=({**cfg, "stable": base, "stage": "building"}, groups)):
                with self.assertRaisesRegex(ValueError, "版本"):
                    build.run("invalid", base, True)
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
        text = {r["n"]: r["text"] for r in build.release_status("v1.5.2")["entries"]}
        regression(text)
        for n, wrong in [(9906, "最迟第{1}回合占领，守至第{0}回合"),
                         (9893, "最迟第 {} 回合消灭单位"), (9148, "丢失目标"), (7877, "全部登陆"),
                         (12743, "第32军"), (11634, "美军第1装甲师R战斗指挥部"),
                         (13261, "第3坦克集团军（后备军）"), (2816, "155毫米“长腿汤姆”榴弹炮"),
                         (4556, "第1坦克军")]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                regression({**text, n: wrong})

    def test_revised_objective_boundaries(self):
        from review_cycle import snapshot
        rows, _, _ = snapshot()
        text = {n: row["text"] for n, row in rows.items()}
        regression(text, revised_objectives=True)
        for n, wrong in [
            (9329, "指定类型的兵力点损失不得超过 NUM 个。\n"),
            (9330, "指定类型的配属分队损失不得超过 NUM 支。\n"),
            (9331, "被摧毁的城市和桥梁合计不得超过 NUM 个。\n"),
            (9333, "俘获 NUM 人。\n"),
            (9893, "在第 {} 回合前消灭单位"),
            (9896, "战俘数至少 {1}（当前：{0}）"),
            (9897, "摧毁数量不超过 {}（当前：{}）"),
        ]:
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, str(n)):
                regression({**text, n: wrong}, revised_objectives=True)

    def test_future_scope_cannot_reapply_or_forget_supplements(self):
        from supplements import SUPPLEMENT_SHA256 as pin, supplement_fingerprint, reviewed_supplements
        self.assertIsNone(supplement_fingerprint("v1.5.2-rc.1", None, None))
        self.assertEqual(supplement_fingerprint("v1.5.3-rc.1", None, pin), pin)
        self.assertEqual(supplement_fingerprint("v1.5.4-rc.1", pin, None), pin)
        with self.assertRaises(ValueError):
            supplement_fingerprint("v1.5.3-rc.1", None, None)
        with self.assertRaises(ValueError):
            supplement_fingerprint("v1.5.4-rc.1", pin, pin)
        with self.assertRaises(ValueError):
            reviewed_supplements(25892463, pin)
        with patch("supplements.SUPPLEMENT_TABLE") as src:
            src.read_bytes.return_value = b"changed"
            with self.assertRaisesRegex(ValueError, "清单"):
                reviewed_supplements(25892462, pin)

    def test_approved_additions_do_not_relax_original_key_types(self):
        from check_scenario_refs import check_keys, reviewed_supplements
        from delta import parse, yaml
        support = reviewed_supplements()
        source = {"eng": {}, "chi": {("id_retained",): ("原值", None, None, "tag:yaml.org,2002:str")}}
        valid = parse(yaml.safe_dump({"id_retained": "新译", **support}).encode(), "positive")
        check_keys(valid, source, additions=support)
        for key in [("id_retained",), (next(iter(support)),)]:
            changed = dict(valid)
            text, line, _ = changed[key]
            changed[key] = text, line, "tag:yaml.org,2002:int"
            with self.subTest(key=key), self.assertRaises(ValueError):
                check_keys(changed, source, additions=support)
            del changed[key]
            with self.subTest(deleted=key), self.assertRaises(ValueError):
                check_keys(changed, source, additions=support)

    def test_supplements_require_an_explicit_preview_or_frozen_approval(self):
        from check_scenario_refs import check_keys
        from delta import parse, yaml
        translations = {
            "id_ff_spec_dlc10_full": "西班牙民族联盟",
            "id_hq_name_super_brief_AdA": "AdA",
            "id_hq_name_super_brief_6SS": "6SS",
            "id_hq_name_super_brief_1BA": "1BA",
            "id_hq_name_super_brief_Ka": "Ka",
            "id_objective_name_full_Spas_minus_Demensk": "斯帕斯-杰缅斯克（Spas-Demensk）",
            "id_objective_name_full_Yelnya": "叶尔尼亚（Yelnya）",
            "id_objective_name_full_Yartsevo": "亚尔采沃（Yartsevo）",
            "id_objective_name_full_Dorogobuzh": "多罗戈布日（Dorogobuzh）",
            "id_objective_name_full_Roslavl": "罗斯拉夫（Roslavl）",
        }
        stable = parse(b'id_keep: keep', 'base')
        source = {"eng": stable, "chi": stable}
        additions = parse(yaml.safe_dump(translations).encode(), 'supplements')
        preview = stable | additions
        check_keys(stable, source)
        check_keys(preview, source, reviewed=True)
        with self.assertRaises(ValueError):
            check_keys(preview, source)
        key = ("id_ff_spec_dlc10_full",)
        for wrong in (stable, additions, preview | {("id_extra",): additions[key]},
                      preview | {key: ("错名", *additions[key][1:])},
                      preview | {key: ("西班牙民族联盟", 1, "tag:yaml.org,2002:int")}):
            with self.assertRaises(ValueError):
                check_keys(wrong, source, reviewed=True)
        for lang in ("eng", "chi"):
            with self.subTest(lang=lang), self.assertRaises(ValueError):
                check_keys(preview, {**source, lang: stable | {key: additions[key]}}, reviewed=True)

    def test_face_down_card_can_be_discarded_without_prestige(self):
        from review_cycle import snapshot
        rows, _, _ = snapshot()
        footer = rows[9247]["text"]
        self.assertIn("暂时无法使用", footer)
        self.assertIn("拖入回收栏将弃掉此牌", footer)
        self.assertIn("不返还声望", footer)
        for n in (8731, 8732):
            with self.subTest(n=n):
                self.assertIn("拖入回收栏可腾出槽位", rows[n]["text"])
                self.assertIn("无法回收声望", rows[n]["text"])

    def test_historical_milestones(self):
        from review_cycle import snapshot
        rows, _, _ = snapshot()
        for n, fact, error in [
            (8907, "六个多星期", "两个多月"),
            (9079, "游击队枪决", "殴打致死"),
            (9151, "科涅夫的乌克兰第2方面军", "乌克兰第1方面军"),
        ]:
            with self.subTest(n=n):
                self.assertIn(fact, rows[n]["text"])
                self.assertNotIn(error, rows[n]["text"])

    def test_only_approved_front_number_can_change(self):
        from check_revisions_152 import check_revision
        old = "反击科涅夫的乌克兰第1方面军。直到 1944 年才获解放。"
        new = "反击科涅夫的乌克兰第2方面军。直到 1944 年才获解放。"
        check_revision(9151, old, new)
        for n, wrong in [(9151, old), (9151, new.replace("1944", "1943")),
                         (9151, new.replace("第2", "第3")), (9151, new + "{}"),
                         (9151, new + "//"), (7855, new)]:
            with self.subTest(n=n, wrong=wrong), self.assertRaisesRegex(ValueError, str(n)):
                check_revision(n, old, wrong)

    def test_partial_names(self):
        from check_revisions_152 import partial_names
        from review_cycle import snapshot
        rows, _, _ = snapshot()
        partial_names(rows)
        for n, wrong in [(12348, "美军第28步兵师（部分）"), (16005, "第101空降师（一部）")]:
            with self.subTest(n=n), self.assertRaisesRegex(ValueError, str(n)):
                partial_names({**rows, n: dict(rows[n], text=wrong)})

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

    def test_name_sampling(self):
        def row(n, en, text, module="units", **extra):
            return dict(n=n, k=str(n), en=en, zh=text, text=text, module=module,
                        review="独立复核 R_test" if n == 1 else "待独立复核", **extra)

        def check(anchor, item, mode="number", **overrides):
            rule = dict(kind=mode, anchor=1, context="同战区同军制", **overrides)
            plan = dict(task="T", pilot_passed=True, percent=20, groups={"g": [2]},
                        evidence="reports/P01.md", rules={"g": rule})
            return sample_plan(plan, {1: anchor, 2: item}, [item], [dict(n=2, note="核过编号与后缀")])

        anchor = row(1, "101. Jg", "第101猎兵师")
        self.assertEqual(check(anchor, row(2, "102. Jg", "第102猎兵师")), ([2], []))
        city = row(1, "Aachen", "亚琛", "objectives")
        self.assertEqual(check(city, row(2, "Aachen", "亚琛", "cities"), "same"), ([2], []))
        for item in [row(2, "102. Jg", "第103猎兵师"), row(2, "102. JD", "第102猎兵师"),
                     row(2, "102. Jg", "第102猎兵师", state="存疑"),
                     row(2, "1/102. Jg", "第102猎兵师"), row(2, "102. Jg", "第102猎兵师", format_flags=["!"])]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                check(anchor, item)
        with self.assertRaises(ValueError):
            check({**anchor, "review": "待独立复核"}, row(2, "102. Jg", "第102猎兵师"))
        with self.assertRaises(ValueError):
            check(city, row(2, "Aachen", "亚琛城", "cities"), "same")

    def test_name_evidence(self):
        anchor = dict(n=1, k="first", module="entities", review="独立复核 R_01",
                      en="Brigade 23", zh="第32旅", text="第32旅")
        row = {**anchor, "n": 2, "k": "second", "review": "待独立复核"}
        plan = dict(task="T", pilot_passed=True, percent=10, groups={"grp": [2]},
                    evidence="reports/P01.md", rules={"grp": dict(kind="same", anchor=1, context="同一部队")})
        args = ({1: anchor, 2: row}, [row], [dict(n=2, note="相同")])
        with self.assertRaisesRegex(ValueError, "全查"):
            sample_plan(plan, *args)
        with self.assertRaisesRegex(ValueError, "报告缺失"):
            sample_plan({**plan, "evidence": "../README.md"}, *args)

    def test_mandatory_reference(self):
        rows = {n: dict(n=n, k=str(n), en="Aachen", text="亚琛", zh="亚琛", module="cities",
                        review="待独立复核", state="保留") for n in range(1, 22)}
        replies = [dict(n=n, note="同一地点") for n in rows]
        rule = dict(kind="same", anchor=1, context="同地点", anchor_checked=True)
        plan = dict(task="T", pilot_passed=True, percent=10, groups={"g": list(range(2, 22))},
                    evidence="reports/P01.md", rules={"g": rule})
        source = list(rows.values())
        chosen, mandatory = sample_plan(plan, rows, source, replies)
        self.assertEqual((len(chosen), mandatory), (10, [1]))
        for patch_rule in ({"anchor_checked": False}, {"anchor": 2}):
            with self.assertRaises(ValueError):
                sample_plan({**plan, "rules": {"g": {**rule, **patch_rule}}}, rows, source, replies)
        for failure in ({"state": "存疑"}, {"text": "异名"}, {"note": ""}):
            with self.assertRaises(ValueError):
                sample_plan(plan, rows, source, [{**replies[0], **failure}, *replies[1:]])

    def test_draft(self):
        cfg, groups = load_project()
        draft = {**cfg, "stage": "planning"}
        with patch("project_status.load_project", return_value=(draft, groups)), patch("builtins.print") as log:
            summary()
            self.assertTrue(any("工作稿" in str(call) for call in log.call_args_list))
        with patch.object(build, "load_project", return_value=(draft, groups)):
            with self.assertRaisesRegex(ValueError, "工作稿"):
                build.run(None, None, True)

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
