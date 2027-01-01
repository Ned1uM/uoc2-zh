"""Read-only T0–T5 checks. All outputs are compared in place. No application or display launch."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import csv
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys


ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
GAME = "E:/Steam/steamapps/common/Unity of Command 2"
PY = (sys.executable, "-B", "-X", "utf8")
JOBS = [
    ("test_guard.py",), ("baseline.py",), ("t1/events.py",), ("t1/lessons.py",),
    ("t1/milestones.py",), ("t1/milestones/decide.py",),
    ("t1/sample.py",), ("t1/experience/replay.py",),
    ("t1/field/replay_field.py",), ("t1/cross/cross.py",),
    ("t1/hold/hold.py",), ("t1/armor/armor.py",),
    ("t1/interface/context.py","--complete"),
    ("t1/interface/supply_probe.py","--game",GAME),
    ("t1/interface/extra/probe.py","--game",GAME),
    ("t1/tooltips/collect.py",), ("t1/tooltips/replay_supply.py",),
    ("t1/tooltips/replay_combat.py",), ("t1/reorg/replay.py",),
    ("t1/compile_review.py",), ("t1/layout/replay.py",), ("t1/build_view.py",),
    ("t1/test_view.cjs",), ("t2/units/context.py",), ("t2/units/review.py",),
    ("t2/entities/review.py",), ("t2/entities/review.py","--findings"), ("t2/entities/native_routes.py",),
    ("t2/hqs/context.py","--complete","--game",GAME), ("t2/hqs/context.py","--combos","--game",GAME),
    ("t2/units_focus/review.py",), ("t2/compile_t2.py",), ("t2/measure.py",),
    ("t2/measure_d1.py",), ("t2/accept.py",), ("t2/view.py",), ("t2/test_view.cjs",),
    ("t3/cities/context.py","--complete","--game",GAME),
    ("t3/objectives/review.py",), ("t3/objectives/review.py","--findings"), ("t3/objectives/native_routes.py",),
    ("t3/scenario_data/inspect_scenarios.py",), ("t3/places.py",), ("t3/compile_t3.py",),
    ("t3/concordance.py",), ("t3/check_layout.py","e1"), ("t3/check_layout.py","d1"),
    ("t3/panel_probe.py",), ("t3/accept.py",), ("t3/view.py",), ("t3/test_view.cjs",),
    ("t4/army/review.py",), ("t4/story/context.py","--complete","--game",GAME),
    ("t4/dispatch/inspect_dispatch.py",), ("t4/dispatch/inspect_dispatch.py","--pilot"),
    ("t4/dispatch/inspect_dispatch.py","--findings"), ("t4/dispatch/replay_landing.py",),
    ("t4/routes.py",), ("t4/compile_t4.py",), ("t4/layout/replay.py",), ("t4/accept.py",),
    ("t4/view.py",), ("t4/test_view.cjs",),
    ("t5/names/review.py",), ("t5/actions/audit_actions.py","--pilot"),
    ("t5/actions/audit_actions.py","--decisions"), ("t5/compile_t5.py",),
    ("t5/meaning.py",), ("t5/structure_check.py",), ("t5/typed_args.py",),
    ("t5/trace_keys.py",), ("t5/fixed_values.py",), ("t5/layout/replay.py","--pilot"),
    ("t5/layout/replay.py",), ("t5/unit_regression.py",), ("t5/panel_regression.py",),
    ("t5/accept.py",), ("t5/view.py",), ("t5/test_view.cjs",),
    ("../../tools/project_status.py",),
    ("../../tools/check_queue.py","--complete","--summary")
]


def check_inputs():
    pins = json.loads((ROOT/"t0/summary.json").read_text(encoding="utf8"))["inputs"]
    for p, digest in pins.items():
        if sha256((PROJECT/p).read_bytes()).hexdigest()!=digest:
            raise ValueError("项目底稿或历史证据有变化 "+p)
    print(f"已核 {len(pins)} 份冻结输入，含 {sum(p.startswith('reviews/') for p in pins)} 份复核分片。",flush=True)


def cross_check():
    state = json.loads((PROJECT.parent/"PROJECT_STATUS.json").read_text(encoding="utf8"))["text_quality_review"]
    check = state["t1"]
    summary = json.loads((ROOT/"t1/summary.json").read_text(encoding="utf8"))
    layout = json.loads((ROOT/"t1/layout/summary.json").read_text(encoding="utf8"))
    def records(file):
        with (ROOT/file).open(encoding="utf-8-sig",newline="") as stream:
            return list(csv.DictReader(stream))
    audit=records("t1/decisions.csv")
    entries={int(r["n"]):r for r in audit}
    proposals=records("t1/proposals.csv")
    keys={int(r["n"]) for r in proposals}
    protected={int(r["n"]) for r in records("t0/inventory.csv") if r["protected"]=="1"}
    fields={"保留":"retained","保护样本":"protected","沿用":"prior_evidence","待补证":"pending_evidence",
            "暂缓":"deferred","建议修改":"proposed"}
    if any(summary["totals"][k]!=check[f] or sum(x["decision"]==k for x in audit)!=check[f]
           for k,f in fields.items()):
        raise ValueError("逐条统计不一致")
    if not (state["review_only"] and state["font_adaptation_paused"] and not state["merge_authorized"]
            and not check["in_game_tested"] and check["proposals_applied"]==0
            and len(entries)==check["coverage"]==check["scope"]==len(audit)==2905
            and len(keys)==len(proposals)==layout["proposals"]==check["proposed"]
            and keys=={n for n,v in entries.items() if v["decision"]=="建议修改"}
            and len(protected)==50 and protected & keys == {8368,8641}
            and set(check["sample_exceptions"])=={8368,8641}
            and set(check["approved_corrections"])=={8368,8370,8641,8744} and not check["linked_proposals_on_hold"]
            and summary["priorities"]==check["priorities"]
            and not layout["line_edge_alerts"] and not layout["live_game_tested"]
            and sum(v["count"] for s in layout["grid"].values() for v in s.values())==930):
        raise ValueError("复核范围、联动或排版统计有变化")
    t2=state["t2"]
    second=json.loads((ROOT/"t2/summary.json").read_text(encoding="utf8"))
    metrics=json.loads((ROOT/"t2/acceptance.json").read_text(encoding="utf8"))
    if any(second["totals"][k]!=t2[f] for k,f in fields.items() if k!="暂缓"):
        raise ValueError("T2 分类统计与项目状态不符")
    if not (second["entries"]==t2["scope"]==8664 and t2["priorities"]==second["priorities"]
            and metrics["d1_150"]["new_title_ids"]==t2["d1_150_risk_titles"]
            and metrics["reviewed_drafts"]==check["proposed"]+t2["proposed"]==339
            and not t2["proposals_applied"] and not t2["in_game_tested"]):
        raise ValueError("T2 与基线不一致")
    third=json.loads((ROOT/"t3/summary.json").read_text(encoding="utf8"))
    audit3=json.loads((ROOT/"t3/acceptance.json").read_text(encoding="utf8"))
    t3=state["t3"]
    if any(third["totals"][k]!=t3[f] for k,f in fields.items() if k!="暂缓"):
        raise ValueError("T3 分类统计与项目状态不符")
    if not (third["entries"]==t3["scope"]==3990 and third["priorities"]==t3["priorities"]
            and audit3["proposed_total"]==t3["drafts_through_t3"]==400
            and audit3["linked"]==t3["linked_to_t1_t2"] and audit3["d1_watch"]==t3["d1_150_risk_titles"]
            and not t3["proposals_applied"] and not t3["in_game_tested"]):
        raise ValueError("T3 与基线不一致")
    fourth=json.loads((ROOT/"t4/summary.json").read_text(encoding="utf8"))
    audit4=json.loads((ROOT/"t4/acceptance.json").read_text(encoding="utf8"))
    t4=state["t4"]
    if any(fourth["totals"][k]!=t4[f] for k,f in fields.items() if k!="暂缓"):
        raise ValueError("T4 分类统计与项目状态不符")
    if not (fourth["entries"]==t4["scope"]==1246 and fourth["priorities"]==t4["priorities"]
            and fourth["t1_linked"]==t4["t1_returns"] and audit4["t1_returns"]==t4["linked_milestone_texts_in_t1"]==135
            and fourth["proposed_including_t1"]==audit4["t4_current"]==170
            and audit4["proposed_total"]==t4["drafts_through_t4"]==570
            and audit4["reviewed_english"]==16805 and audit4["dictionary_total"]==16852
            and t4["layout_comparisons"]==audit4["layout"]
            and not t4["proposals_applied"] and not t4["in_game_tested"]):
        raise ValueError("T4 与基线不一致")
    fifth=json.loads((ROOT/"t5/summary.json").read_text(encoding="utf8"))
    audit5=json.loads((ROOT/"t5/acceptance.json").read_text(encoding="utf8"))
    t5=state["t5"]
    if not (audit5["working_sha256"]==state["working_sha256"]
            and t5["dictionary_total"]==audit5["dictionary_total"]==16852
            and t5["linked_checks"]==audit5["linked_checks"]==fifth["examined"]==230
            and t5["proposed"]==fifth["proposed"]==len(records("t5/proposals.csv"))==31
            and t5["additional"]==fifth["additional"]==30 and fifth["refined"]==t5["refined"]==[7662]
            and t5["priorities"]==fifth["priorities"] and t5["issues"]==fifth["issues"]
            and t5["drafts_through_t5"]==fifth["cumulative"]==audit5["proposed_total"]==600
            and t5["pending_through_t5"]==audit5["overall"]["待补证"]==317
            and t5["layout_comparisons"]==audit5["layout"]["comparisons"]==426
            and t5["d1_150_risk_titles"]==audit5["d1_150"]["new_title_ids"]
            and t5["fixed_english_watch"]==audit5["fixed_english_watch"]==[5658]
            and t5["d1_added"]==audit5["d1_t5_risk"]==[15983]
            and not t5["proposals_applied"] and not t5["in_game_tested"]):
        raise ValueError("T5 交叉核查与状态不一致")
    for p in ROOT.rglob("*.md"):
        for url in re.findall(r"\[[^\]\n]*\]\(([^)]+)\)",p.read_text(encoding="utf8")):
            if not url.startswith(("#","https://")) and not (p.parent/url.split("#")[0]).exists():
                raise ValueError(f"链接缺失 {p.name} {url}")
    print("范围、建议、保护样本、排版统计和报告路径一致。",flush=True)


def check_one(args):
    runner = (shutil.which("node"),) if args[0].endswith(".cjs") else PY
    if not runner[0]:
        raise RuntimeError("交互测试需要本地 Node.js")
    proc = subprocess.run([*runner,*args],cwd=ROOT,capture_output=True,encoding="utf8",errors="replace")
    if proc.returncode:
        raise RuntimeError(f"{args[0]} 失败\n{proc.stdout}\n{proc.stderr}")
    print("OK",args[0],flush=True)


if __name__=="__main__":
    if sys.version_info[:2]!=(3,14):
        raise RuntimeError("请使用匹配此 Build 的 CPython 3.14")
    if not (ROOT/"t1/layout/replay.json").is_file():
        raise RuntimeError("缺原始排版证据")
    check_inputs()
    cross_check()
    try:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(check_one,JOBS))
    finally:
        check_inputs()
    print(f"{len(JOBS)} 项复验通过。未启动游戏，未合并。")
