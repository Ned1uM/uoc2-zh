"""Recheck the v1.5.2 review against v1.5.1 history and the installed game. Read only."""
import argparse
import csv
from pathlib import Path
import json
import re
import subprocess
from collections import Counter

from candidate_checks import regression
from check_terms import scan as terms
from merge import controls, parts
from preflight import check, render, yaml
from prepare import W, lines, read
from review_cycle import snapshot
from unit_contexts_152 import PACKAGES, collect


def git(*args):
    return subprocess.check_output(["git", *args], cwd=W)


def history():
    """Use all merged snapshots, including intermediate drafts that never got a version tag."""
    def entries(rev):
        content = git("show", rev + ":UoC2-ZH/translation_status.json")
        return {x["n"]: x for x in json.loads(content)["entries"]}

    base = entries("v1.5.1")
    names = {n: [x["zh"]] for n, x in base.items() if x["module"] == "units"}

    def add(row):
        seq = names.get(row["n"])
        if seq and row.get("text") and row["text"] != seq[-1]:
            seq.append(row["text"])

    for f in sorted((W / "batches").glob("*.jsonl")):
        for row in lines(f):
            add(row)
    for f in sorted((W / "batches").glob("*fix.json")):
        for row in read(f).values():
            add(row)
    revisions = git("rev-list", "--reverse", "v1.5.1", "--", "translation_status.json").decode().split()
    for rev in revisions:
        for row in entries(rev).values():
            add(row)
    for line in git("log", "-U0", "--pretty=format:", "v1.5.1", "--", "reviews").decode().splitlines():
        if line.startswith("+{"):
            row = json.loads(line[1:])
            if row["n"] in names and row.get("text"):
                assert row["text"] in names[row["n"]], ("未计入的历史分片", row["n"])
    assert all(seq[-1] == base[n]["text"] for n, seq in names.items())
    shorter = {n for n, seq in names.items() if any(len(a) > len(b) for a, b in zip(seq, seq[1:]))}
    counts = (len(names), len(revisions), sum(len(s) > 1 for s in names.values()),
              len(shorter), sum(len(s[-1]) < len(s[0]) for s in names.values()))
    assert counts == (6442, 10, 3211, 832, 774), counts
    return base, names, shorter


def check_contexts(data):
    names, blue = data["units"], data["blue"]
    assert tuple(data["packages"]) == PACKAGES
    assert Counter(s["status"] for s in names.values()) == {
        "documented_scenario": 5866, "catalogue_only": 557, "no_static_reference": 19}
    assert len(blue) == 150 and sum(bool(b["occurrences"]) for b in blue.values()) == 149
    assert sum(bool(t["occurrences"]) for t in data["types"].values()) == 568
    for n, uid, kind, label in [(16389, 226, "ss_pz_dlc8", 3970), (16401, 225, "ss_pz_dlc8", 3970),
                                 (16719, 434, "ger_gd_dlc8", 2987)]:
        hits = [t for t in names[n]["occurrences"] if t["scenario"] == "prokhorovka"]
        assert hits and all((t["unit_id"], t["type"], blue[t["blue_key"]]["n"], t["appearance_date"])
                            == (uid, kind, label, "1943-07-04") for t in hits), n
    assert {t["appearance_date"] for t in names[16396]["occurrences"]} == {"1943-10-30"}
    assert {t["nationality"] for t in names[13414]["occurrences"]} == {"uk", "german"}
    assert {t["nationality"] for t in names[11665]["occurrences"]} == {"belgian", "free_french"}
    for b in blue.values():
        if b["n"] in (2987, 3970):
            assert len(b["unit_ns"]) == {2987: 5, 3970: 36}[b["n"]]
            assert all(data["types"][t]["equipment"] == "armor" for t in b["active_types"])
        if b["n"] in (3851, 3857, 3898):
            country = {3851: "italian_a", 3857: "italian", 3898: "rsi"}[b["n"]]
            assert {data["types"][t]["nationality"] for t in b["active_types"]} == {country}
        if b["n"] == 3924:
            assert b["unit_ns"] == [16006]


def check_dates(n, item, group):
    refs = group["occurrences"]
    dates = sorted({t["appearance_date"] for t in refs if t["appearance_date"]})
    if dates:
        span = dates[0] + (" 至 " + dates[-1] if len(dates) > 1 else "")
    elif refs:
        span = "预置 " + refs[0]["date"]
    else:
        span = "仅名册" if group["catalogue"] else "未定位"
    assert item["关卡首末日期"] == span, n
    # Include the two inconsistent scenario dates and the hypothetical formation in the exception list.
    limits = {16409: "1942-07-15", 16438: "1942-11-09", 12875: "1945-02-10",
              10897: "1944-06-01", 13088: "1945-04-01", 16408: "1940-12-01"}
    cutoff = limits.get(n, "1943-10-22" if item["项目"] == "共用" else None)
    early = {t["scenario_name"] + ("（" + t["variant"] + "）" if t["variant"] else "")
             for t in refs if cutoff and t["appearance_date"] and t["appearance_date"] < cutoff}
    assert item["沿用通称的早期关卡"] == "、".join(sorted(early)), n


def check_widths(ledger, d1):
    """Use the D1 checkout's hash-checked native renderer. No installation or game process."""
    import ctypes as ct
    import sys
    from contextlib import ExitStack
    from hashlib import sha256
    from zipfile import ZipFile

    root = d1.resolve() / "UoC2-ZH"
    sys.path.insert(0, str(root / "reports/dynamic-font-feasibility/stage2"))
    import d1_context as ctx

    stock = (ctx.p.FONT_DIR / "NotoSerifCJKsc-Bold.otf").read_bytes()
    assert sha256(stock).hexdigest() == "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b"
    release = root / "release/d1-alpha4"
    info = read(release / "manifest.json")
    font = "assets/fonts/UoC2D1Serif4-Bold.ttf"
    with ZipFile(release / info["archive"]) as z:
        alpha4 = z.read(Path(info["archive"]).stem + "/" + font)
    assert sha256(alpha4).hexdigest() == info["files_sha256"][font]
    style = yaml.safe_load((ctx.p.BASE / "config/ui/sheets/unit.yml").read_bytes())
    sdl, ttf = ctx.bind_game(ctx.p.GAME)
    glyph = ctx.bind(ttf, "TTF_GlyphIsProvided32", ct.c_int, ct.c_void_p, ct.c_uint32)
    draw = ctx.renderer(sdl, ttf)
    if ttf.TTF_Init() != 0:
        raise RuntimeError("SDL_ttf 初始化失败")
    with ExitStack() as stack:
        stack.callback(ttf.TTF_Quit)
        def faces(blob, name):
            px = style[name]["font_size"]
            return [stack.enter_context(ctx.font_handle(sdl, ttf, blob, size)) for size in (px, px * 3 // 2)]
        white = faces(stock, "unit_font")
        blue = faces(stock, "unit_type_font")
        enhanced = faces(alpha4, "unit_font")
        count = 0
        for n, item in ledger.items():
            if item["决定"] != "修订":
                continue
            normal = blue if item["项目"] == "蓝字" else white
            tests = [("官方中文", "官方宽", normal), ("v1.5.1", "稳定宽", normal), ("复核译文", "复核宽", normal)]
            if normal is white:
                tests.append(("复核译文", "Alpha4宽", enhanced))
            for source, width, pair in tests:
                title = item[source]
                assert title and len(title.splitlines()) == 1
                if source == "复核译文":
                    assert all(glyph(face, ord(ch)) for face in pair for ch in title), n
                measured = "/".join(str(len(ctx.measured(ttf, draw, face, title)[0])) for face in pair)
                assert item[width] == measured, (n, width, measured)
            count += 1
    print("原生宽度逐项复测", count)


def verify(d1):
    base, names, shorter = history()
    data = collect()
    check_contexts(data)
    rows, _, _ = snapshot()
    with (W / "reports/v1.5.2-unit-review.csv").open(encoding="utf-8-sig", newline="") as f:
        table = list(csv.DictReader(f))
    ledger = {int(item["序号"]): item for item in table}
    assert len(ledger) == len(table)
    assert {n for n, item in ledger.items() if item["历次变短"] == "是"} == shorter
    changes = {n for n in rows if rows[n]["text"] != base[n]["text"]}
    assert changes == {n for n, item in ledger.items() if item["决定"] == "修订"}
    assert (len(ledger), len(changes & shorter), len(changes & names.keys()), len(changes)) == (959, 216, 317, 329)
    assert set(range(16389, 16442)) - changes == {16412, 16413, 16416, 16417}
    assert changes <= names.keys() | {b["n"] for b in data["blue"].values()}
    with (W / "release/v1.5.1/后续版本待校对.csv").open(encoding="utf-8-sig") as f:
        held = {int(x["序号"]) for x in csv.DictReader(f)}
    assert len(held) == 22 and changes.isdisjoint(held | {n for n in base if base[n]["batch"] == "A00"})
    for n, item in ledger.items():
        a, b = base[n], rows[n]
        assert (item["原文"], item["官方中文"], item["v1.5.1"], item["复核译文"]) == (
            a["en"], a["zh"], a["text"], b["text"]), n
        assert item["中间稿"] == " → ".join(names.get(n, [])[1:-1]), n
        if n in names:
            group = data["units"][n]
            check_dates(n, item, group)
            refs = group["occurrences"] or group["catalogue"]
            labels = {str(data["blue"][t["blue_key"]]["n"]) for t in refs if t["blue_key"]}
            assert item["蓝字序号"] == ",".join(sorted(labels)), n
        if n not in changes:
            continue
        assert item["依据"] in b["review_note"] and b["k"] == a["k"], n
        for fn in (parts, controls):
            assert fn(b["text"]) == fn(a["text"]), n
        marks = r"（(?:残部|主力|战斗群|部分兵力|缺编|\d+)）"
        assert re.findall(marks, a["text"]) == re.findall(marks, b["text"]), n
        assert all(b["text"].count(x) == b["text"].count(y) for x, y in ["“”", "（）"]), n
        if n in names:
            flags = []
            for label, column in [("stock", "复核宽"), ("alpha4", "Alpha4宽")]:
                w100, w150 = map(int, item[column].split("/"))
                if w100 > 232 or w150 > 349:
                    flags.append(label)
            assert "、".join(flags) == item["超预算"], n
    assert not ({11665, 13414, 13416, 3970} & changes)
    assert rows[16389]["text"] == rows[12550]["text"] == '党卫军第2“帝国”装甲师'
    assert rows[16401]["text"] == rows[13258]["text"] == '党卫军第3“骷髅”装甲师'
    assert rows[16427]["text"].endswith("装甲掷弹兵师") and rows[16396]["text"].endswith("装甲师（部分兵力）")
    assert rows[16719]["text"] == '“大德意志”装甲掷弹兵师' and rows[2987]["text"] == "大德意志装甲部队"
    assert rows[15472]["text"] == '“大德意志”摩托化步兵师'
    assert terms(rows.values()) == terms(base.values())
    regression({n: x["text"] for n, x in rows.items()})

    # Render the checked baseline first, then overlay only the approved flat keys in memory.
    _, buf, expected, _ = render()
    d = yaml.load(buf, Loader=yaml.CSafeLoader)
    for n in changes:
        key, value = rows[n]["k"], rows[n]["text"]
        assert d[key] in (base[n]["text"], value), n
        d[key] = value
        expected[key,] = value, expected[key,][1]
    result = check(yaml.dump(d, Dumper=yaml.CSafeDumper, encoding="utf-8", allow_unicode=True,
                             sort_keys=False, default_style='"', width=100000), expected)
    if d1:
        check_widths(ledger, d1)
    print("历次变短", len(shorter), "本次修订", len(changes & shorter), "白字", len(changes & names.keys()),
          "蓝字", len(changes - names.keys()), "YAML 回读", len(result), "保留暂译", len(held))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--d1", type=Path, help="另给 d1-alpha4 工作树根目录可复测 100%% 和 150%% 原生宽度")
    verify(parser.parse_args().d1)
