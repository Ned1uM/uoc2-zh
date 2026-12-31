"""T0. Index the reviewed working tree without touching its active translation queue."""
import argparse
import csv
from collections import Counter, defaultdict
from hashlib import sha256
from io import StringIO
import json
import os
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parent
ZH = REPORTS.parent
STAGE = HERE / "t0"
def protect_review_files(event, args):
    """Catch accidental writes from imports, including legacy import-time generators."""
    if event == "open":
        path, mode, flags = args
        if not ((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)):
            return
        paths = (path,)
    elif event in ("os.remove", "os.rename"):
        paths = args[:2] if event == "os.rename" else args[:1]
    else:
        return
    for name in paths:
        if isinstance(name, (str, bytes, os.PathLike)):
            p = Path(os.fsdecode(name)).resolve()
            if p.is_relative_to(ZH) and not p.is_relative_to(HERE):
                raise PermissionError(f"文本复核工具不能改写报告目录以外的项目输入 {p}")


if __name__ == "__main__" or (sys.argv[0] and Path(sys.argv[0]).resolve().is_relative_to(HERE)):
    sys.addaudithook(protect_review_files)
sys.path.insert(0, str(ZH / "tools"))
from build_candidate import baseline
from delta import parse, scan
from merge import controls, parts
from prepare import read, sha
from project_status import require
from review_cycle import snapshot
from supplements import reviewed_supplements, check_stock_keys, check_dictionary_keys

BUILD = 25892462
BASE = "3aaed7a4ff7a713725b010119a7f6c635f4c6669"
WORK = ZH / "working/localization/chi/strings.yml"
STATUS = ZH / "translation_status.json"
E1 = REPORTS / "layout-e1"
PINS = {
    STATUS: "220c017188febe35d6f808bc02daddae83289f295683307eb6698142f965643b",
    WORK: "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    E1/"sha256.json": "7cd6257533efb9f5729dd94a59e566735e8e971eaecef0fcefc21f8736207299",
    E1/"phase2/sha256.json": "8ec3f32ffcdf1ec3faea475fce9ad690cf04f0d7b512bfa00ec786783d95d8ed",
    E1/"phase3/sha256.json": "088e9b2bdc0dbb90796bdd58e82a771f5c39b825fd111821a0307600d0a594f4",
}
GROUPS = {
    "T1": "tooltips tutorial ui cards reminders menus in_world achievements".split(),
    "T2": "units hqs entities".split(),
    "T3": "cities objectives scenario_data".split(),
    "T4": "army_text campaign scenarios cinematic".split(),
}
SIZES = {"T1": (2905,101), "T2": (8664,325), "T3": (3990,18), "T4": (1246,85)}
PENDING = {117,8344,8345}


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def sheet(rows, quoting=csv.QUOTE_MINIMAL):
    out = StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=list(rows[0]), quoting=quoting, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue().encode("utf-8-sig")


def js(doc):
    return (json.dumps(doc, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()


def outputs(folder, files, record):
    if record:
        folder.mkdir(exist_ok=True, parents=True)
    for name, blob in files.items():
        path = folder / name
        if record:
            path.write_bytes(blob)
        require(path.read_bytes() == blob, f"证据不同 {name}")
        print(name, len(blob), sha256(blob).hexdigest())


def area(module):
    results = [g for g, names in GROUPS.items()
               if any(module == m or module.startswith(m+"_") for m in names)]
    require(len(results) == 1, ("未唯一归组", module))
    return results[0]


def topic(row):
    if row["en"] is None:
        return "中文独有"
    return area(row["module"])


def owner(n, module):
    if n in (8344, 8345):
        return "experience"
    if module in ("ui", "menus", "in_world", "reminders"):
        return "interface"
    return module


def prior(n):
    if not n:
        return "supplements"
    if n > 16805:
        return "recheck-152/font.md"
    if 7398 <= n <= 10363:
        return "recheck-152/exec.md"
    if n >= 10364:
        return "recheck-152/units.md"
    if 788 <= n <= 2759 or 4158 <= n <= 4981 or 5361 <= n <= 6818:
        return "recheck-152/font.md"
    return "recheck-152/lead.md"


def check_inputs():
    pins = PINS.copy()
    for item in list(pins):
        require(sha(item) == pins[item], "输入有变化 "+item.name)
        if item.name == "sha256.json":
            for name, marker in read(item).items():
                path = item.parent / name
                require(sha(path) == marker, "E1 快照漂移 "+name)
                pins[path] = marker
    for file in ["lead", "font", "units", "exec", "runtime", "README"]:
        path = REPORTS / f"recheck-152/{file}.md"
        pins[path] = sha(path)
    for path in [*sorted((ZH/"reviews").glob("*.jsonl")), REPORTS/"localization-trace/离线证据.json",
                 REPORTS/"director-integration/approved.csv", REPORTS/"director-integration/portugal.json",
                 REPORTS/"recheck-152/changes.csv", REPORTS/"v1.5.3-military.csv", REPORTS/"screening.csv",
                 REPORTS/"director-integration/supplements.csv", REPORTS/"recheck-152/supplements.csv"]:
        pins[path] = sha(path)
    return {path.relative_to(ZH).as_posix(): value for path, value in pins.items()}


def tag(r, priority, flags, bound, repeated):
    """Triage only. No pass is inferred from an unchanged string or a matched pattern."""
    extra = []
    m, en = r.get("module"), r.get("en") or ""
    if priority:
        extra.append(priority)
    if flags:
        extra.append("筛查线索")
    if not bound:
        extra.append("控件待核")
    if repeated:
        extra.append("依据复用待查")
    if r.get("batch") == "A00" and r["en"] is not None:
        extra.append("确认样本")
    if re.search(r"\b(?:no|not|only|unless|cannot|before|after|at least|less than|more than|each|per|until)\b", en, re.I):
        extra.append("条件词")
    if parts(en):
        extra.append("传参")
    if re.search(r"\d", en):
        extra.append("数字")
    semantic = m in {"tooltips","tutorial","objectives","army_text"} or (m or "").startswith("scenarios")
    if priority or semantic or "条件词" in extra or "传参" in extra or (m != "units" and "数字" in extra):
        level = "A"
    elif extra or m in {"cities","entities","hqs","campaign","cinematic"}:
        level = "B"
    elif m in {"units","scenario_data"} or len(en) <= 22:
        level = "C"
    else:
        level = "D"
    return level, "、".join(extra)


def inventory():
    pins = check_inputs()
    source = scan()
    status = read(STATUS)
    records, count, added = snapshot()
    require(count == 16805 and not added and list(records.values()) == status["entries"],
            "复核快照或队列变化")
    oldinfo, old = baseline("v1.5.2", BUILD)
    info, official_release = baseline("v1.5.3", BUILD)
    working = parse(WORK.read_bytes(), "working")
    extras = reviewed_supplements(BUILD, status["supplements_sha256"])
    check_stock_keys(source, extras)
    check_dictionary_keys(working, source["chi"], extras)
    require(old.keys() == source["chi"].keys() and len(extras) == 11, "旧词典与原生键集不同")
    require(set(working)-set(official_release) == {("id_portugese_brief",)}, "新增键变化")
    require(len(working) == 16852 and len({k[0] for k in working}) == 16797, "词典规模")
    meta = {r["k"]:r for r in records.values()}
    require(len(meta) == len(old), "编号或键重复")
    release_edits = {int(x["序号"]) for name in ("recheck-152/changes.csv", "v1.5.3-military.csv")
                     for x in table(REPORTS/name)}
    latest = {int(x["序号"]) for x in table(REPORTS/"director-integration/approved.csv")}
    require(len(release_edits) == 297 and len(latest) == 233 and release_edits & latest == {10031},
            "两批变更未对齐")
    changes = release_edits | latest
    held = {r["n"] for r in records.values() if r["review_note"].startswith("暂译，待考。")}
    require(len(held) == 22 and not (held & changes or held & PENDING or PENDING & changes), "入口重复")
    require(len(changes) == 529, "净变更不符")
    notes = Counter(r["review_note"] for r in records.values())
    screen = {int(r["序号"]):r["线索"] for r in table(REPORTS/"screening.csv")}
    branches = table(E1/"branches.csv")
    for r in branches:
        r["text"] = r["text"].replace("\\n","\n")
    index = {r["path"]:r for r in table(E1/"phase3/branches.csv")}
    loc = {r["key"]+("/"+r["branch"] if r["branch"] else ""):r for r in branches}
    require(len(loc) == len(branches) == len(index) == 16851 and index.keys() == loc.keys(),
            "E1 未一一匹配")
    stats = defaultdict(Counter)
    result, focus, first = [], [], []
    for key, (value, line, typ) in working.items():
        path = "/".join(key)
        extra = key[0] in extras
        r = meta.get(path, {})
        n = r.get("n")
        group = "独立补缺" if extra else topic(r)
        where, drawing = loc.get(path), index.get(path)
        if not extra:
            require(r["text"] == value and r["en"] == source["eng"].get(key, [None])[0]
                    and r["zh"] == source["chi"][key][0] and typ == source["chi"][key][-1], path)
            require((old[key][0] != official_release[key][0]) == (n in release_edits)
                    and (official_release[key][0] != value) == (n in latest)
                    and (old[key][0] != value) == (n in changes), ("变动", path))
            if r["en"] is not None:
                en = r["en"]
                require(parts(en) == parts(value) and controls(en) == controls(value) and
                        (en.count("\n"), en.endswith("\n")) == (value.count("\n"), value.endswith("\n")),
                        ("格式", path))
            else:
                require(value == working[key[0],"default"][0], ("中文复数", path))
        if where:
            require(where["text"] == official_release[key][0] and where["n"] == (str(n) if n else "")
                    and drawing["n"] == where["n"], ("E1 基线", path))
        else:
            require(path == "id_portugese_brief" and read(REPORTS/"director-integration/portugal.json")
                    ["dictionary_sha256"] == PINS[WORK], path)
        priority = ("补缺" if extra else "变更" if n in changes else "暂译" if n in held
                    else "待补证" if n in PENDING else "")
        bound = int(where["confirmed"]) if where else None
        flags = screen.get(n,"")
        repeated = bool(n and (not r["review_note"] or notes[r["review_note"]] > 1))
        level, reasons = tag(r, priority, flags, bound, repeated)
        item = dict(n=n or "", path=path, module=r.get("module") or group, group=group,
                    owner=owner(n,r["module"]) if group=="T1" else "", level=level, focus=priority,
                    changed_153=int(n in release_edits), changed_work=int(n in latest or not where),
                    protected=int(bool(n and r["batch"] == "A00" and r["en"] is not None)),
                    history=r.get("review","单独补缺"), prior=prior(n), screening=flags, reasons=reasons,
                    e1_confirmed=bound if where else "", e1_basis_150=drawing["basis150"] if drawing else "葡萄牙重组回放",
                    e1_same_text=int(bool(where and where["text"] == value)),
                    working_line=line)
        result.append(item)
        stats[group]["total"] += 1
        stats[group][level] += 1
        stats[group]["changed"] += n in changes
        stats[group]["protected"] += item["protected"]
        stats[group]["without_confirmed_e1"] += bound == 0
        if priority:
            stats[group]["priority"] += 1
            focus.append(item | dict(text=value, previous=old[key][0] if not extra else ""))
        if group == "T1":
            first.append(dict(n=n, k=path, en=r["en"], zh=r["zh"], text=value, owner=item["owner"]))
    for g, (volume, delta) in SIZES.items():
        require((stats[g]["total"], stats[g]["changed"]) == (volume, delta), g)
    require(len(focus) == 565 and sum(r["protected"] for r in result) == 50, "核对数")
    require(sum(r["e1_confirmed"]==0 for r in result)==1132 and
            sum(r["e1_confirmed"]==0 and r["focus"]=="变更" for r in result)==40,"入口覆盖变化")
    require(len(first)==len({r["n"] for r in first})==2905,"T1 输入")
    t1 = b"".join((json.dumps(r, ensure_ascii=False, separators=(",",":"))+"\n").encode()
                  for r in sorted(first, key=lambda x:x["n"]))
    files = {"inventory.csv":sheet(result), "priority.csv":sheet(focus, csv.QUOTE_ALL), "t1.input.jsonl":t1}
    detail = dict(baseline=BASE, build=BUILD, inputs=pins, source_152=oldinfo["yaml_sha256"],
                  source_153=info["yaml_sha256"], total=len(result), top_keys=len({k[0] for k in working}),
                  priorities=Counter(r["focus"] for r in focus), groups=stats,
                  t1=Counter(r["owner"] for r in first), held=sorted(held), pending=sorted(PENDING),
                  evidence={k:sha256(v).hexdigest() for k,v in files.items()}, semantic_reviewed_by_this_script=0)
    print(dict(stats))
    return files | {"summary.json":js(detail)}


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args = parser.parse_args()
    outputs(STAGE,inventory(),args.record)
