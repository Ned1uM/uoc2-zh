"""按冻结的两张改译表、白名单及本机只读资源重放 v1.5.3-rc.1。"""
from collections import Counter
import re
import sys

from build_candidate import DELTA, BACKLOG, archive_yaml, digest, release_status
from candidate_checks import regression
from check_revisions_152 import check_revision, partial_names, table
from check_scenario_refs import check_data
from delta import parse
from merge import controls, parts
from prepare import W, read, sha
from project_status import require
from review_cycle import edit_digest
from supplements import reviewed_supplements
from unit_contexts_152 import collect

sys.path.insert(0, str(W / "reports/localization-trace"))
from probe import experiment

OLD, RC = "v1.5.2", "v1.5.3-rc.1"
REPORTS = W / "reports"
SCOPE_HASH = "6ca690902c423a499494636843772ee6b6d427e4916beb327fdaa61966a2299e"


def unpack(version):
    folder = W / "release" / version
    meta = read(folder / "manifest.json")
    package = folder / f"UoC2_ZH_Proofread-{version}.zip"
    require(meta["version"] == version and meta["build"] == 25892462
            and meta["archive"] == package.name and sha(package) == meta["zip_sha256"], "ZIP 变化")
    data = archive_yaml(package)
    require(digest(data) == meta["yaml_sha256"], "词典变化")
    return data, parse(data, version)


def approved(scope, rows):
    edits = {}
    for group, file, col, fingerprint in [
        ("recheck_152", "recheck-152/changes.csv", "复查译文", "recheck_sha256"),
        ("military_names", "v1.5.3-military.csv", RC, "military_sha256"),
    ]:
        path = REPORTS / file
        records = table(path)
        require(sha(path) == scope[fingerprint] and
                [int(r["序号"]) for r in records] == scope["scope"][group], "复核表或范围不符 " + file)
        for r in records:
            n = int(r["序号"])
            row = rows[n]
            before, after = (r[k].replace("↵", "\n") for k in (OLD, col))
            require(n not in edits and row["batch"] != "A00" and before != after
                    and (r["键路径"], r["英文原文"].replace("↵", "\n"), before)
                    == (row["k"], row["en"], row["text"]), f"键或基线变化 {n}")
            if group == "recheck_152":
                check_revision(n, before, after)
            else:
                require(row["module"] == "units" and r["蓝字序号"] and r["来源"] and
                        parts(before) == parts(after) and controls(before) == controls(after),
                        f"军事专名格式或证据缺失 {n}")
                # 允许按隶属重排。仅 Kama 有外证补出的编制番号，不能顺带改动别的数字。
                wanted = Counter(re.findall(r"\d+", before))
                if n == 16645:
                    wanted["23"] += 1
                require(Counter(re.findall(r"\d+", after)) == wanted, f"番号变化 {n}")
            edits[n] = after
    require(edit_digest((n, rows[n]["text"], t) for n, t in edits.items()) == scope["edits_sha256"],
            "批准的译文指纹变化")
    return edits


def check_context(entries, changed, texts):
    data = collect(entries=entries)
    units, blue = data["units"], data["blue"]
    counts = Counter(u["status"] for u in units.values())
    require(counts == dict(documented_scenario=5866, catalogue_only=557, no_static_reference=19)
            and len(blue) == 150, "名册或蓝字来源变化")
    for record in table(REPORTS / "v1.5.3-military.csv"):
        n = int(record["序号"])
        refs = units[n]["occurrences"] + units[n]["catalogue"]
        links = {f"{r['owner'].split('/')[-1].removesuffix('.usc')}/{r['scenario'] or '名册'}#{r['unit_id']}"
                 for r in refs}
        days = sorted({r["appearance_date"] or r["date"] for r in refs if r["date"]})
        require(links == set(record["战役或独立包/关卡及单位ID"].split(" / "))
                and {r["type"] for r in refs} == set(record["主单位类型"].split(" / "))
                and {str(blue[r["blue_key"]]["n"]) for r in refs} == set(record["蓝字序号"].split(" / "))
                and (" / ".join(dict.fromkeys(days[:1] + days[-1:])) or "仅名册")
                == record["关卡或到达首末日期"], f"场景、日期或兵种变化 {n}")
    full = {n for n in changed if units[n]["key"].startswith("id_unit_name_full_")}
    require(len(changed) == 203 and full == {16789, 16800}, "全名与面板标题范围错误")
    for n in (13556, 13654, 11914, 11431, 10499, 16281, 12455, 13165, 16725, 16726):
        print(n, texts[n])
    for n, value in {
        13556: "皇家东肯特团（Buffs）第4营", 13654: "皇家东肯特团第4营",
        11914: "第22“阿尔卑斯猎兵”步兵师", 11431: "英国第1空降部队（2）",
        10499: "第10猎兵营", 16281: "第10自行车猎兵旅", 15494: "第92摩托化掷弹兵旅",
        16725: "“3月23日”黑衫集群", 16726: "“1月3日”黑衫集群",
        11401: "第1“3月23日”黑衫师", 13547: "第4“1月3日”黑衫师",
    }.items():
        require(texts[n] == value, f"专题回归 {n}")
    for n, unit in units.items():
        en = unit["english"]
        if re.search(r"\bKG\d*\b", en):
            require("战斗群" in texts[n], f"遗漏战斗群 {n}")
        if re.search(r"\(-\)", en):
            require("缺编" in texts[n], f"遗漏缺编 {n}")
        if re.search(r"\(Ma\.?\)", en):
            require("主力" in texts[n], f"遗漏主力 {n}")
    print("关卡与名册", dict(counts), "兵种键", len(blue), "改动短名", len(changed - full), "全名", len(full))


def run():
    path = REPORTS / f"{RC}-scope.json"
    require(sha(path) == SCOPE_HASH, "范围指纹变化")
    scope = read(path)
    base = release_status(OLD)["entries"]
    rows = {r["n"]: r for r in base}
    edits = approved(scope, rows)
    extra = reviewed_supplements(scope["build"], scope["supplements_sha256"])
    original, before = unpack(OLD)
    payload, after = unpack(RC)
    require(len(before) == len(rows) == 16841 and len(edits) == 297 and len(extra) == 10, "计数不符")
    require(after.keys() - before.keys() == {(k,) for k in extra}
            and not (before.keys() - after.keys()), "非法增删")
    texts = {}
    for n, row in rows.items():
        key = tuple(row["k"].split("/"))
        old, _, tag = before[key]
        new, _, new_tag = after[key]
        require(tag == new_tag and old == row["text"] and new == edits.get(n, old),
                f"未批准的改译、键型错误或漏收 {n}")
        texts[n] = new
    delta = table(W / "release" / RC / DELTA)
    require(len(delta) == len(edits) and {int(r["序号"]): r["候选译文"] for r in delta} == edits,
            "随包改动表不符")
    require(sha(W / "release" / OLD / BACKLOG) == sha(W / "release" / RC / BACKLOG), "暂译清单变化")
    regression({n: r["text"] for n, r in rows.items()})
    regression(texts, revised_objectives=True)
    partial_names({n: dict(r, text=texts[n]) for n, r in rows.items()})
    changed = {n for n in edits if rows[n]["module"] == "units"}
    check_context(base, changed, texts)
    source = check_data(original, OLD)
    result = check_data(payload, RC, additions=extra)
    missing = {g["key"] for g in source["source_missing"]}
    require(len(missing) == 5 and missing == {k for k in extra if k.startswith("id_objective_")}
            and all(after[g["brief"],][0] == before[g["brief"],][0] for g in source["source_missing"])
            and result["candidate_missing"] == 0, "目标短名或全称变化")

    # 用同一只读查词入口对照撤回前后。这里不模拟窗口、写存档或加载本机 Mod。
    def lookup(get, escape):
        stable = {k[0]: v[0] for k, v in before.items() if len(k) == 1}
        current = {k[0]: v[0] for k, v in after.items() if len(k) == 1}
        for n, wanted in edits.items():
            key = rows[n]["k"]
            require(get(stable, key) == rows[n]["text"] and get(current, key) == wanted,
                    f"单值键回读不符 {n}")
        for k, value in extra.items():
            require(get(current, k) == value and get(stable, k) == "ERR: " + k, "补缺或回退异常 " + k)
        require(len({escape(current[k]) for k in missing}) == 5, "编辑器双名转义冲突")
        for n, args, expected in [(9893, (5,), "最迟第 5 回合消灭单位"),
                                  (9896, (135, 108), "战俘数至少 135（当前：108）")]:
            require(get(current, rows[n]["k"], *args) == expected, f"实际格式化失败 {n}")

    require(len(experiment(check_dictionary=lookup)["checks"]) == 84, "重放基线变化")
    print("基础包双向核对通过，297 项改译、10 项受控补缺、5 个双名、2 条动态格式。实机未测。")


if __name__ == "__main__":
    run()
