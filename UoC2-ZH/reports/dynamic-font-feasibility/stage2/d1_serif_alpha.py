"""Rebuild and independently verify the D1 Alpha 2 archive. Never load the user's package tree."""
import argparse
from collections import Counter
from contextlib import contextmanager
import csv
from dataclasses import replace
from io import StringIO
import json
from pathlib import Path
import re
import shutil
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_paint as paint
import d1_profiles as profiles
import d1_serif as ab
import d1_serif_fit as fit
import d1_serif_font as base
import d1_serif_package as package
import d1_serif_roster_font as font
import d1_serif_security as security
from d1_paint import require

SAMPLES = (*ab.IDS, 10375, 10386, 10845, 13243, 11323, 15349)
REPORT = "d1-serif-alpha.json"
NAMES = "d1-serif-names.csv"
DECISIONS = "d1-serif-selected.csv"
ARCHIVE = package.PACKAGE + ".zip"


def dump(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


@contextmanager
def staging():
    work = HERE / (".serif-pkg-" + uuid4().hex)
    work.mkdir()
    try:
        yield work
    finally:
        package.check_work(work)
        shutil.rmtree(work)


def identifiers(text):
    """An explicit range is allowed only when it represents the same consecutive numbers."""
    match = re.fullmatch(r"梅塔克萨斯防线（(\d+)–(\d+)）", text)
    if match:
        a, b = map(int, match.groups())
        require(1 <= a < b <= 19, "Invalid fort range")
        return [str(n) for n in range(a, b+1)]
    return sorted(re.findall(r"\d+", text), key=int)


def normalized(text):
    return "".join(ch for ch in text if ch.isalnum()).casefold()


def short_names(titles):
    short = {}
    used = {normalized(t) for t in titles.values()}
    with (HERE / NAMES).open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n, text, display = int(row["n"]), row["original"], row["display"]
            require(n not in short and text == titles[n] and row["reason"] and text != display and
                    display.strip() == display and 0 < len(display) <= len(text), f"Bad display row {n}")
            require(identifiers(text) == identifiers(display), f"Lost identifier {n}")
            for status in ("残部", "主力", "缺编", "战斗群", "快速", "部分兵力"):
                replacement = "一部" if status == "部分兵力" else status
                require(status not in text or replacement in display, f"Lost status {n}")
            key = normalized(display)
            # Punctuation-only edits may keep their own normalized form but no other one's.
            if key == normalized(text):
                require(sum(normalized(t) == key for t in titles.values()) == 1, f"Ambiguous name {n}")
            else:
                require(key not in used, f"New name collision at {n}")
            used.add(key)
            short[n] = display
    return short


def snapshot(rt, paths, unit, data, name, *, ids=SAMPLES, scales=fit.SCALES, anchor_y=ab.Y):
    images, results = {}, {}
    with paint.painter(rt, paths) as render:
        for n in ids:
            results[str(n)] = {}
            for scale in scales:
                layout = data.layouts[scale]
                at = (layout["title_anchor_after_shadow"][0], anchor_y*scale//100)
                record, image = render(unit["unit_font"], data.titles[n], scale, at)
                require(record["font"] == name and not record["missing"], "Wrong sample font")
                images[n, scale] = at, image
                bounds = record["ink"]["bounds"]
                results[str(n)][str(scale)] = dict(width=record["painted_rect"][2], ink_bounds=bounds,
                                                   left_margin=bounds[0]-layout["border"],
                                                   sha256=record["ink"]["sha256"])
    return images, results


def charts(rt, work, data, alpha1, active, chosen, short):
    from d1_serif_sheet import board
    images, results = {}, {}
    for tag, args, name in (("base", paint.isolated(rt, work), ab.FONT),
                            ("alpha1", paint.isolated(rt, work, "OldSerifTest", alpha1), "OldSerifTest-Bold.ttf"),
                            ("selected", active, Path(package.FONT).name)):
        images[tag], results[tag] = snapshot(rt, *args, data, name)
    for n in SAMPLES:
        for scale, r in zip(fit.SCALES, chosen[n][1], strict=True):
            require(results["selected"][str(n)][str(scale)]["sha256"] == r.digest,
                    f"Sample drifted from verified title {n}")
    plans = {n: chosen[n][0][:2] for n in SAMPLES}
    pngs = {f"d1-serif-alpha-{s}.png": board(rt, s, SAMPLES, plans, images, results, shortened=short)
            for s in fit.SCALES}
    return pngs


def auxiliary(render, data, unit, *, edition=package.A2, scales=fit.SCALES,
              single_limit=fit.LIMIT, model_limit=None):
    from d1_replay import fallback_words
    groups = dict(fallback=sorted(fallback_words()[0]), generated=ab.aux.SECURITY_TITLES,
                  tactical=ab.aux.TACTICAL_TITLES)
    report = {}
    anchor_y = unit["unit_h"]
    for group, words in groups.items():
        over = {}
        for text in words:
            for scale, layout in data.layouts.items():
                at = (layout["title_anchor_after_shadow"][0], anchor_y*scale//100)
                row, _ = render(unit["unit_font"], text, scale, at)
                require(not row["missing"] and row["font"] == Path(edition.font).name, "Bad auxiliary font")
                if row["ink"]["bounds"][0] < layout["border"]:
                    over.setdefault(text, []).append(scale)
        report[group] = dict(count=len(words), outside_left_edge=over)
    report["generated_range"] = security.check(render, data, unit["unit_font"], Path(edition.font).name,
                                               scales=scales, anchor_y=anchor_y, single_limit=single_limit,
                                               model_limit=model_limit)
    return report


def measure_archive(rt, paths, unit, data, chosen, original, moved, short, *,
                    edition=package.A2, scales=fit.SCALES, samples=SAMPLES, two_lines=(),
                    inactive_markers=frozenset(), fingerprint=None, single_limit=fit.LIMIT, model_limit=None):
    direct = {(n, t) for n, types in data.direct.items() for t in types}
    conditional = {(n, t) for n, types in data.conditional.items() for t in types}
    anchor_y = unit["unit_h"]
    require(inactive_markers <= data.titles.keys(), "Unknown title in inactive marker set")
    by_scale, evidence = {}, StringIO()
    writer = csv.writer(evidence, lineterminator="\n")
    fields = ["width", "margin", "subtitle", "marker", "model", "strong_hits", "strong_pixels", "worst_type"]
    writer.writerow(["n", "size", "half", "short", "two_lines" if two_lines else "neighbor", "prefix",
                     *(f"{f}_{s}" for s in scales for f in fields)])
    measured = {}
    with paint.painter(rt, paths) as draw:
        for scale in scales:
            seen, intersect = set(), set()
            fractions = []
            coverage = []
            def audit(n, s, kind, model, subgap, count, pixels):
                require(scale == s and (n, kind) not in seen, "Duplicate pair")
                limit = fit.LIMIT if n in two_lines else single_limit
                require(subgap >= scale//50 and count*100 <= limit*pixels, f"Pair conflict {n}/{kind}")
                if model_limit is not None and n not in two_lines:
                    area = data.areas[kind, scale]
                    require(count*100 <= model_limit*area, f"Model coverage {n}/{kind}/{scale}")
                    coverage.append((count/area, n, kind, count, area))
                seen.add((n, kind))
                if count:
                    intersect.add((n, kind))
                fractions.append((count/pixels, n, kind))

            rows, active_gaps, inactive_gaps = [], [], {}
            for n, title in sorted(data.titles.items()):
                r = fit.measure(draw, data, n, title, unit["unit_font"], Path(edition.font).name, scale, audit,
                                anchor_y=anchor_y, fingerprint=fingerprint)
                expected = chosen[n][1][scales.index(scale)]
                require(r == expected, f"Archive vs uniform-tier drift at {n}/{scale}: {r} != {expected}")
                if n in inactive_markers:
                    inactive_gaps[str(n)] = r.marker
                    accepted = replace(r, marker=999).ok(scale)
                else:
                    active_gaps.append(r.marker)
                    accepted = r.ok(scale, fit.LIMIT if n in two_lines else single_limit)
                require(accepted, f"Layout failure at {n}/{scale}")
                measured.setdefault(n, []).append(r)
                rows.append(r)
            require(seen == direct | conditional, "Missing pair or stale roster")
            by_scale[str(scale)] = dict(
                titles=len(rows), direct=len(seen & direct), conditional=len(seen & conditional),
                with_prefix=sum(r.prefix for r in rows), min_frame=min(r.margin for r in rows),
                min_anchor=min(r.anchor for r in rows), min_subtitle=min(r.subtitle for r in rows),
                min_marker=min(active_gaps), max_width=max(r.width for r in rows),
                model_strong_titles=sum(bool(r.hits) for r in rows), model_strong_pairs=len(intersect),
                max_model_fraction=max(fractions), strong_over_10_percent=sum(t[0] > .10 for t in fractions),
                composite_sha256=ab.sha("".join(r.digest for r in rows).encode()))
            if inactive_gaps:
                by_scale[str(scale)]["inactive_markers"] = inactive_gaps
            if coverage:
                by_scale[str(scale)]["max_single_model_coverage"] = max(coverage)
                by_scale[str(scale)]["tested_single_pairs"] = len(coverage)
                by_scale[str(scale)]["sample_model_coverage"] = sorted(
                    (n, kind, hits, area) for _, n, kind, hits, area in coverage if n in samples)
            print("Archive", scale, by_scale[str(scale)], flush=True)
        extra = auxiliary(draw, data, unit, edition=edition, scales=scales,
                          single_limit=single_limit, model_limit=model_limit)

    for n, rows in measured.items():
        size, half, spelling = chosen[n][0]
        if size == 22 and not half and n not in short:
            continue
        writer.writerow([n, size, int(half), int(n in short), int(n in (two_lines or moved)), int(any(r.prefix for r in rows)),
                         *(value for r in rows for value in (r.width, r.margin, r.subtitle, r.marker, r.model,
                                                             r.hits, r.pixels, r.kind))])
    sample = {str(n): dict(text=data.titles[n], display=chosen[n][0][2], size=chosen[n][0][0],
                           half=chosen[n][0][1], widths=[r.width for r in measured[n]]) for n in samples}
    for a, b in ((10379, 10375), (10848, 10845)):
        require(data.aliases[a] == b, f"Changed Wadi alias {a}")
    require(chosen[10375][0][2] != chosen[10386][0][2], "Ambiguous Wadi title")
    layout = dict(scales=by_scale, samples=sample, auxiliary=extra, types=len(data.resources),
                  portraits=data.distinct_images, threshold_percent=fit.LIMIT, unit_h=unit["unit_h"],
                  short_only_model=sum(fit.fits(original[n][1], 100, scales=scales) for n in short))
    if model_limit is not None:
        layout["threshold_percent"] = dict(single_ink=single_limit, single_model=model_limit,
                                           double_ink=fit.LIMIT)
    return layout, evidence.getvalue().encode()


def outputs(rt, work, source, alpha1, titles, data, control, selection):
    chosen, original, moved, before = selection
    short = short_names(titles)
    plans = fit.compile_rules(titles, chosen)
    generated = security.generated(rt, data)
    require(not set(p[2] for p in generated.values()) & {p[2] for p, _ in chosen.values()},
            "Generated display collides with roster")
    plans.update(generated)
    state = font.expand(control, [plans])
    face = font.compile_plans(state, plans)
    with base._open(source) as prior, base._open(face) as final:
        require(base._cmap_signature(prior) == base._cmap_signature(final), "Changed cmap or UVS")
        glyphs = final["maxp"].numGlyphs
        points = len(final.getBestCmap())
        uvs = sum(len(items) for t in final["cmap"].tables if t.format == 14 for items in t.uvsDict.values())
    print("Packaged face", glyphs, ab.sha(face), flush=True)
    blob = package.make_zip(face)
    require(blob == package.make_zip(face), "Irreproducible ZIP")
    with staging() as isolated:
        audit = package.verify_zip(rt, isolated, blob)
        active = package.open_enabled(rt, isolated)
        path = Path(active[0].font_dir_abs(Path(package.FONT).name))
        require(path == isolated/"user"/package.PACKAGE/package.FONT and path.read_bytes() == face,
                "Wrong font on active path")
        actual = path.read_bytes()
        witness = ab.visual_reference(actual, state, plans)
        checks = ab.check_pixels(rt, source, control, actual, titles, plans, witness, (22, 33, 44), generated)
        print("Raster checks", checks["22"], flush=True)
        layout, csv_bytes = measure_archive(rt, *active, data, chosen, original, moved, short)
        pngs = charts(rt, work, data, alpha1, active, chosen, short)
        restored, sheets, _, mounted = package.new_context(rt, isolated, False)
        require(sheets["unit"] == data.unit and mounted == [package.BASE_PACKAGE], "Withdrawal failure")
        before_paths, before_unit = paint.isolated(rt, work)
        require(snapshot(rt, restored, sheets["unit"], data, ab.FONT)[1] ==
                snapshot(rt, before_paths, before_unit, data, ab.FONT)[1], "Withdrawal changed sample pixels")
        profiles.check_assets(rt, data)

    _, stable = rt.iso.check_baseline()
    stats = dict(titles=len(titles), retained=len(titles)-len(short), short=len(short),
                 punctuation_only_edits=sum(normalized(titles[n]) == normalized(t) for n, t in short.items()),
                 full_size_unmodified=sum(p == (22, False, titles[n]) for n, (p, _) in chosen.items()),
                 full_size_halt=sum(p[:2] == (22, True) for p, rows in chosen.values()),
                 tiers=dict(Counter(p[0] for p, _ in chosen.values())), adjacent=len(moved),
                 variants_before=before, variants=len(state.variants), blank=int(bool(state.blank)),
                 glyphs=glyphs, available=65535-glyphs, codepoints=points, uvs=uvs,
                 rules=len(plans), generated_rules=len(generated), prefix_rules=sum(t.startswith(" ") for t in plans))
    artifacts = {**pngs, DECISIONS: csv_bytes}
    report = dump(dict(build=25892462, channel="D1 Alpha 2", base="v1.5.1", source=ab.UPSTREAM,
                       source_sha256=ab.sha(source), subset_sha256=ab.sha(control), fonttools="4.69.1",
                       harfbuzz="8.1.1", live=False, installed=False, cold_withdrawal=True,
                       selection=stats, layout=layout, package=audit, checks=checks,
                       artifacts={n: ab.sha(b) for n, b in artifacts.items()},
                       inputs={n: ab.sha((HERE/n).read_bytes()) for n in (NAMES, "d1-layout.json", "d1-roster.json")}))
    manifest = dump(dict(build=25892462, version="D1 Alpha 2", channel="alpha", live_game_tested=False,
                         language="chi", automatic_language_isolation=False, base_version="v1.5.1",
                         base_zip_sha256=stable["zip_sha256"], archive=ARCHIVE, zip_sha256=ab.sha(blob),
                         files_sha256=audit["files_sha256"], report_sha256=ab.sha(report),
                         report="../../reports/dynamic-font-feasibility/stage2/"+REPORT))
    print("Selection", stats, flush=True)
    return {**{HERE/n: b for n, b in artifacts.items()}, HERE/REPORT: report,
            package.RELEASE/"manifest.json": manifest, package.RELEASE/ARCHIVE: blob}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--record", action="store_true")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", type=Path)
    src.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wheel.resolve()))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use the verified FontTools version")
    with paint.runtime() as rt, paint.scratch_space() as work:
        source, alpha1, titles = ab.inputs(rt, args.source)
        data = fit.load(rt, work, titles)
        control = font.subset(source)
        with base._open(control) as plain:
            budget = 65535 - plain["maxp"].numGlyphs
        selection = fit.select(rt, work, data, control, short_names(titles), budget,
                               security.generated(rt, data).values())
        files = outputs(rt, work, source, alpha1, titles, data, control, selection)
    for path, blob in files.items():
        require(path.resolve() == path and path.parent in (HERE, package.RELEASE)
                and not path.is_symlink(), "Unsafe output path")
        if args.record:
            path.write_bytes(blob)
        else:
            require(path.read_bytes() == blob, f"Archived output differs at {path.name}")
        print(path.name, ab.sha(blob))


if __name__ == "__main__":
    main()
