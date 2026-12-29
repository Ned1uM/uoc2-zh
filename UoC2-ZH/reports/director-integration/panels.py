"""Build 25892462。只读比较精校 v1.5.3 与工作词典，不安装增强或固定英文原型。"""
import argparse
from collections import Counter, defaultdict
import csv
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "layout-e1/phase3"))
from p3_shared import open_env, BASE, STUDY, SCALES, pinned, require, sha, yaml
from p2_shared import engine_get
from e1_inputs import PINS
import p3_panels as panel
import p3_direct as direct
from panels_shared import compare_bonus, sudan

PROFILES = ("base", "enhanced")
LITERAL = "Rout Army Group North"
TARGETS_SHA = "d50bde7527f8758b87d476c410f0ecc42fed911449d7169175645849627ea3df"
RELATED = {5860, 5949, 7202, 7220, 7222, 7298, 7382, 7387, 9890, 9892, 9926, 9929}


class Working:
    """在固定 E1 环境中只切换简中查词输入，不覆盖原版本或重写版本校验。"""
    def __init__(self, env, raw):
        self.original = env
        new = yaml.load(raw, Loader=yaml.CSafeLoader)
        old = env.values["text"]
        self.changed = {k for k in old if k in new and old[k] != new[k]}
        require(old.keys() <= new.keys() and len(self.changed) == 232
                and new.keys() - old.keys() == {"id_portugese_brief"}, "工作词典范围变化")
        self.values = env.values | {"text": new}
        self.lookup = engine_get()(new, "chi")

    def __getattr__(self, name):
        return getattr(self.original, name)

    def tr(self, key, profile, *args):
        if profile in PROFILES:
            return self.lookup(key, *args) if key in self.values["text"] else None
        return self.original.tr(key, profile, *args)


def header_cases(env):
    links = defaultdict(dict)
    for r in env.bindings:
        if r["confidence"] == "确认" and not r["condition"].startswith("嵌入"):
            links[r["control"]].setdefault(r["key"], r["source"])
    yield from direct.headers(env, links)


def targets(env):
    # 只读原型整句清单，禁止把原型字体套到正式增强结果上。
    raw = pinned(STUDY / "fixed-english/targets.csv", TARGETS_SHA)
    rows = list(csv.DictReader(StringIO(raw.decode("utf-8-sig"))))
    keys = {r["n"]: r["key"] for r in env.rows.values() if r["n"]}
    table = {keys[r["id"]] if r["id"] else LITERAL: r["source"] for r in rows}
    require(len(rows) == len(table) == 25 and table[LITERAL] == LITERAL, "UI-09 整句清单漂移")
    return table


def gap(m):
    return m["limit"] - m["used"]


def risk(m):
    return gap(m) < 0 or m.get("clipped", False)


class Checks:
    def __init__(self, env, scale, table):
        self.env, self.scale, self.table = env, scale, table
        self.pairs, self.changes, self.words = set(), [], set()
        self.ui09, self.samples = {}, Counter()
        self.count = {profile: defaultdict(Counter) for profile in PROFILES}

    def add(self, key, cid, state, metrics, origin, **kw):
        if key != LITERAL:
            self.pairs.add((key, cid))
        for profile in PROFILES:
            self.compare("literal" if key == LITERAL else "panel", profile, key, cid, state,
                         metrics[profile, "stable"], metrics[profile, "working"], origin,
                         kw.get("evidence") or origin["evidence"], kw.get("objective_key", ""))

    def compare(self, group, profile, key, cid, state, a, b, origin, evidence, objective_key=""):
        check = self.count[profile][group]
        check["checks"] += 1
        check["before_over"] += int(risk(a))
        check["after_over"] += int(risk(b))
        check["new_over"] += int(risk(b) and not risk(a))
        check["worse"] += int(risk(b) and risk(a) and gap(b) < gap(a))
        if cid == panel.SCORE and a["text"].startswith(("Destroy ", "Keep ")):
            require(key in self.table, "出现清单外的固定英文 " + key)
        is_fixed = key in self.table and (cid == panel.SCORE or key == LITERAL)
        if is_fixed:
            require(a == b and b["text"] == self.table[key], "UI-09 整句或同排发生变化 " + key)
        if a == b and not is_fixed:
            return
        if a != b:
            require(key in self.env.changed or objective_key in self.env.changed, "无关行变化 " + key)
            check["different"] += 1
            self.words.add(int(self.env.rows[key if key in self.env.changed else objective_key]["n"]))
        strike = origin.get("strike", False)
        sample = dict(scale=self.scale, profile=profile, control=cid,
                      n=self.env.rows.get(key, {}).get("n", ""), key=key, objective_key=objective_key,
                      scene=origin.get("scene", ""), source=origin["source"], state=state, evidence=evidence,
                      model=origin.get("model", ""), faction=origin.get("faction", ""),
                      level=origin.get("level", ""), rank=origin.get("rank", ""),
                      turn=origin.get("turn", ""), strike=int(strike), before=a["text"], after=b["text"],
                      prior_name=a.get("name", ""), current_name=b.get("name", ""),
                      side=b.get("side", ""), side_px=b.get("side_px", ""),
                      value=b.get("value", ""), value_px=b.get("value_px", ""),
                      rail=b.get("rail", ""), old_width=a["used"], width=b["used"],
                      old_limit=a["limit"], limit=b["limit"], old_gap=gap(a), gap=gap(b),
                      old_lines=" / ".join(a.get("lines", [])), lines=" / ".join(b.get("lines", [])),
                      old_risk=int(risk(a)), risk=int(risk(b)))
        if is_fixed:
            # 记录每个整句在普通与划线下最紧的完整行，不把最宽字段跨场景相加。
            code = profile, key, cid, strike
            self.samples[code] += 1
            if code not in self.ui09 or self.ui09[code]["gap"] > gap(b):
                self.ui09[code] = sample
        else:
            self.changes.append(sample)

    def finish(self):
        expected = {(profile, key, panel.SCORE, strike)
                    for profile in PROFILES for key in self.table for strike in (True, False)}
        expected.update((profile, LITERAL, panel.BONUS, strike)
                        for profile in PROFILES for strike in (True, False))
        require(set(self.ui09) == expected, "固定英文入口、整句或划线状态不全")
        require(self.words == RELATED, f"面板实际改动范围变化 {self.words ^ RELATED}")
        for code, r in self.ui09.items():
            r["represented"] = self.samples[code]
        return dict(coverage=self.count, affected=sorted(self.words),
                    fixed_checks=self.samples.total(), fixed_groups=len(self.ui09))


def replay(env, working, scale, data, events, table, literals, panels, headers):
    out = Checks(working, scale, table)
    _, pairs, rates, totals = panels
    runs = {(profile, version): panel.Runs(obj, data, scale, profile)
            for profile in PROFILES for version, obj in (("stable", env), ("working", working))}
    try:
        panel._objectives(out, events, runs, {k: dict(samples=0, score_min={}, objective_min={})
                                              for k in literals})
        panel._labels(out, events, runs)
        panel._results(out, runs)
        panel._totals(out, runs, rates, totals)
        require(out.pairs == pairs and set(literals) == {LITERAL}, "面板键与控件覆盖变化")
        for (key, event), example in events.items():
            if key != LITERAL:
                continue
            require(not event.primary, "库尔兰入口变化")
            pair = {id_: run.objective(key, event) for id_, run in runs.items()}
            for i, cid in enumerate((panel.BONUS, panel.SCORE)):
                out.add(key, cid, event.status, {k: v[i] for k, v in pair.items()},
                        panel._origin(example, event))
        layout = {}
        for profile in PROFILES:
            layout[profile] = runs[profile, "stable"].summary()
            require(layout[profile] == runs[profile, "working"].summary(), "同行图标栏或绘制次数变化")
        for old, new in headers[scale]:
            for profile in PROFILES:
                out.compare("header", profile, old["key"], old["control"], old["state"],
                            old["metrics"][profile], new["metrics"][profile], old, old["evidence"])
        return out, out.finish() | dict(layout=layout)
    finally:
        for run in runs.values():
            run.close()


def sharing(env, working, data):
    """另取 D2 历史 337 表口径，与部署时真正使用的司令部详情名和将领名交叉。"""
    paths = sys.path[:]
    sys.path.insert(0, str(STUDY / "d3"))
    try:
        import d3_roster
    finally:
        sys.path[:] = paths
    roster, _ = d3_roster.collect(env.game, BASE)
    deployed = [r for r in roster if r["kind"] != "catalogue"]
    titles = {r["name"] for r in deployed}
    require(len(deployed) == 2028 and len(titles) == 288, "D3 标题范围变化")
    brief = []
    for r in deployed:
        for label in ("name", "general", "super_brief"):
            key = r[label + "_key"]
            if key:
                require(r[label] == data.d2.locale_get(working.values["text"], key),
                        "D3 详情或选择器文字变化 " + key)
        if r["brief_key"] in working.changed:
            brief.append(dict(key=r["brief_key"], source=r["source"], scene=r["scene"],
                              variant=r["variant"], old=r["brief"], new=working.tr(r["brief_key"], "enhanced"),
                              title=r["name"], title_key=r["name_key"], selector=r["super_brief"],
                              persistent=r["persistent"], on_map=r["on_map"]))
    names = []
    for obj in (env, working):
        bonus = [r for r in data.d2.cases(env.game, obj.values["text"]) if r["panel"] == "bonus"]
        cases = {(r["name"], r["strike"]) for r in bonus}
        corpus = {n for n, _ in cases}
        require(len(bonus) == 9203 and cases == {(n, strike) for n in corpus for strike in (False, True)},
                "额外目标状态范围变化")
        names.append(corpus)
    old, new = names
    require(len(old) == 855 and (old & titles) == (new & titles), "共享同名集合变化")
    return dict(sudan_controls=sudan(env, working, brief), bonus_masks=compare_bonus(env, old, new),
        deployment=len(deployed), hq_titles=len(titles), hq_general_names=len(
        {r["general"] for r in deployed if r["general"]}), hq_brief_rows=brief,
        changed_hq_details=0, bonus_before=len(old), bonus_after=len(new), shared_titles=sorted(new & titles),
        bonus_removed=sorted(old-new), bonus_added=sorted(new-old),
        bonus_added_with_hq_fragment=sorted(n for n in new-old if any(t in n or n in t for t in titles)))


def encode_csv(rows):
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return stream.getvalue().encode("utf-8-sig")


def run(raw):
    changes, fixed = [], []
    report = dict(build=25892462, stable="v1.5.3", enhanced="v1.1.0",
                  working_sha256=sha(raw), stable_sha256=PINS["yaml"], enhanced_zip_sha256=PINS["enhanced"],
                  ui09_targets_sha256=TARGETS_SHA, prototype_loaded=False, live_game_tested=False, scales={})
    with open_env() as env:
        work = Working(env, raw)
        table = targets(env)
        data, stats = panel.inputs(env), {}
        events = panel._rows(env, data, stats)
        panels = panel._inputs(env)
        report["scenarios"] = stats
        report["sharing"] = sharing(env, work, data)
        headers = defaultdict(list)
        for old, new in zip(header_cases(env), header_cases(work), strict=True):
            require(old.keys() == new.keys() and all(old[k] == new[k] for k in old if k != "metrics"),
                    "页眉键或绘制条件未对齐")
            headers[old["scale"]].append((old, new))
        for scale in SCALES:
            out, summary = replay(env, work, scale, data, events, table, stats["literals"], panels, headers)
            report["scales"][scale] = summary
            changes.extend(out.changes)
            fixed.extend(out.ui09.values())
    require(sum(s["coverage"]["enhanced"]["panel"]["checks"] for s in report["scales"].values())
            == 235206, "E1-3 面板条件数发生变化")
    files = {"panels.csv": encode_csv(changes), "panels-ui09.csv": encode_csv(fixed)}
    report["files_sha256"] = {n: sha(b) for n, b in files.items()}
    files["panels.json"] = (json.dumps(report, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dictionary", type=Path, required=True)
    parser.add_argument("--record", action="store_true", help="更新本目录的面板 CSV 和 JSON")
    args = parser.parse_args()
    files = run(args.dictionary.read_bytes())
    for name, data in files.items():
        path = HERE / name
        if args.record:
            path.write_bytes(data)
        require(path.read_bytes() == data, "回归复算不一致 " + name)
        print(name, sha(data))


if __name__ == "__main__":
    main()
