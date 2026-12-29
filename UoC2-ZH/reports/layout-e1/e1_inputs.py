"""Build-bound input checks. Never read the user's package, profile or saved-game folders."""
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TRACE = HERE.parent / "localization-trace"
ZH = HERE.parents[1]
LOCAL = REPO.parent / "uoc2-zh-dynamic-font-feasibility"
RESEARCH = Path(os.environ.get("UOC2_RESEARCH", LOCAL)).resolve()
STUDY = RESEARCH / "UoC2-ZH/reports/dynamic-font-feasibility"
BASE = ZH / "release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
STABLE = RESEARCH / "UoC2-ZH/release/enhanced-v1.1.0"
sys.path[:0] = [str(REPO / "UoC2-phase1/vendor"), str(TRACE)]
import probe
import dynamic_refs
import yaml

GAME = probe.GAME.resolve()
PINS = {
    "base_manifest": "2073456f4e5f09a5797512f541ddea06d4d5b2033f30da06a0de0f808b74b06d",
    "base": "11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217",
    "yaml": "01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e",
    "enhanced_manifest": "e44fe4e83065b420486a01140689403130728b2cd3e3db5b3d4cdebd61d9f2ee",
    "enhanced": "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90",
    "index": "623c0487fec7c04ef6e0f5fe17955461894f1b8e2e2fc643870ac19477959875",
    "evidence": "0ed7c262c905435aec0568c435ad6b6f1174722f29434a94efeccd4f6dcbd50e",
    "comparison": "5925637322c4533538379f8f15950e1d4df004aa9eee8825bd244ca96112f318",
    "supplements": "b538cbcb713794b18baed509e17b96e69e53fcd7a22d3916507d872d3e0d24ef",
}
RESEARCH_PINS = {
    "d3/d3_roster.py": "a57cd8e5eab3bcb6f51c189937e77c1d8cd7d2e4ab3275c1b0bc52ff16da53e3",
    "d2/d2_cases.py": "a3572bfe2ccfa0de27aaf532239ece75eecd0caf1b83cb77bccbf78b1f31a343",
    "d2/d2_inventory.py": "f1eeb2680ec721709256c94077371920eb3b28daefa911d5af2b49f1b7f3e341",
    "d3/a3/render.json": "b745b7ccfa6dcb3368145fc5ef6c1b2a36ba477e6d6f4f238a4812619edb3a2d",
    "d3/a3/cold-load.json": "f0315e1f973f391206c3965783c6d074419a17393b4a4edaae7d6788566f57d6",
    "rc11/acceptance.json": "27e8823d4d833da714803fbda2887b336a589fba140bfc10583c7313f8c5f796",
    "d2/a4/a4.json": "eb76ef3ce05b50f6c495fb0956d4dca7bc6fbbe5ec4b3d44d575ed6acb47a7ea",
    "stage2/d1-a7.json": "546eccb5ffbbe180927c7900e87cccfa6cd912a2e726bd0070c44fe29fb96230",
}


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return sha256(data).hexdigest()


def pinned(path, signature):
    raw = path.read_bytes()
    require(sha(raw) == signature, "输入指纹不符 " + path.name)
    return raw


def fingerprint(game):
    """Bind each relative path and its bytes, not mtime or host directories."""
    def group(paths):
        digest = sha256()
        paths = sorted({f.relative_to(game).as_posix() for f in paths})
        for rel in paths:
            digest.update(rel.encode() + b"\0" + sha256((game / rel).read_bytes()).digest())
        return dict(count=len(paths), sha256=digest.hexdigest())

    lib, pkgs = game / "lib", game / "_packages"
    return {
        "build": int(probe.require_build()),
        "logic": group(f for name in ("engine", "tools", "uoc2", "tinycss")
                       for f in (lib / name).rglob("*.pyc") if not {"tests", "prep"}.intersection(f.parts)),
        "ui": group(pkgs.glob("*/config/ui/**/*.css")),
        "config": group(pkgs.glob("*/config/**/*.yml")),
        "data": group(pkgs.glob("*/data/**/*.yml")),
        "locales": group(f for lang in ("eng", "chi") for f in pkgs.glob("*/localization/"+lang+"/*.yml")),
        "fonts": group(f for f in (pkgs / "base/assets/fonts").glob("Noto*CJKsc*.otf")),
    }


def load_packages():
    bm = json.loads(pinned(BASE.with_name("manifest.json"), PINS["base_manifest"]))
    em = json.loads(pinned(STABLE / "manifest.json", PINS["enhanced_manifest"]))
    require(bm["version"] == em["base_version"] == "v1.5.3" and em["version"] == "v1.1.0"
            and bm["build"] == em["build"] == 25892462 and bm["channel"] == em["channel"] == "stable"
            and bm["zip_sha256"] == em["base_zip_sha256"] == PINS["base"]
            and em["zip_sha256"] == PINS["enhanced"] and em["base_yaml_sha256"] == bm["yaml_sha256"] == PINS["yaml"]
            and em["components"] == ["D1", "D2"] and em["language"] == "chi", "当前配套不符")
    with ZipFile(BytesIO(pinned(BASE, PINS["base"]))) as z:
        require(z.namelist() == [probe.MEMBER], "基础包成员不符")
        raw = z.read(probe.MEMBER)
        require(sha(raw) == PINS["yaml"], "正式词典不符")
    with ZipFile(BytesIO(pinned(STABLE / em["archive"], PINS["enhanced"]))) as z:
        names = {em["package"] + "/" + f: f for f in em["files_sha256"]}
        require(sorted(names) == sorted(z.namelist()) and len(names) == 10, "增强包成员不符")
        enhanced = {path: z.read(k) for k, path in names.items()}
        require({k: sha(v) for k, v in enhanced.items()} == em["files_sha256"], "增强资源指纹不符")
    return raw, enhanced


def read_trace():
    html = pinned(TRACE / "汉化词条索引.html", PINS["index"]).decode("utf8")
    head, tail = (TRACE / "index.template.html").read_text("utf8").split("/*LOCAL_INDEX*/")
    require(html.startswith(head) and html.endswith(tail) and tail, "旧索引模板变化")
    index = json.loads(html[len(head):-len(tail)])
    evidence = json.loads(pinned(TRACE / "离线证据.json", PINS["evidence"]))
    require(index["totals"] == evidence["totals"] and evidence["candidate_yaml_sha256"] == PINS["yaml"],
            "旧索引候选与正式词典不一致")
    return index, evidence


def lines_and_values(raw):
    """The release writer emits JSON-quoted keys and values, one leaf per line."""
    numbers = {}
    parent = None
    for line, text in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
        if text.endswith(":"):
            parent = json.loads(text[:-1])
            continue
        item, = json.loads("{" + text + "}").keys()
        path = parent + "/" + item if text.startswith("  ") else item
        require(path not in numbers, "重复分支 " + path)
        numbers[path] = line
    values = probe.decode_strings(raw)
    require(numbers.keys() == values.keys(), "正式行号与路径不匹配")
    return numbers, values


def csv_rows(path, key):
    return list(csv.reader(StringIO(pinned(path, PINS[key]).decode("utf-8-sig"), newline="")))[1:]


def records(raw, index):
    numbers, values = lines_and_values(raw)
    table = csv_rows(HERE.parent / "comparison.csv", "comparison")
    add = csv_rows(HERE.parent / "recheck-152/supplements.csv", "supplements")
    require([int(r[0]) for r in table] == list(range(1, 16842)) and len(add) == 10, "清单数量或序号漂移")
    roots = index["keys"]
    recs = {}
    for r in table:
        num, module, path, english, official, translation = r[:6]
        key, _, branch = path.partition("/")
        require(path not in recs and [int(num), branch] in roots[key]["n"] and values[path] == translation,
                "序号或译文不符 " + path)
        recs[path] = dict(n=int(num), module=module or roots[key]["module"], kind="英中" if int(num)<=16805 else "中文独有",
                          en=english, official=official, text=translation, line=numbers[path],
                          origin=r[11], origin_line=r[12], key=key, branch=branch)
    for key, text, related, context, note in add:
        require(key not in recs and values[key] == text and not roots[key]["n"], "补缺错位 " + key)
        recs[key] = dict(n=None, module="补缺", kind="补缺", en="", official="", text=text, line=numbers[key],
                         origin="", origin_line="", key=key, branch="", related=related, context=context, note=note)
    require(recs.keys() == values.keys() and {v['key'] for v in recs.values()} == roots.keys()
            and len(recs) == 16851 and len(roots) == 16796 and len({v["line"] for v in recs.values()}) == 16851,
            "正式词典路径、顶层键或独立行数不符")
    return recs


def check_environment():
    require(sys.dont_write_bytecode and sys.version_info[:2] == (3, 14), "请用 Python 3.14 -B -X utf8")
    for f, h in RESEARCH_PINS.items():
        pinned(STUDY / f, h)
    scope = fingerprint(GAME)
    require(scope == json.loads((HERE / "inputs.json").read_bytes()), "官方输入有变化，须先复查调用依据")
    # The frozen reference scanner also exercises the reviewed 84 offline assertions.
    subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(TRACE / "trace.py"), "--verify"],
                   check=True, cwd=ZH)
    return scope
