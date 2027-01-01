"""复算原版短键引用、目标模板缺省值与警卫单位的实参。"""

import argparse
from collections import Counter, defaultdict
import dis
import json
from pathlib import Path
import re
from types import FunctionType, SimpleNamespace as NS

from audit_actions import QUALITY, need, read_csv, snapshot, yaml
from replay_min3 import GAME, code


def literals(game, pending):
    keys = {row["k"].partition("/")[0]: row["n"] for row in pending}
    refs = defaultdict(list)
    for part in ("uoc2", "engine", "tools"):
        for file in sorted((game / "lib" / part).rglob("*.pyc")):
            for name, method in code(game, file.relative_to(game / "lib")).items():
                if not keys.keys() & {item for item in method.co_consts if isinstance(item, str)}:
                    continue
                for item in dis.get_instructions(method):
                    if item.opname == "LOAD_CONST" and isinstance(item.argval, str) and item.argval in keys:
                        refs[item.argval].append(
                            [file.relative_to(game).as_posix(), item.positions.lineno, name]
                        )
    for file in sorted((game / "_packages").glob("*/config/**/*.yml")):
        for line, text in enumerate(file.read_text(encoding="utf8").splitlines(), 1):
            for key in re.findall(r"\bid_[A-Za-z_0-9]+\b", text.split("#", 1)[0]):
                if key in keys:
                    refs[key].append([file.relative_to(game).as_posix(), line, "配置"])
    return {int(keys[key]): value for key, value in sorted(refs.items(), key=lambda item: int(keys[item[0]]))}


def objectives(game):
    counts = Counter()
    search = game / "_packages"
    for file in search.glob("*/data/*/*.usc/scenarios/**/objectives.yml"):
        for item in yaml.load(file.read_bytes(), Loader=yaml.CSafeLoader) or []:
            model = item["model"]
            counts["stock_entries"] += 1
            if model["type"] == "loss_max_spec":
                counts["loss_max_spec"] += 1
            if model["type"] == "take_hold":
                counts["take_hold"] += 1
                for field in ("hold", "turns"):
                    if model.get(field) == 0:
                        counts[field + "_zero"] += 1
    need(not any(counts[name] for name in ("loss_max_spec", "hold_zero")), "本次未命中的目标型分支已有配置")
    return dict(counts)


def security(game, decision_text):
    rows, _ = snapshot()
    translations = {rows[n]["k"]: rows[n]["text"] for n in (5011, 5012)}
    translations["id_german_name_brief"] = "德国"
    config = game / "_packages/base/data/scenarios/wacht_am_rhein.usc/scenarios/wacht_am_rhein/hqs.yml"
    hq, = (row for row in yaml.load(config.read_bytes(), Loader=yaml.CSafeLoader) if row["id"] == 2)
    action, = (row for row in hq["branches"]["force_pool"] if row["action"] == "security_unit")
    inf, = (row for row in hq["force_pool"] if row.get("equipment") == "infantry" and row.get("delay") == 0)
    need(
        hq["branch_levels"]["force_pool"]["level"] >= action["level"]
        and inf["nationality"] == "german" and inf["quantity"] >= 2,
        "关卡初始兵力配置变化",
    )
    trace = []
    controller = code(game, "uoc2/game_world/ctrl.pyc")["GameWorldCtrl.slot_security_unit_sheet__phasing"]

    def run(vocabulary):
        calls = []
        def lookup(key, *args):
            calls.append([key, *args])
            return vocabulary[key].format(*args)

        captured = {}
        proxy = NS(get_security_unit_next_number=lambda _: 1, get_security_unit_tmp=lambda *args: args)
        ui = NS(game_proxy=proxy, _show_sheets=lambda **kwargs: captured.update(kwargs))
        app = NS(locale=NS(get=lookup))
        FunctionType(controller, {"app": app})(ui, 2, "german", 2)
        need(calls[-2:] == [["id_security_unit_name_brief", 1, "德国"],
                           ["id_security_unit_name_full", 1, "德国"]], "警卫单位命名参数变化")
        return {"lookups": calls, "unit_sheet_args": captured["unit"]}

    trace.append(run(translations))
    if decision_text:
        trace.append(run(translations | {"id_security_unit_name_full": decision_text}))
    return trace


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--game", type=Path, default=GAME)
    cli.add_argument("--references", action="store_true")
    args = cli.parse_args()
    game = args.game.resolve()
    need(re.search(r'"buildid"\s+"25892462"', (game.parents[1] / "appmanifest_809230.acf").read_text("utf8")),
         "原版 Build 变化")
    pending = [
        row for row in read_csv(QUALITY / "t1/decisions.csv")
        if row["decision"] == "待补证" and row["followup"] != "T4 叙事连读"
    ]
    need(len(pending) == 138, "T1 待补证范围变化")
    refs = literals(game, pending)
    need(5012 in refs and 5014 not in refs and 9862 in refs and 10110 not in refs, "待补证代表键的字面入口变化")
    output = {
        "pending_input": len(pending), "literal_matches": len(refs),
        "objective_counts": objectives(game),
        "security": security(game, "第{}{}警卫分遣队"),
    }
    if args.references:
        output["literal_sources"] = refs
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
