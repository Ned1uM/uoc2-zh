"""以正式 D1 字体离线核对工作词典的部队短标题、兵种和增援。"""

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager, redirect_stdout
import csv
import ctypes as ct
from hashlib import sha256
import importlib.util
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ZH = HERE.parents[1]
WORKSPACE = ZH.parents[1]
RESEARCH = Path(os.environ.get("UOC2_RESEARCH", WORKSPACE / "uoc2-zh-dynamic-font-feasibility"))
STUDY = RESEARCH / "UoC2-ZH/reports/dynamic-font-feasibility"
STAGE = STUDY / "stage2"
E1 = HERE.parent / "layout-e1"
sys.path[:0] = [str(STAGE), str(E1), str(E1 / "phase3")]

import d1_a3_reinforcement as menu
import d1_a7_verify as formal
import d1_clearance as gap
from d1_context import DLL_HASHES
import d1_paint as paint
import d1_profiles as profiles
import p3_unit_corpus as corpus


BASE_ZIP = ZH / "release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
ENHANCED = RESEARCH / "UoC2-ZH/release/enhanced-v1.1.0/UoC2-ZH-Enhanced-v1.1.0.zip"
UNIT = "UoC2-ZH-Enhanced/"
FONT = "UoC2D1Serif7-Bold.ttf"
EXPECT = {BASE_ZIP: "11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217",
          ENHANCED: "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90"}


def digest(data):
    return sha256(data).hexdigest()


def pinned(path, expected):
    data = path.read_bytes()
    paint.require(digest(data) == expected, f"冻结输入有变化 {path.name}")
    return data


def inputs(dictionary):
    from d1_candidates import p

    def parse(data):
        return p.yaml.load(data, Loader=p.yaml.CSafeLoader)

    with ZipFile(BytesIO(pinned(BASE_ZIP, EXPECT[BASE_ZIP]))) as source:
        old = parse(source.read("UoC2_ZH_Proofread/localization/chi/strings.yml"))
    with ZipFile(BytesIO(pinned(ENHANCED, EXPECT[ENHANCED]))) as source:
        font = source.read(UNIT + "assets/fonts/" + FONT)
        patch = parse(source.read(UNIT + "config/ui/sheets/unit.patch.yml"))
    stock = parse((p.BASE / "config/ui/sheets/unit.yml").read_bytes())
    styles = stock | patch | {"unit_font": stock["unit_font"] | patch["unit_font"]}
    report = json.loads(pinned(STAGE / "d1-a7.json", "546eccb5ffbbe180927c7900e87cccfa6cd912a2e726bd0070c44fe29fb96230"))

    def archive(name):
        raw = pinned(STAGE / name, report["artifacts"][name])
        return list(csv.DictReader(StringIO(raw.decode("utf-8"), newline="")))

    roster = archive("d1-a7-candidate-pairs.csv")
    frozen = {r["key"]: r | {"n": int(r["n"]), "test_n": int(r["test_n"]),
                            "direct": r["direct"].split(), "conditional": r["conditional"].split()} for r in roster}
    left = {int(r["n"]): r for r in archive("d1-a7-positions.csv")}
    designs = {int(r["n"]): r for r in archive("d1-a7-designs.csv")}
    new = parse(dictionary)
    paint.require(all(row["title"] == old[key] for key, row in frozen.items()), "正式短名与冻结名单不同")
    paint.require(all(isinstance(new.get(key), str) and new[key].strip() for key in frozen), "工作词典缺少有效正式短名")
    return old, new, font, styles, report, frozen, left, designs


class StockPaths:
    def __init__(self, paths):
        self.paths = paths

    def join_abs(self, *parts, package=None):
        paint.require(package in (None, "base") and parts[:2] == ("assets", "surfaces"), "模型来源超出原版资源")
        return str(self.paths.BASE.joinpath(*parts))

    def font_dir_abs(self, name):
        return str(self.paths.FONT_DIR / name)


@contextmanager
def runtime(blob):
    import d1_candidates as native

    p = native.p
    cairo_path = p.LIB / "cairo/_cairo.cp314-win_amd64.pyd"
    pinned(cairo_path, paint.CAIRO_SHA)
    for name, expected in DLL_HASHES.items():
        pinned(p.BIN / name, expected)
    with os.add_dll_directory(str(p.BIN)):
        spec = importlib.util.spec_from_file_location("_cairo", cairo_path)
        cairo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cairo)
        sdl, ttf = p.bind_ttf()
        native.renderer(sdl, ttf)
        ttf.TTF_GlyphIsProvided32.argtypes = [ct.c_void_p, ct.c_uint32]
        ttf.TTF_GlyphIsProvided32.restype = ct.c_int
        sdl.SDL_RWFromConstMem.argtypes = [ct.c_char_p, ct.c_int]
        sdl.SDL_RWFromConstMem.restype = ct.c_void_p
        ttf.TTF_OpenFontRW.argtypes = [ct.c_void_p, ct.c_int, ct.c_int]
        ttf.TTF_OpenFontRW.restype = ct.c_void_p
        paint.require(ttf.TTF_Init() == 0, "SDL_ttf 初始化失败")

        class Face:
            def TTF_OpenFont(self, path, size):
                leaf = Path(os.fsdecode(path)).name
                if leaf == FONT:
                    return ttf.TTF_OpenFontRW(sdl.SDL_RWFromConstMem(blob, len(blob)), 1, size)
                paint.require(leaf.startswith("Noto") and leaf.endswith(".otf"), f"非正式字体 {leaf}")
                return ttf.TTF_OpenFont(str(p.FONT_DIR / leaf).encode("utf-8"), size)

            def __getattr__(self, name):
                return getattr(ttf, name)

        try:
            yield NS(p=p, iso=native.iso, ttf=Face(), sdl=sdl, native=native, cairo=cairo), StockPaths(p)
        finally:
            ttf.TTF_Quit()


def pair_inventory(frozen, game):
    actual = corpus.collect(NS(game=game))
    pairs = {key: set(row["direct"] + row["conditional"]) for key, row in frozen.items()}
    formal_counts = formal.counts(frozen)
    paint.require((len(frozen), formal_counts["titles"], formal_counts["known_pairs"]) == (6399, 5412, 10631),
                  "冻结 D1 短名或配对总数有变化")
    resources = {kind: {"definitions": [{"source": source}]} for kind, (source, _) in actual.definitions.items()}
    return pairs, actual, resources


def candidates(old, new, pairs, actual):
    keys = defaultdict(set, {key: set(kinds) for key, kinds in pairs.items()})
    for (_, key), kinds in actual.names.items():
        keys[key].update(kinds)
    omitted = Counter()
    cases = []
    for key, kinds in sorted(keys.items()):
        if key not in old and key not in new:
            # 保留真正的字面回退，排除未解析键和动态参数键。
            if key.startswith("id_"):
                omitted["无词典键"] += 1
                continue
        previous, current = old.get(key, key), new.get(key, key)
        if not all(isinstance(text, str) and text.strip() and not any(c in text for c in "\r\n\0%{")
                   for text in (previous, current)):
            paint.require(previous == current, f"改动的标题需要专门处理参数 {key}")
            omitted["参数或空标题"] += 1
            continue
        for kind in sorted(kinds):
            _, definition = actual.definitions[kind]
            blue_key = definition["name_brief"]
            before, after = old.get(blue_key, blue_key), new.get(blue_key, blue_key)
            refs = {channel: actual.names[channel, key][kind] for channel in ("unit", "enroute_unit")
                    if kind in actual.names.get((channel, key), {})}
            if kind in pairs.get(key, ()) and previous == current and before == after:
                continue
            cases.append((key, kind, definition["faction"], previous, current, before, after, refs))
    return cases, dict(omitted)


def detect(rt, paths, unit, layouts, cases, compound, asset_scale):
    results = {}
    for scale, layout in layouts.items():
        border = layout["border"]
        anchor = tuple(layout["title_anchor_after_shadow"])
        blue_at = tuple(layout.get("subtitle_anchor_after_shadow", (anchor[0], unit["unit_type_h"]*scale//100)))
        width, height = (v-2*layout["shadow"] for v in layout["window_size"])
        guard = scale//50
        markers = profiles.marker_edges(rt, paths, layout, asset_scale, {})
        title_cache, blue_cache, model_cache = {}, {}, {}
        findings = []
        with paint.painter(rt, paths) as draw:
            def title(text):
                if text not in title_cache:
                    rec, shadow = draw(unit["unit_font"], text, scale, anchor)
                    _, plain = draw(paint.without_shadow(unit["unit_font"]), text, scale, anchor)
                    left, top, right, bottom = rec["ink"]["bounds"]
                    profile = profiles.profile(shadow)
                    frame = min(left, top, width-right, height-bottom) - border
                    marker = min((x-markers[y]-1 for y, x in profile.left.items() if y in markers), default=999)
                    ink = gap.mask(plain, 128)
                    title_cache[text] = (rec, profile, ink, frame, marker)
                return title_cache[text]

            for key, kind, faction, old, new, old_blue, new_blue, refs in cases:
                if kind not in model_cache:
                    mask = gap.portrait_masks(rt, kind, layout, asset_scale, paths)[128]
                    model_cache[kind] = mask, sum(map(len, mask.values()))
                art, art_area = model_cache[kind]
                row = {"key": key, "kind": kind, "sources": {channel: vars(ref) for channel, ref in refs.items()}}
                for label, name, subtitle in (("formal", old, old_blue), ("working", new, new_blue)):
                    rec, shape, ink, frame, marker = title(name)
                    if (faction, subtitle) not in blue_cache:
                        rendered, layer = draw(unit["unit_type_font"], subtitle, scale, blue_at,
                                               unit["unit_type_colors"][faction])
                        blue_cache[faction, subtitle] = (rendered, profiles.profile(layer, True), gap.mask(layer, 128))
                    rendered, blue, blue_ink = blue_cache[faction, subtitle]
                    _, _, separation = profiles.distances(profiles.Obstacle({}, blue), shape, 0, border)
                    hits = gap.overlap(art, ink)
                    title_area = sum(map(len, ink.values()))
                    issues = []
                    if frame < guard:
                        issues.append("边框净距")
                    if marker < guard:
                        issues.append("未来战役徽章包络")
                    if separation < guard:
                        issues.append("兵种净距")
                    if hits * 100 > title_area * (12 if name in compound else 25) or (
                            name not in compound and hits * 100 > art_area * 4):
                        issues.append("模型墨迹重叠")
                    if rec["missing"] or rendered["missing"]:
                        issues.append("缺字")
                    row[label] = dict(title=name, subtitle=subtitle, ink=rec["ink"]["bounds"], frame=frame,
                                      emblem=marker, subtitle_gap=separation, subtitle_pixel_hits=gap.overlap(ink, blue_ink),
                                      model_hits=hits, title_area=title_area, model_area=art_area, issues=issues)
                if old != new or old_blue != new_blue or row["formal"]["issues"] or row["working"]["issues"]:
                    row["new_issues"] = sorted(set(row["working"]["issues"]) - set(row["formal"]["issues"]))
                    findings.append(row)
        results[str(scale)] = {"measured_pairs": len(cases), "changed_and_findings": findings}
        print(f"补测 {scale}% 内部画布：{len(cases)} 个配对", file=sys.stderr, flush=True)
    return results


def replay(dictionary):
    old, new, font, unit, report, frozen, positions, designs = inputs(dictionary)
    with runtime(font) as (rt, paths):
        pairs, actual, resources = pair_inventory(frozen, rt.p.GAME)
        subtitles = {kind: [old[actual.definitions[kind][1]["name_brief"]]] for kinds in pairs.values() for kind in kinds}
        with redirect_stdout(sys.stderr):
            verified = formal.replay(rt, NS(resources=resources, markers={
                scale: profiles.marker_edges(rt, paths, layout, 2, {})
                for scale, layout in menu.layouts(rt, active=unit).items()}),
                (paths, unit), frozen, subtitles, positions, designs)

        retained = sum(old[key] == new[key] for key in frozen)
        changed = sorted(key for key in frozen if old[key] != new[key])
        cases, omitted = candidates(old, new, pairs, actual)
        compound = {row["first"] + row["second"] for row in designs.values() if row["second"]}
        asset_scale = rt.p.yaml.safe_load((rt.p.BASE / "config/constants.yml").read_bytes())["asset"]["scale"]
        paint.require(asset_scale == 2, "模型基准资产比例有变化")
        layouts = menu.layouts(rt, active=unit)
        viewport = []
        for scale in layouts:
            app, shape, internal = menu._internal(rt, scale, unit)
            expected = next((r for r in report["tooltip"]["cases"] if r["outer"]["requested_scale_percent"] == scale), None)
            outer = menu._outer(rt, app, internal, scale)
            paint.require(internal == layouts[200] and (expected is None or expected == dict(menu=shape, internal=internal, outer=outer)),
                          f"原增援证据不符 {scale}%")
            viewport.append(outer)
        measured = detect(rt, paths, unit, layouts, cases, compound, asset_scale)
        return dict(dictionary_sha256=digest(dictionary), font_sha256=digest(font), frozen_keys=retained+len(changed),
                    retained_short_keys=retained, working_short_titles=len({new[key] for key in frozen}),
                    changed_short_keys=changed, baseline=verified, supplemental=measured, viewport=viewport,
                    actual_stock={ch: {"keys": sum(c == ch for c, _ in actual.names),
                                       "pairs": sum(len(kinds) for (c, _), kinds in actual.names.items() if c == ch)}
                                  for ch in ("unit", "enroute_unit")}, omitted_short_values=omitted)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dictionary", type=Path, required=True, help="工作 strings.yml")
    parser.add_argument("--record", action="store_true", help="只更新本目录的 d1-replay.json")
    args = parser.parse_args()
    result = replay(args.dictionary.read_bytes())
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    evidence = HERE / "d1-replay.json"
    if args.record:
        evidence.write_bytes(data)
    paint.require(evidence.read_bytes() == data, "D1 回放与已存证据有字节差异")
    for scale, result in result["supplemental"].items():
        changed = result["changed_and_findings"]
        pairs = sum(bool(row["new_issues"]) for row in changed)
        print(f"{scale}% 内部画布补测 {result['measured_pairs']} 对，较旧基线新增风险 {pairs} 对")
