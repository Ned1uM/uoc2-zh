"""Read-only regression of the post-v1.5.2 corrections before a release is planned."""
import argparse
import csv
from io import BytesIO, StringIO
import json
from pathlib import Path
import re
import subprocess
import tarfile

from build_candidate import archive_yaml, digest, release_status
from candidate_checks import regression
from check_scenario_refs import check_data, reviewed_supplements
from check_terms import scan as terms
from merge import controls, parts
from preflight import check, render, yaml
from prepare import W, read, sha
from project_status import require
from review_cycle import edit_digest, overlay, snapshot


RECHECK_COMMIT = "aabdb3159da54cc3a93cf8b1c77a0e0f2fa83a00"
RECHECK_CSV = "UoC2-ZH/reports/recheck-152/changes.csv"


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def historical_review(status):
    paths = ("UoC2-ZH/reviews", "UoC2-ZH/review_queue", RECHECK_CSV)
    content = subprocess.check_output(["git", "archive", RECHECK_COMMIT, "--", *paths], cwd=W.parent)
    decisions, held = [], []
    with tarfile.open(fileobj=BytesIO(content)) as archive:
        review_table = archive.extractfile(RECHECK_CSV).read().decode("utf-8-sig")
        for item in archive.getmembers():
            path = Path(item.name)
            if not item.isfile() or path.suffix != ".jsonl":
                continue
            if path.parent.name == "reviews" or path.name.endswith(".pending.jsonl"):
                rows = [json.loads(line) for line in archive.extractfile(item).read().splitlines() if line]
                if path.parent.name == "reviews":
                    decisions.extend((path.stem, row) for row in rows)
                else:
                    held.extend(rows)
    rows, added = overlay(status["entries"], status["reviewed"], decisions, held)
    return rows, status["reviewed"], added, list(csv.DictReader(StringIO(review_table, newline="")))


def check_revision(n, old, text):
    # 仅放行克里沃罗格里程碑的番号订正，年份和其余文字均须与发布版一致。
    if n == 9151:
        front = "科涅夫的乌克兰第1方面军"
        require(old.count(front) == 1 and text == old.replace(front, "科涅夫的乌克兰第2方面军"),
                f"仅允许订正科涅夫的方面军番号 {n}")
        return
    for signature in (parts, controls, lambda s: re.findall(r"\d+|NUM", s)):
        require(signature(old) == signature(text), f"改译的控制符、参数或数字变化 {n}")


def partial_names(rows):
    """Only a tail denotes partial strength. Do not rewrite 'Lead elms.' or 'Italian Elements'."""
    marks = re.compile(r"\b(?:tle|elements|elms|parts)\b", re.I)
    hits = {n for n, row in rows.items() if row["module"] == "units" and marks.search(row["en"])}
    exceptions = {15815: "意大利部队的一部", 16005: "第101空降师先头部队"}
    require(len(hits) == 195 and exceptions.keys() <= hits, "部分兵力样本发生变化")
    for n in hits:
        text = rows[n]["text"]
        valid = text == exceptions[n] if n in exceptions else text.endswith("（一部）")
        require(valid, f"部分兵力或先头部队误译 {n}")


def check_fonts(research_root, prior, texts):
    """Use the existing D1 SDL_ttf bindings without loading the game or mounting a mod."""
    import ctypes as ct
    import sys

    stage = research_root.resolve() / "UoC2-ZH/reports/dynamic-font-feasibility/stage2"
    require((stage / "d1_context.py").is_file(), "请提供 D1 研究工作树根目录")
    sys.path.insert(0, str(stage))
    import d1_context as ctx

    fonts = sorted(ctx.p.FONT_DIR.glob("*CJKsc-*.otf"))
    require(len(fonts) == 6, "简中字体清单变化")
    sdl, ttf = ctx.bind_game(ctx.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    glyph = ctx.bind(ttf, "TTF_GlyphIsProvided32", ct.c_int, ct.c_void_p, ct.c_uint32)
    original = set("".join(row["text"] for row in prior.values())) - set("\r\n\t")
    revised = set("".join(texts.values())) - set("\r\n\t")
    require(ttf.TTF_Init() == 0, "SDL_ttf 初始化失败")
    try:
        for font in fonts:
            blob = font.read_bytes()
            with ctx.font_handle(sdl, ttf, blob, 22) as face:
                missing = {c for c in original | revised if not glyph(face, ord(c))}
                require(missing & original == set("şţč"), f"发布版缺字对照变化 {font.name}")
                require(not missing & revised, f"复查稿仍缺字 {font.name} {sorted(missing & revised)}")
            for n, line, sizes in [(2881, 0, (16, 24)), (2882, 0, (14, 21)), (9129, 1, (14, 21))]:
                old = prior[n]["text"].splitlines()[line]
                control = "".join("\U0010ffff" if c in missing else c for c in old)
                new = texts[n].splitlines()[line]
                require(old != control, f"缺字样本变化 {n}")
                for size in sizes:
                    with ctx.font_handle(sdl, ttf, blob, size) as face:
                        old_pixels = ctx.measured(ttf, draw, face, old)
                        require(old_pixels == ctx.measured(ttf, draw, face, control), f"缺字未复现 {n}")
                        require(old_pixels != ctx.measured(ttf, draw, face, new), f"改译未生效 {n}")
    finally:
        ttf.TTF_Quit()
    print("简中字体", len(fonts), "发布版字符", len(original), "复查稿字符", len(revised), "修订后缺字 0")


def run(d1=None, *, historical=False):
    if not __debug__:
        raise RuntimeError("预检需要启用断言")
    folder = W / "release/v1.5.2"
    manifest = read(folder / "manifest.json")
    if historical:
        status = release_status("v1.5.2")
        rows, merged, added, records = historical_review(status)
    else:
        path = W / "translation_status.json"
        require(sha(path) == manifest["status_sha256"], "须以 v1.5.2 为合并快照，历史复验请加 --historical")
        status = read(path)
        rows, merged, added = snapshot()
        records = table(W.parent / RECHECK_CSV)
    require(sha(folder / manifest["archive"]) == manifest["zip_sha256"], "稳定版归档变化")
    original, buf, expected, _ = render(status=status)
    require(buf == archive_yaml(folder / manifest["archive"]), "词典与稳定版不一致")
    prior = {row["n"]: row for row in original}
    require(len(prior) == 16841 and merged == 16805 and not added and rows.keys() == prior.keys(),
            "范围变化")
    texts = {n: r["text"] for n, r in rows.items()}
    changed = {n for n in prior if texts[n] != prior[n]["text"]}
    pending = {n for n in rows if rows[n]["review"].startswith("待合并复核 ")}
    require(len(records) == 118 and [int(i["序号"]) for i in records] == sorted(changed) and pending == changed,
            "复查表、待合并分片和实际改译不一致")
    protected = {n for n in prior if prior[n]["batch"] == "A00" or prior[n]["en"] is None}
    held = {int(row["序号"]) for row in table(folder / "后续版本待校对.csv")}
    require(len(held) == 22 and changed.isdisjoint(protected | held), "涉及受保护样本或暂译")
    words = yaml.load(buf, Loader=yaml.CSafeLoader)
    for item in records:
        n = int(item["序号"])
        old, new = prior[n], rows[n]
        key, text = new["k"], texts[n]
        require("/" not in key and words[key] == old["text"], f"改译须为已有的单值键 {n}")
        require((key, old["en"], old["text"], text, new["review_note"]) ==
                tuple(item[col].replace("↵", "\n") for col in ("键路径", "英文原文", "v1.5.2", "复查译文", "复核依据")),
                f"复查表与词条不符 {n}")
        check_revision(n, old["text"], text)
        words[key] = text
        expected[key,] = (text, expected[key,][1])
    supplements = reviewed_supplements()
    require(words.keys().isdisjoint(supplements), "补缺不得改写已有词条")
    for key, text in supplements.items():
        words[key] = text
        expected[key,] = (text, "tag:yaml.org,2002:str")
    data = yaml.dump(words, Dumper=yaml.CSafeDumper, encoding="utf-8", allow_unicode=True,
                     sort_keys=False, default_style='"', width=100000)
    decoded = check(data, expected)
    require(len(decoded) == len(prior) + len(supplements) and terms(rows.values()) == terms(original),
            "术语或条目数回归")
    regression({n: item["text"] for n, item in prior.items()})
    regression(texts, revised_objectives=True)
    partial_names(rows)
    require(texts[2881] == texts[2882] == "75毫米雷希察反坦克炮" and
            texts[263] == "开始疏散！" and texts[263] in texts[9129] and
            "Zacnete s vystehovanim!" in texts[9129], "炮名或里程碑暗号回归")
    if d1:
        check_fonts(d1, prior, texts | supplements)
    require(texts[7138] == "奇袭巴库" and texts[7138] in texts[9026], "巴库关名与胜利条件不同")
    require(texts[14706] == texts[14705] + "（一部）" and texts[12348] == texts[12347] + "（一部）",
            "同单位主体或编成尾注回归")
    require(texts[4456] == texts[4663] == "叙利亚特遣军" and texts[6296] == texts[6297] ==
            texts[6787] == texts[6788], "长短名或同地异拼回归")
    before = check_data(buf, "v1.5.2")
    after = check_data(data, "v1.5.2", reviewed=True)
    gaps = before["source_missing"]
    require(len(gaps) == 5 and all(r["field"] == "name_full" and r["key"] in supplements
                                   for r in gaps), "须重新核对目标缺键")
    by_key = {row["k"]: row for row in rows.values()}
    for gap in gaps:
        brief = by_key[gap["brief"]]
        require(brief["text"] == prior[brief["n"]]["text"] and
                supplements[gap["key"]] == f'{brief["text"]}（{brief["en"]}）',
                f'目标短名或编辑器全称变化 {gap["key"]}')
    require(after == dict(before, actual_brief_full_pairs=before["actual_brief_full_pairs"] + len(gaps)),
            "除已补目标全称外，目标引用或同名组发生变化")
    print("已发布快照与复查稿分别校验通过。分支", len(decoded), "旧项修正", len(changed),
          "补缺", len(supplements), "白字", sum(rows[n]["module"] == "units" for n in changed),
          "已补原版目标全称", len(gaps))
    print("改译指纹", edit_digest((n, prior[n]["text"], texts[n]) for n in changed))
    print("内存 YAML", digest(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--d1", type=Path, help="传入 D1 工作树根目录，另验六款游戏简中字体")
    parser.add_argument("--historical", action="store_true", help="从冻结提交复验 v1.5.2 后的 118 条复查稿")
    args = parser.parse_args()
    run(args.d1, historical=args.historical)
