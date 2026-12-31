"""离线复算 T4 战役、里程碑标题和过场字幕的文本证据。"""

import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from importlib.util import MAGIC_NUMBER
import json
import marshal
from pathlib import Path
import re
import sys
from types import CodeType, FunctionType, SimpleNamespace

HERE = Path(__file__).resolve().parent
QUALITY = HERE.parents[1]
REPORTS = QUALITY.parent
ZH = REPORTS.parent
sys.path.insert(0, str(ZH.parent / "UoC2-phase1/vendor"))
import yaml

IDS = set(range(195, 502)) | set(range(581, 788))
PRIORITY = {212, 229, 240, 251, 432}
PROTECTED = {437, 438, 439, 440}
PINS = {
    ZH / "translation_status.json": "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b",
    ZH / "working/localization/chi/strings.yml": "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    QUALITY / "t0/inventory.csv": "73043b03f6cfd158f8cbd45983b6eab37c776b8b97c15e1a7d7b238c05f48dce",
}
METHODS = {
    "保留": {"逐条复核", "规则复核"}, "沿用": {"沿用证据"}, "建议修改": {"逐条复核"},
    "待补证": {"待补证"}, "保护样本": {"保护样本"},
}
KEY_RE = re.compile(r"\bid_[A-Za-z0-9_]+\b")
NATIVE_PINS = {
    "uoc2/state/entities/card": "85786991171ed1d037cf320a57698e124414f06b150c8ef245dc5256f3ce0f8e",
    "engine/ui/custom/card_face": "1d16caf3510add86b43ad128e6f50877f0d29aa6bec8353eb7403cd0a991f184",
    "uoc2/common/deck_ctrl": "34d0dd37f907aad09ece982077ef6cf28fa336c02413ff22488bae575870089b",
    "uoc2/main_screen/cinematic": "86156307a3d75d2b4313ef62321275e6394465c0647b77391eb3672e3c7927b9",
    "tools/localization": "765d3d78bd05daaeaa5f9010dbf616543d30990a93b03e1c58e6c304dd1a4894",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def yml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def codes(code):
    yield code
    for child in code.co_consts:
        if isinstance(child, CodeType):
            yield from codes(child)


def native_codes(game, module):
    path = game / "lib" / (module + ".pyc")
    raw = path.read_bytes()
    require(raw[:4] == MAGIC_NUMBER and sha256(raw).hexdigest() == NATIVE_PINS[module],
            f"原生函数指纹或 Python 版本变化 {module}")
    return list(codes(marshal.loads(raw[16:])))


def native_evidence(game, slides, rows):
    deck = native_codes(game, "uoc2/common/deck_ctrl")
    draw = native_codes(game, "engine/ui/custom/card_face")
    code = next(c for c in deck if c.co_qualname == "DeckCtrl._create_card_window")
    require({"face_down", "face_down_free"} <= set(code.co_consts), "翻面卡构图分派变化")
    code = next(c for c in draw if c.co_qualname == "render_card_face_bg")
    require("id_card_no_recoup" in code.co_consts, "背面费用查词分派变化")
    card = native_codes(game, "uoc2/state/entities/card")
    props = [FunctionType(next(c for c in card if c.co_qualname == "CardState.<lambda>"
                             and c.co_firstlineno == line), {}) for line in (28, 29)]
    values = []
    for free in (True, False):
        sample = SimpleNamespace(_type=SimpleNamespace(cost=30, recoup=10), is_free=free, used=True, persistent=True)
        cost, recoup = (p(sample) for p in props)
        require((cost, recoup) == ((0, 0) if free else (30, 10)), "固定测试卡价变化")
        values.append(dict(is_free=free, persistent=True, used=True, cost=cost, recoup=recoup,
                           face="face_down_free" if free else "face_down",
                           cost_field="id_card_no_recoup" if recoup <= 0 else f"¢{recoup}"))

    lookup = {c.co_qualname: c for c in native_codes(game, "tools/localization")}
    renderer = next(c for c in native_codes(game, "uoc2/main_screen/cinematic")
                    if c.co_qualname == "Cinematic._load_text")
    require({"locale", "get", "text_sub"} <= set(renderer.co_names), "字幕第二行读取流程变化")
    key = rows[626]["k"]
    literal = slides[key][0]["text"]["text_sub"]
    localized = {key: rows[626]["text"]}
    app = SimpleNamespace(debug=SimpleNamespace(production=True),
                          settings=SimpleNamespace(debug=SimpleNamespace(default_to_eng=True), language="chi"))
    manager = SimpleNamespace(_lang="chi", _lang_strings=localized, _default_lang_strings={})
    for name in ("is_str_id", "is_str_id_plural"):
        setattr(manager, name, FunctionType(lookup[f"LocalizationManager.{name}"], {}))
    get = FunctionType(lookup["LocalizationManager.get"], {"app": app})
    actual = get(manager, literal)
    require(actual == literal and get(manager, key) == localized[key], "原版非查词字面量和词键对照失效")
    return {433: dict(recoup_cases=values),
            626: dict(literal_input=literal, literal_output=actual, keyed_input=key, keyed_output=localized[key])}


def inputs(game):
    for path, hash_value in PINS.items():
        require(sha256(path.read_bytes()).hexdigest() == hash_value, f"冻结输入变化 {path.name}")
    require(re.search(r'"buildid"\s+"25892462"', (game.parents[1] / "appmanifest_809230.acf").read_text("utf-8")),
            "游戏版本变化")
    all_rows = {entry["n"]: entry for entry in json.loads((ZH / "translation_status.json").read_bytes())["entries"]}
    inventory = {int(row["n"]): row for row in table(QUALITY / "t0/inventory.csv") if row["group"] == "T4"
                 and (row["module"].split("_", 1)[0] == "campaign" or row["module"] == "cinematic")}
    require(inventory.keys() == IDS, "T4 战役和字幕范围变化")
    priority = {n for n, row in inventory.items() if row["changed_153"] == "1" or row["changed_work"] == "1"}
    require(priority == PRIORITY and {n for n, row in inventory.items() if row["protected"] == "1"} == PROTECTED,
            "T0 变更或保护样本变化")
    work = yml(ZH / "working/localization/chi/strings.yml")
    english = {}
    for n in sorted(IDS):
        row = all_rows[n]
        source = row["source"]
        if source not in english:
            english[source] = yml(game / "_packages" / source)
        require(row["k"] == inventory[n]["path"] and row["text"] == work[row["k"]]
                and row["en"] == english[source][row["k"]], f"冻结词条或安装版英文变化 #{n}")
    return all_rows, inventory


def references(game, keys):
    root = game / "_packages"
    raw_refs = defaultdict(list)
    for path in sorted(root.glob("*/data/campaigns/*.usc/**/*.yml")):
        lines = path.read_text("utf-8-sig").splitlines()
        ref = path.relative_to(root).as_posix()
        campaign = path.relative_to(root).parts[3].removesuffix(".usc")
        for line_no, line in enumerate(lines, start=1):
            for key in set(KEY_RE.findall(line.split("#", 1)[0])) & keys:
                raw_refs[key].append(dict(campaign=campaign, source=f"{ref}:{line_no}", field=line.strip()))
    return raw_refs


def milestone_context(game):
    root = game / "_packages"
    result = {}
    for path in sorted(root.glob("*/data/campaigns/*.usc/main.yml")):
        data = yml(path) or {}
        for name, rec in (data.get("milestones") or {}).items():
            key = rec.get("name_brief")
            if not key:
                continue
            scenario = rec.get("scenario_name")
            main = path.parent / "scenarios" / scenario / "main.yml"
            dates = yml(main) if main.is_file() else {}
            item = dict(campaign=path.parent.stem, name=name, scenario=scenario,
                        start=str(dates["start"]) if dates.get("start") else None,
                        source=f"{path.relative_to(root).as_posix()}#{name}",
                        objective=rec.get("objective"), exclude=rec.get("do_not_take"))
            result.setdefault(key, []).append(item)
    return result


def captions(game, keys, by_key):
    root = game / "_packages"
    result = defaultdict(list)
    for path in sorted(root.glob("*/data/campaigns/*.usc/cinematics/*/cinematic_*.yml")):
        relative = path.relative_to(root)
        scene = yml(path) or {}
        sequence = scene.get("sequence", [])
        for name, element in scene.get("text_elements", {}).items():
            display = {field: element[field] for field in ("text", "text_sub") if field in element}
            matched = {key for key in display.values() if isinstance(key, str) and key in keys}
            if not matched and name != "text_hgm":
                continue
            actions = [i for i, step in enumerate(sequence) if step.get("element") == name]
            caption = dict(source=f"{relative.as_posix()}#{name}",
                           campaign=relative.parts[3].removesuffix(".usc"), text=display,
                           rows={field: by_key[key]["n"] for field, key in display.items() if key in by_key},
                           pos=element.get("pos"), align=element.get("align"),
                           sequence=[dict(index=i, step=sequence[i]) for i in actions])
            for key in matched:
                result[key].append(caption)
            if name == "text_hgm" and display.get("text") == "id_army_group_center":
                central = "id_51_divisions_1920_tanks_910_aircraft"
                require(isinstance(display.get("text_sub"), str) and display["text_sub"].startswith("51 divisions"),
                        "中央集团军群副行已变化")
                result[central].append(dict(caption, literal_english=True))
    return result


def t3_overlaps(rows):
    changes = {}
    for name in ("proposals.csv", "linked.csv"):
        for rec in table(QUALITY / "t3" / name):
            n = int(rec["n"])
            term = rows[n]["en"].strip()
            if len(term) >= 4 and len(rec["before"].strip()) >= 2:
                changes[n] = (re.compile(r"(?<!\w)" + re.escape(term) + r"(?!\w)", re.IGNORECASE), rec, name)
    return changes


def evidence(game, rows, inventory):
    by_key = {row["k"]: row for row in rows.values()}
    keys = {rows[n]["k"] for n in inventory}
    refs = references(game, keys)
    slides = captions(game, keys, by_key)
    milestones = milestone_context(game)
    native = native_evidence(game, slides, rows)
    links = t3_overlaps(rows)
    bindings = defaultdict(list)
    for bind in table(REPORTS / "layout-e1/bindings.csv"):
        if bind["key"] in keys and bind["confidence"] == "确认":
            bindings[bind["key"]].append({k: bind[k] for k in ("control", "source", "condition")})
    for n in sorted(inventory):
        row = rows[n]
        key, en, zh = (row[field] for field in ("k", "en", "text"))
        candidates = []
        for hit, (pattern, entry, file) in links.items():
            by_english = bool(pattern.search(en))
            token = entry["before"].strip()
            by_chinese = len(token) >= 3 and "\n" not in token and token in zh
            if by_english or by_chinese:
                candidates.append(dict(n=hit, file=file, before=entry["before"], text=entry["text"],
                                       by_english=by_english, by_chinese=by_chinese))
        yield dict(n=n, k=key, en=en, text=zh, module=row["module"], source=f"{row['source']}:{row['line']}",
                   priority=n in PRIORITY, protected=n in PROTECTED, refs=refs[key], slides=slides[key],
                   controls=bindings[key], milestones=milestones.get(key, []), candidates=candidates,
                   native=native.get(n))


def check_history(path, scope, expected=None):
    answers = jsonl(path)
    ns = [item["n"] for item in answers]
    require(len(ns) == len(set(ns)) and set(ns) <= IDS, f"{path.name} 编号越界或重复")
    if expected is not None:
        require(set(ns) == expected, f"{path.name} 范围变化")
    for item in answers:
        n, decision = item["n"], item["decision"]
        keys = {"n", "decision", "method", "note", "evidence"}
        require(item["method"] in METHODS.get(decision, ()), f"方法与判断不符 #{n}")
        require((decision == "保护样本") == (n in PROTECTED), f"保护样本变化 #{n}")
        require(item["note"].strip() and scope[n]["source"] in item["evidence"], f"缺判断或原文出处 #{n}")
        if decision == "建议修改":
            keys.update(("text", "priority"))
            old, new = scope[n]["text"], item["text"]
            require(new.strip() and new != old and item["priority"] in {"P1", "P2", "P3"}, n)
            require(new.count("{}") == old.count("{}") and new.count("\n") == old.count("\n"), f"参数或换行变化 #{n}")
        require(set(item) == keys, f"字段错误 #{n}")
    return answers


def campaign_order(scope, campaign):
    intro, milestones, episode, other = [], [], [], []
    for item in scope.values():
        n = item["n"]
        for hit in item["refs"]:
            if hit["campaign"] == campaign and "cinematics/" not in hit["source"]:
                if "/locale.yml:" in hit["source"] and "/scenarios/" not in hit["source"]:
                    intro.append((n, hit["source"]))
                elif not item["milestones"]:
                    other.append((n, hit["source"]))
        milestones.extend((m["start"] or "", n, m["source"])
                          for m in item["milestones"] if m["campaign"] == campaign)
        for slide in item["slides"]:
            if slide["campaign"] == campaign:
                file = slide["source"].partition("#")[0]
                step = next(iter(slide["sequence"]), {}).get("index", -1)
                episode.append((file, step, n, slide["source"]))
    require(intro or milestones or episode or other, f"找不到战役 {campaign}")
    for n, path in sorted(intro):
        yield "战役介绍", n, path
    for _, n, path in sorted(milestones):
        yield "里程碑", n, path
    for _, _, n, path in sorted(episode):
        yield "过场", n, path
    for n, path in sorted(other):
        yield "其他实配", n, path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--record", action="store_true")
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--complete", action="store_true")
    group.add_argument("--ids", nargs="+", type=int)
    group.add_argument("--campaign", help="按战役整理介绍、里程碑及过场，例如 balaton")
    args = parser.parse_args()
    rows, inventory = inputs(args.game.resolve())
    scope = {item["n"]: item for item in evidence(args.game.resolve(), rows, inventory)}
    if args.ids:
        for n in args.ids:
            print(json.dumps(scope[n], ensure_ascii=False))
        return
    if args.campaign:
        for section, n, source in campaign_order(scope, args.campaign):
            print(section, n, source, json.dumps(scope[n]["text"], ensure_ascii=False), sep="\t")
        return
    path = HERE / "evidence.jsonl"
    data = "".join(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n"
                   for entry in scope.values()).encode("utf-8")
    if args.record:
        path.write_bytes(data)
    require(path.read_bytes() == data, "T4 战役和字幕证据发生变化")
    print(f"证据 {len(scope)} 条逐字节一致")
    if args.pilot or args.complete:
        pilot = check_history(HERE / "pilot.jsonl", scope)
        require(len(pilot) <= 30 and (PRIORITY | PROTECTED) <= {r["n"] for r in pilot}, "试审范围变化")
    if args.complete:
        findings = check_history(HERE / "findings.jsonl", scope, IDS)
        print(dict(Counter(entry["decision"] for entry in findings)))
        print(dict(Counter(entry["method"] for entry in findings)))


if __name__ == "__main__":
    main()
