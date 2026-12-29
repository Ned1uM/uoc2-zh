"""用正式增强和独立的 D3 Alpha 3 样本复核 Bonus4。所有字体只在内存中打开。"""
import argparse
from collections import Counter
from contextlib import contextmanager
import csv
import ctypes as ct
from hashlib import file_digest, sha256
from io import StringIO
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from zipfile import ZipFile
from fixed_inputs import BASE, GAME, KURLAND, WHEEL

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
RELEASE = STUDY.parents[1] / "release"
REPORT = HERE / "shared.json"
sys.path[:0] = [str(STUDY / d) for d in ("stage2", "d2", "d3")]
import d1_context as native
import d2_cases as cases
import d3_carriers as carriers
import d3_roster

SOURCE = KURLAND
DISPLAY = "击溃北方集团军群"
NORD = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
GUARDS = (NORD, DISPLAY, " " + SOURCE, SOURCE + " ", SOURCE + "X", "X" + SOURCE,
          SOURCE[:-1], SOURCE.lower())
TABLE = "dlc9/data/campaigns/berlin.usc/scenarios/kurland_pocket/objectives.yml"
TABLE_HASH = "c1b2d309fd23227c2e201fb22cd77490b78973e0de95fca54922a9f5142eb25a"
TRIAL_HASH = "eadb969eec15dbc59365dc36dcaa8a3d5948856c0db3a03c26d3da24639b829e"
TRIAL_FONT = "8d709ad0ca7b92f8e16aa7af5e879a3159461d999247f945f5a12dd7bc2b6afd"
PATCH_HASH = "0087fb19d49d72aed2762f8ca792f894f7c42af2be42886ae8eb25ba9eebed55"
A4_HASH = "27b83732193175282dbbdb0561fcfa72bcc57a61d3a8d13029095555885a237a"
RENDER_HASH = "b745b7ccfa6dcb3368145fc5ef6c1b2a36ba477e6d6f4f238a4812619edb3a2d"
TITLES_HASH = "f2a014e95ffa4f70d5e6712523ea22978a3ba9820873a595357c72122d749e19"
SCALES = (100, 150, 200)
OVERRIDES = {"enhanced-v1.1.0": (carriers.ARCHIVE_SHA256, carriers.MEMBERS[carriers.BONUS]),
             "d3-alpha3": (TRIAL_HASH, TRIAL_FONT)}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def load_face(release):
    archive_sha, font_sha = OVERRIDES[release]
    root = RELEASE / release
    manifest = json.loads((root / "manifest.json").read_text("utf-8"))
    with (root / manifest["archive"]).open("rb") as f:
        check(file_digest(f, "sha256").hexdigest() == manifest["zip_sha256"] == archive_sha,
              "增强归档有变 " + release)
        f.seek(0)
        with ZipFile(f) as archive:
            patch = archive.read("UoC2-ZH-Enhanced/config/ui/sheets/objective.patch.yml")
            check(digest(patch) == PATCH_HASH, "额外目标面板补丁变化")
            face = archive.read(carriers.ROOT + carriers.BONUS)
            check(digest(face) == font_sha, "共享字体变化 " + release)
            return face


def rules(game, dictionary):
    csv_rows = csv.DictReader((HERE / "targets.csv").read_text("utf-8-sig").splitlines())
    literals = [(r["source"], r["display"]) for r in csv_rows if r["kind"] == "literal"]
    check(literals == [(SOURCE, DISPLAY)], "请复核 Bonus4 的单条整串规则")
    raw = cases.pinned(game / "_packages" / TABLE, TABLE_HASH)
    row, = [r for r in cases.yaml.load(raw, Loader=cases.yaml.CSafeLoader) if r["id"] == 5]
    obj = SimpleNamespace(name_brief=row["name_brief"], primary=row["primary"],
                          model=SimpleNamespace(**row["model"]))
    check(not obj.primary and cases.presenters(game, dictionary)["bonus_objective_text"](obj) == SOURCE,
          "库尔兰第 5 项输入与原版显示文本不符")
    return dict(literals)


def reference():
    """A4 可用列为正式补丁的可用宽度，原正文宽不代表栏宽。"""
    raw = cases.pinned(STUDY / "d2/a4/a4-widths.csv", A4_HASH)
    widths = {int(r["缩放"][:-1]): (int(r["A4可用"]), int(r["A4正文宽"]))
              for r in csv.DictReader(StringIO(raw.decode("utf-8-sig")))
              if r["字段"] == "额外目标" and r["正文"] == SOURCE}
    check(widths == {100: (177, 164), 150: (267, 246), 200: (354, 328)}, "库尔兰面板基准变化")
    proof = json.loads(cases.pinned(STUDY / "d3/a3/render.json", RENDER_HASH))
    check(proof["actual_zip_sha256"] == TRIAL_HASH and proof["base_zip_sha256"] == cases.ZIP_SHA256
          and proof["stable_zip_sha256"] == carriers.ARCHIVE_SHA256, "历史回放输入不符")
    return widths, proof["raster"]


def corpus(game, base, dictionary):
    bonus = [r for r in cases.cases(game, dictionary) if r["panel"] == "bonus"]
    labels = {(r["name"], r["strike"]) for r in bonus}
    names = sorted({s for s, _ in labels})
    hits = [r for r in bonus if SOURCE in r["name"]]
    check(len(names) == 855 and NORD in names and labels == {(n, b) for n in names for b in (False, True)},
          "额外目标名或普通、划线状态有变")
    check({(r["source"], r["name"]) for r in hits} == {(TABLE + "#5", SOURCE)},
          "整串例外超出库尔兰单条标题")
    raw, _ = d3_roster.collect(game, base)
    roster = Counter(r["name"] for r in raw if r["kind"] != "catalogue")
    titles = carriers._corpus(list(roster))
    csv_blob = cases.pinned(STUDY / "d3/a2/titles.csv", TITLES_HASH)
    rows = {r["名称"]: r for r in csv.DictReader(StringIO(csv_blob.decode("utf-8-sig")))}
    check(roster.total() == 2028 and roster == {n: int(r["出场记录"]) for n, r in rows.items()}
          and sum(r["匹配"] == "整名" for r in rows.values()) == 35, "司令部标题语料变化")
    return names, titles, rows, {
        "bonus_names": len(names), "bonus_rows": len(bonus), "target_source": TABLE + "#5",
        "target_rows": len(hits), "target_phases": sorted({r["phase"] for r in hits}),
        "target_difficulties": sorted({r["difficulty"] for r in hits}),
        "hq_titles": len(roster), "hq_rows": roster.total(), "placeholder": carriers.PLACEHOLDER,
        "bonus_hq_common": sorted(set(names) & set(titles)),
    }


@contextmanager
def renderer(game):
    sdl, ttf = native.bind_game(game)
    check(ttf.TTF_Init() == 0, "无法初始化 SDL_ttf")
    try:
        native.bind(ttf, "TTF_SetFontStyle", None, ct.c_void_p, ct.c_int)
        native.bind(ttf, "TTF_GlyphMetrics", ct.c_int, ct.c_void_p, ct.c_uint16,
                    *([ct.POINTER(ct.c_int)] * 5))
        yield sdl, ttf, native.renderer(sdl, ttf)
    finally:
        ttf.TTF_Quit()


def padded(ttf, before, after, text):
    def left(handle):
        value = ct.c_int()
        check(ttf.TTF_GlyphMetrics(handle, ord(text[0]), ct.byref(value), None, None, None, None) == 0,
              f"缺少首字 {text!r}")
        return value.value
    old = left(before)
    check(old == left(after), f"首字左边距变化 {text!r}")
    return old < 0


def check_pair(text, old, new, expected=None):
    if text == SOURCE:
        check(old != new and new == expected and len(old) == len(new), "目标未按完整中文绘制或行高改变")
    else:
        check(old == new, f"非目标字模变化 {text!r}")


def bonus_scale(ctx, original, candidate, scale, names, widths, reference, *, smoke):
    sdl, ttf, draw = ctx
    px = 14 * scale // 100
    limit, baseline_width = widths[scale]
    previous, current = sha256(), sha256()
    extra, targets = [], {}
    with (native.font_handle(sdl, ttf, original, px) as before,
          native.font_handle(sdl, ttf, candidate, px) as after):
        def render(face, text):
            return native.measured(ttf, draw, face, text)

        for strike in (False, True):
            for handle in (before, after):
                ttf.TTF_SetFontStyle(handle, 8 if strike else 0)
            for text in names:
                samples = [text]
                if padded(ttf, before, after, text):
                    check(text != SOURCE, "库尔兰目标需额外前置空格")
                    extra.append(text)
                    samples.append(" " + text)
                for sample in samples:
                    old, new = render(before, sample), render(after, sample)
                    expected = render(before, DISPLAY) if sample == SOURCE else None
                    check_pair(sample, old, new, expected)
                    previous.update(sha256(b"".join(old)).digest())
                    current.update(sha256(b"".join(new)).digest())
                    if sample == SOURCE:
                        check(len(old[0]) == baseline_width and len(new[0]) <= limit, "库尔兰宽度不符")
                        targets["strike" if strike else "normal"] = dict(
                            original=native.metrics(old), replaced=native.metrics(new),
                            equals_direct_chinese=True, spare_px=limit - len(new[0]))
            # 重绘“北欧”可抓出仅影响原版 calt 缩排规则的查找序号漂移。
            for guard in GUARDS:
                check_pair(guard, render(before, guard), render(after, guard))
        check(targets["normal"]["replaced"] != targets["strike"]["replaced"], "划线未生效")
    if not smoke:
        prior = reference["bonus"]["replay"][str(px)]
        check(previous.hexdigest() == prior["ordered_mask_sha256"]
              and len(extra) == prior["extra_padded"] == 16, f"历史 D2 字模或补空格集合漂移 {scale}%")
    return dict(px=px, limit_px=limit, name_states=len(names)*2, extra_padded=len(extra),
                padded_names=sorted(set(extra)), changed=len(targets), target=targets,
                before_sha256=previous.hexdigest(), after_sha256=current.hexdigest())


def hq_scale(ctx, original, candidate, scale, titles, rows, reference):
    sdl, ttf, draw = ctx
    px = 20 * scale // 100
    prior = reference["scales"][str(scale)]
    order, normal, extra = sha256(), sha256(), []
    with (native.font_handle(sdl, ttf, original, px) as before,
          native.font_handle(sdl, ttf, candidate, px) as after):
        for title in titles:
            paint = title
            if padded(ttf, before, after, title):
                extra.append(title)
                paint = " " + title
            for sample in dict.fromkeys((title, paint)):
                old = native.measured(ttf, draw, before, sample)
                new = native.measured(ttf, draw, after, sample)
                check_pair(sample, old, new)
                order.update(sha256(sample.encode() + b"\0" + b"".join(new)).digest())
            if title in rows:
                check(digest(b"".join(new)) == rows[title][f"{scale}%现字模SHA256"],
                      f"D3 历史字模不符 {title} {scale}%")
            if title not in rows or rows[title]["匹配"] == "原样":
                normal.update(sha256(title.encode() + b"\0" + b"".join(new)).digest())
    check(normal.hexdigest() == prior["normal_and_placeholder_sha256"] and extra == prior["padded"],
          f"D3 占位或补空格基准变化 {scale}%")
    return dict(px=px, title_states=len(titles), changed=0, extra_unpadded=extra,
                normal_and_placeholder_sha256=normal.hexdigest(), all_samples_sha256=order.hexdigest())


def verify(game, base, wheel, *, smoke=False):
    cases.pinned(wheel, carriers.WHEEL_SHA256)
    sys.path.insert(0, str(wheel))
    import fontTools
    check(Path(fontTools.__file__).is_relative_to(wheel), "须使用锁定的 FontTools wheel")
    from build_faces import build_face
    dictionary = cases.load_dictionary(base)
    replacements = rules(game, dictionary)
    widths, prior = reference()
    result = dict(build=cases.BUILD, proofread="v1.5.3", dictionary_sha256=cases.YAML_SHA256,
                  controls_per_style=list(GUARDS),
                  rule=replacements, original_patch_sha256=PATCH_HASH, sources={},
                  installed=False, live_game_tested=False)
    if smoke:
        names = [SOURCE]
    else:
        names, titles, rows, result["corpus"] = corpus(game, base, dictionary)
    with renderer(game) as ctx:
        for release, (archive_hash, font_hash) in OVERRIDES.items():
            original = load_face(release)
            derived = build_face(original, replacements)
            record = dict(archive_sha256=archive_hash, original_sha256=font_hash,
                          derived_sha256=digest(derived), bonus={})
            for scale in SCALES:
                entry = bonus_scale(ctx, original, derived, scale, names, widths, prior, smoke=smoke)
                record["bonus"][str(scale)] = entry
            if release == "d3-alpha3" and not smoke:
                record["hq"] = {str(s): hq_scale(ctx, original, derived, s, titles, rows, prior)
                                for s in SCALES}
            result["sources"][release] = record
    main, trial = result["sources"].values()
    check(main["bonus"] == trial["bonus"], "两份独立基线的 D2 表现不一致")
    result["per_face"] = {k: sum(r[k] for r in main["bonus"].values())
                          for k in ("name_states", "extra_padded", "changed")}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=GAME)
    parser.add_argument("--base", type=Path, default=BASE)
    parser.add_argument("--wheel", type=Path, default=WHEEL)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--record", action="store_true", help="仅更新本目录的 shared.json")
    action.add_argument("--smoke", action="store_true", help="只验证库尔兰与近似字符串，不写入")
    args = parser.parse_args()
    result = verify(args.game.resolve(), args.base.resolve(), args.wheel.resolve(), smoke=args.smoke)
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if args.record:
        REPORT.write_bytes(data)
    if not args.smoke:
        check(REPORT.read_bytes() == data, "共享字体回归记录与当前结果不符")
    print("库尔兰" if args.smoke else REPORT.name, result["per_face"], digest(data))


if __name__ == "__main__":
    main()
