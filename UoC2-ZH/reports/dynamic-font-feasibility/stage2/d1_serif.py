"""D1 Alpha 2 A/B. Offline original/subset/exact-title comparison, no game entry point."""
import argparse
from contextlib import ExitStack
import ctypes as ct
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from urllib.request import urlopen

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_alpha_coverage as aux
import d1_alpha_package as alpha1
import d1_context as ctx
import d1_paint as paint
from d1_paint import require

FONT = "NotoSerifCJKsc-Bold.otf"
UPSTREAM = "https://raw.githubusercontent.com/notofonts/noto-cjk/32a5844539f2e348ed36b44e990f9b06d7fb89fe/" + FONT
SOURCE = "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b"
IDS = (15007, 15830, 11865, 11866, 10798)
SCALES = (100, 150)
# A single baseline for every title, independent of the font's physical pixel size.
Y = 14
PLANS = {11865: (19, True), 11866: (16, True), 10798: (14, True)}
PUNCT = frozenset("“”（）")


def sha(blob):
    return sha256(blob).hexdigest()


def inputs(rt, path):
    """Pin both the public source and the two local comparison versions."""
    if path:
        source = path.read_bytes()
    else:
        with urlopen(UPSTREAM, timeout=60) as upstream:
            source = upstream.read(25_000_000)
    require(sha(source) == SOURCE and (rt.p.FONT_DIR / FONT).read_bytes() == source,
            "Use Noto Serif CJK SC Bold 1.001 from the pinned release")
    trial = HERE.parents[2] / "release/d1-alpha1"
    manifest = json.loads((trial / "manifest.json").read_bytes())
    zip_bytes = (trial / manifest["archive"]).read_bytes()
    require(sha(zip_bytes) == manifest["zip_sha256"], "Alpha 1 ZIP mismatch")
    blob = alpha1.read_zip(zip_bytes)[alpha1.FONT]
    require(sha(blob) == manifest["files_sha256"][alpha1.FONT], "Alpha 1 font mismatch")
    data = json.loads((HERE.parents[2] / "translation_status.json").read_bytes())
    records = {r["n"]: r["text"] for r in data["entries"]}
    roster = json.loads((HERE / "d1-roster.json").read_bytes())
    titles = {int(n): records[int(n)] for n in roster["pairs"]}
    require(len(titles) == len(set(titles.values())) == 5392 and
            len(set("".join(titles.values()))) == 662, "Changed roster")
    return source, blob, titles


def visual_reference(target, state, rules, *, compound=None):
    """Bypass GSUB via unambiguous, test-only code points for each expected outline."""
    from fontTools.ttLib import TTFont
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.misc.roundTools import otRound
    points = {}
    words = {}
    with TTFont(BytesIO(target), lazy=True, recalcBBoxes=False, recalcTimestamp=False) as face:
        face.setGlyphOrder(list(state.glyph_order))
        source = face.getBestCmap()
        for text, plan in rules.items():
            if compound and text in compound:
                cp = points.setdefault(compound[text], 0xe000 + len(points))
                require(cp not in source and cp <= 0xf8ff, "Conflicting compound reference")
                words[text] = chr(cp)
                continue
            size, half = plan[:2]
            display = plan[2] if len(plan) == 3 else text
            expected = []
            for i, ch in enumerate(display):
                base = source[ord(ch)]
                compact = half and ch in PUNCT
                if (size == 22 and not compact) or (i == 0 and ch == " "):
                    expected.append(ch)
                    continue
                alternate = state.variants[base, size, compact]
                cp = points.setdefault(alternate, 0xe000 + len(points))
                require(cp not in source and cp <= 0xf8ff, "Test mapping collides with a source character")
                expected.append(chr(cp))
            words[text] = "".join(expected)
        # A different Unicode sequence and no substitution lookup at all. Preserve GPOS.
        del face["GSUB"]
        for table in face["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap.update({cp: glyph for glyph, cp in points.items()})
        out = BytesIO()
        face.save(out, reorderTables=False)
    # Perform geometry checks on the actual serialized target, without editing it.
    with TTFont(BytesIO(target), lazy=True) as face:
        cff = face["CFF "].cff.topDictIndex[0]
        pivot = 380  # design centre of the pinned 1000-unit SC em, from -120 to 880
        for (base, size, compact), alternate in state.variants.items():
            a, b = cff.CharStrings[base], cff.CharStrings[alternate]
            original, trial = BoundsPen(None), BoundsPen(None)
            a.draw(original)
            b.draw(trial)
            require(b.width == face["hmtx"][alternate][0] == otRound(a.width*size/22),
                    "CharString advance disagrees with hmtx")
            if original.bounds is None:
                require(trial.bounds is None and base == source[32], "Unexpected empty outline")
                continue
            for j, (old, new) in enumerate(zip(original.bounds, trial.bounds, strict=True)):
                center = pivot if j % 2 else 0
                require(abs((old-center)*size/22+center-new) <= 1, "Nonuniform scale or displaced glyph")
            if compact:
                mark = ("“", "（")
                delta = otRound(-500*size/22)
                shift = delta if any(source[ord(ch)] == base for ch in mark) else 0
                require(state.positioning[alternate] == (shift, delta), "Unexpected punctuation metrics")
    return out.getvalue(), words


def check_pixels(rt, source, subset, target, titles, rules, witness, sizes=(22, 33), generated=()):
    """Compare full SDL surfaces, not just advance widths. No layout fitting in this pass."""
    from d1_replay import fallback_words
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    version = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(v) for v in version))
    require([v.value for v in version] == [8, 1, 1], "Changed shaping library")
    extras = set(aux.SECURITY_TITLES + aux.TACTICAL_TITLES) | set(fallback_words()[0])
    extras.update(("第21装甲师 A-17", "第9联队（临时）", "北非 3/4", "第10挪威警卫队",
                   "A军级集群", "玩家自定义部队", "第27步兵旅 j", " ".join(map(chr, range(32, 127)))))
    if generated:
        extras.update(("第100意大利社会共和国警卫队", "第100捷克斯洛伐克警卫队"))
    registered = extras.intersection(rules)
    require(registered <= set(aux.TACTICAL_TITLES) | set(generated), "Unexpected auxiliary substitution")
    extras.difference_update(registered)
    guards = set()
    for title in rules:
        for extra in ("A", "第", "军", " ", "  ", "\u00a0", "\u0378", "j"):
            guards.update((extra + title, title + extra))
        guards.update((title * 2, title[:-1], title[1:], title[:len(title)//2], title[len(title)//2:]))
    # A prefix or suffix can itself be another registered full name (or a bearing alias).
    # All positive runs, including those nested cases, are verified against the direct face.
    nested = guards.intersection(rules)
    guards.difference_update(nested)
    # U+00A0 and U+0020 share CID 1 in the source. Test each actual collision
    # against the corresponding registered run, separately from the negatives.
    equivalents = {t: t.replace("\u00a0", " ") for t in guards
                   if "\u00a0" in t and t.replace("\u00a0", " ") in rules}
    guards.difference_update(equivalents)
    report = {}
    for px in sizes:
        with ExitStack() as stack:
            base, plain, mixed = [stack.enter_context(ctx.font_handle(sdl, ttf, data, px))
                                 for data in (source, subset, target)]
            h = sha256()
            for n, title in sorted(titles.items()):
                upstream = draw(base, title)
                require(upstream == draw(plain, title), f"Subset pixel drift at {n}/{px}")
                same = upstream == draw(mixed, title)
                require(same == (title not in rules), f"Wrong match at {n}/{px}")
                h.update(f"{n} {len(upstream[0])} {len(upstream)}\n".encode())
                h.update(b"".join(upstream))
            for text in sorted(guards | extras):
                require(draw(base, text) == draw(plain, text) == draw(mixed, text),
                        f"Unintended change at {px} px for {text!r}")
            for alias, canonical in equivalents.items():
                require(draw(base, alias) == draw(base, canonical) and
                        draw(mixed, alias) == draw(mixed, canonical), f"Unverified space alias {alias!r}")
            direct = stack.enter_context(ctx.font_handle(sdl, ttf, witness[0], px))
            for title, reference in witness[1].items():
                require(draw(mixed, title) == draw(direct, reference), f"Wrong outline sequence {title}/{px}")
            for n in IDS:
                short = titles[IDS[0]]
                first = draw(mixed, short)
                ctx.measured(ttf, draw, mixed, titles[n])
                require(first == draw(mixed, short) == draw(base, short), "Stale title after switch")
            aliases = {}
            for char, other in (("人", "\u2f08"), ("马", "\u2ee2")):
                canonical = titles[10798]
                alternative = canonical.replace(char, other)
                require(draw(base, alternative) == draw(base, canonical), "Changed cmap alias")
                aliases[f"U+{ord(other):04X}"] = draw(mixed, alternative) == draw(mixed, canonical)
            target_count = len(set(titles.values()).intersection(rules))
            report[str(px)] = dict(subset_equal=len(titles), original_pixels_sha256=h.hexdigest(),
                                   untouched=len(titles)-target_count, targeted=target_count,
                                   boundary_variants=len(guards), auxiliary=len(extras), switches=len(IDS),
                                   direct_reference_equal=len(witness[1]), same_glyph_aliases=aliases)
            if nested:
                report[str(px)]["nested_positives"] = len(nested)
            if equivalents:
                report[str(px)]["equivalent_spaces"] = len(equivalents)
            if registered:
                report[str(px)]["registered_tactical"] = sorted(registered.intersection(aux.TACTICAL_TITLES))
            if generated:
                report[str(px)]["registered_generated"] = len(generated)
    return report


def draw_set(rt, work, geo, titles, label, blob, y=Y):
    """Only a local isolated search path is exposed, even for the already installed Alpha 1."""
    family = "Serif" + label if blob else None
    paths, unit = paint.isolated(rt, work, family, blob)
    name = family + "-Bold.ttf" if family else FONT
    path = Path(paths.font_dir_abs(name))
    if family:
        require(path.is_relative_to(work) and rt.p.sha(path) == sha(blob), "Wrong temporary face")
    else:
        require(path == rt.p.FONT_DIR / FONT and rt.p.sha(path) == SOURCE, "Wrong original face")
    images, results = {}, {}
    with paint.painter(rt, paths) as render:
        for scale in SCALES:
            x = geo.layouts[scale]["title_anchor_after_shadow"][0]
            at = (x, y * scale // 100)
            style = unit["unit_font"]
            for n in IDS:
                rec, image = render(style, titles[n], scale, at)
                body, raw_image = render(paint.without_shadow(style), titles[n], scale, at)
                require(rec["font"] == name and rec["px"] == 22*scale//100
                        and not rec["missing"] and not rec["prefixed_space"], f"Unexpected paint {n}")
                r = rec["rect"]
                require(rec["painted_rect"] == body["painted_rect"] == [r[k] for k in ("x","y","w","h")],
                        f"Layout and paint disagree at {n}")
                metrics = geo.check(n, scale, image, raw_image)
                require(list(metrics["ink_bounds"]) == rec["ink"]["bounds"], "Incorrect mask extent")
                images[n, scale] = (at, image)
                results.setdefault(str(n), {})[str(scale)] = dict(
                    width=r["w"], sha256=rec["ink"]["sha256"], **metrics)
    return results, images


def compare(sets, control, changed):
    for n in IDS:
        for scale in SCALES:
            a, b = (table[str(n)][str(scale)] for table in (sets, control))
            require((a == b) == (n not in changed), f"Unexpected rendered difference for {n}/{scale}")


def scan(rt, geo, titles, control):
    """Optional Kasserine-only diagnostics. No saved output or changes to the roster."""
    import d1_serif_font as font
    candidates = {}
    for step in range(22, 13, -1):
        rule = {titles[n]: (step, True) for n in IDS[2:]}
        if step < 22:
            rule[titles[15830]] = (step, False)
        candidates[step] = rule
    state = font.expand(control, candidates.values())
    for step, rule in candidates.items():
        blob = font.compile_plans(state, rule)
        for y in (14, 18):
            with paint.scratch_space() as work:
                values, _ = draw_set(rt, work, geo, titles, "Scan", blob, y)
            for n in IDS[1:]:
                print(step, y, n, *(tuple(r[k] for k in ("width", "top_margin", "model_intrusion_px",
                                                          "model_strong_hits", "body_pixels", "subtitle_gap", "marker_gap"))
                                      for r in values[str(n)].values()), flush=True)


def experiment(rt, work, geo, titles, source, alpha, control):
    import d1_serif_font as font
    from d1_serif_sheet import board
    rules = {titles[n]: plan for n, plan in PLANS.items()}
    plain_rules = {text: (step, False) for text, (step, _) in rules.items() if step < 22}
    reduced = font.build(control, plain_rules)
    state = font.expand(control, [rules])
    target = font.compile_plans(state, rules)
    print("Mixed font", sha(target), flush=True)
    reference = visual_reference(target, state, rules)
    checks = check_pixels(rt, source, control, target, titles, rules, reference)
    print("Raster comparisons", checks, flush=True)
    groups = {"base": None, "subset": control, "alpha1": alpha, "full": reduced,
              "selected": target, "restored": None}
    results, images = {}, {}
    for name, data in groups.items():
        results[name], images[name] = draw_set(rt, work, geo, titles, name, data)
    compare(results["base"], results["subset"], set())
    compare(results["base"], results["restored"], set())
    compare(results["base"], results["selected"], set(PLANS))
    compare(results["full"], results["selected"], {n for n, (_, half) in PLANS.items() if half})
    for n in IDS:
        for k, row in results["selected"][str(n)].items():
            require(row["fits_without_model"] and min(row["left_margin"], row["top_margin"],
                    row["subtitle_gap"], row["marker_gap"]) >= int(k)//50,
                    f"Non-model layout conflict {n}/{k}: {row}")
    # Compare actual historical y positions separately from the normalized contact sheet.
    anchors = {}
    for tag, height, data in (("original", 28, None), ("alpha1", 18, alpha), ("candidate", 18, target)):
        table, _ = draw_set(rt, work, geo, titles, "Y"+tag, data, height)
        anchors[tag] = dict(y=height, samples={n: [[r["top_margin"], r["subtitle_gap"],
                              r["marker_gap"], r["model_strong_hits"]] for r in rows.values()]
                              for n, rows in table.items()})
    # A wider proposal may clear the frame but still touch a campaign emblem.
    # The two alternate sizes are experiments, not extra rules in the selected face.
    n = 10798
    variants = {f"{tag}{step}": {titles[n]: (step, compact)} for step in (18, 16)
                for tag, compact in (("full", False), ("half", True))}
    extra = font.expand(control, variants.values())
    comparisons = {}
    for tag, plan in variants.items():
        blob = font.compile_plans(extra, plan)
        results[tag], images[tag] = draw_set(rt, work, geo, titles, tag, blob)
        compare(results["base"], results[tag], {n})
        comparisons[tag] = dict(sha256=sha(blob), measurements=results[tag][str(n)])
    final, _ = draw_set(rt, work, geo, titles, "exit", None)
    compare(final, results["base"], set())
    pngs = {f"d1-serif-{scale}.png": board(rt, scale, IDS, PLANS, images, results) for scale in SCALES}
    from fontTools.ttLib import TTFont
    inventory = {}
    for name, data in (("original", source), ("subset", control), ("full", reduced), ("selected", target)):
        with TTFont(BytesIO(data), lazy=True) as face:
            cmap = face.getBestCmap()
            if name == "original":
                original = cmap
            require(original == cmap, "Changed Unicode to CID mapping")
            inventory[name] = dict(sha256=sha(data), glyphs=face["maxp"].numGlyphs, cmap=len(cmap))
    report = dict(build=25892462, stable="v1.5.1", live=False, installed=False, language="chi",
                  stage="D1 Alpha 2 A/B", source=UPSTREAM, fonts=inventory, alpha1_sha256=sha(alpha),
                  title_y=Y, scales=list(SCALES), checks=checks, restored=True,
                  anchor_controls=anchors, additional_10798=comparisons,
                  anchor_columns=["top_margin", "subtitle_gap", "marker_gap", "model_strong_hits"],
                  harfbuzz="8.1.1", fonttools="4.69.1",
                  cases={n: dict(geo.cases[n], design=PLANS.get(n, (22, False))[0],
                                 halt=PLANS.get(n, (22, False))[1]) for n in IDS},
                  results={k: results[k] for k in ("base", "alpha1", "full", "selected")},
                  images={name: sha(blob) for name, blob in pngs.items()})
    return {**pngs, "d1-serif.json": (json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True)
                                     + "\n").encode()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", type=Path)
    src.add_argument("--fetch", action="store_true")
    job = parser.add_mutually_exclusive_group()
    job.add_argument("--scan", action="store_true")
    job.add_argument("--record", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wheel.resolve()))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use the verified FontTools version")
    import d1_serif_font as font
    import d1_serif_geometry as geometry
    with paint.runtime() as rt, paint.scratch_space() as work:
        source, alpha, titles = inputs(rt, args.source)
        paths, unit = paint.isolated(rt, work)
        geo = geometry.collect(rt, paths, unit)
        require(set(geo.cases) == set(IDS), "Missing scenario input")
        require(all(geo.cases[n]["title"] == titles[n] for n in IDS), "Name and roster differ")
        control = font.subset(source)
        print("Unscaled subset", sha(control), flush=True)
        if args.scan:
            return scan(rt, geo, titles, control)
        files = experiment(rt, work, geo, titles, source, alpha, control)
    for name, blob in files.items():
        path = HERE / name
        require(path.resolve() == path and path.parent == HERE and not path.is_symlink(), "Unsafe output")
        if args.record:
            path.write_bytes(blob)
        else:
            require(blob == path.read_bytes(), "Archived result differs: " + name)
        print(name, sha(blob))


if __name__ == "__main__":
    main()
