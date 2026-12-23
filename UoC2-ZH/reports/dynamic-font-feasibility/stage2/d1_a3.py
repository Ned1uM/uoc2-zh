"""Build D1 Alpha 3 from the original font and verify the isolated, reloaded archive."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_a3_double as double
import d1_a3_font as font
import d1_a3_reinforcement as menu
import d1_a3_select as select
import d1_paint as paint
import d1_profiles as profiles
import d1_serif as ab
import d1_serif_alpha as prior
import d1_serif_fit as fit
import d1_serif_font as base
import d1_serif_package as package
import d1_serif_security as guards
from d1_paint import require

EDITION = package.A3
ARCHIVE = EDITION.name + ".zip"
FACE = Path(EDITION.font).name
BREAKS = "d1-a3-lines.csv"
REPORT = "d1-a3.json"
SELECTED = "d1-a3-selected.csv"
SCALES = select.SCALES
SAMPLES = (*ab.IDS, 10375, 10386, 10645, 11236, 11323, 13243, 15405, 15349)


def read_breaks(titles):
    breaks = {}
    with (HERE / BREAKS).open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["n"])
            pair = row["first"], row["second"]
            require(n not in breaks and "".join(pair) == titles[n], f"Wrong title or duplicate {n}")
            breaks[n] = pair
    return breaks


def selection(rt, work, data, control, generated, single):
    best, failed = single
    breaks = read_breaks(data.titles)
    require(set(failed) == set(breaks) and not best.keys() & failed.keys(),
            "Review the two-line list against all single-line failures")
    paired, gaps = select.paired(rt, work, data, control, generated, breaks)
    for n, (plan, rows) in paired.items():
        require(fit.fits(rows, scales=SCALES) and not fit.fits(failed[n][1], scales=SCALES),
                f"Review line break or single-line fallback at {n}")
    chosen = {**best, **paired}
    require(set(chosen) == set(data.titles) and
            all(p[2] == data.titles[n] for n, (p, _) in chosen.items()), "Incomplete roster or display edit")
    return chosen, breaks, gaps


def compile_face(data, control, generated, chosen, breaks):
    titles = data.titles
    plans = fit.compile_rules(titles, chosen)
    require(not generated.keys() & plans.keys() and
            not {p[2] for p in generated.values()} & set(titles.values()), "Guard collision")
    plans.update(generated)
    lines = {titles[n]: row for n, row in breaks.items()}
    face, state, aliases = select.build(control, plans, lines)
    print("Font", ab.sha(face), len(state.variants), len(lines), flush=True)
    return face, state, aliases, plans, lines


def check_pairs(rt, active, data, actual, lines, aliases, gaps):
    audit = double.audit(actual, lines, aliases)
    minimum = min(row["punctuation_gap"] for row in audit.values() if row["punctuation_gap"] is not None)
    with paint.painter(rt, active[0]) as draw:
        for n, spacing in gaps.items():
            found = [select.inspect_lines(draw, data, data.titles[n], active[1]["unit_font"], s)
                     for s in SCALES]
            require(found == spacing, f"Line spacing changed at {n}")
    return dict(whole_names=len(lines), exact_outline_commands=sum(r["commands"] for r in audit.values()),
                min_punctuation_gap_units=minimum,
                min_body_gap={str(s): min(r[i] for r in gaps.values()) for i, s in enumerate(SCALES)})


def charts(rt, work, data, active, chosen, breaks):
    from d1_serif_sheet import board
    a2 = (package.RELEASE / prior.ARCHIVE).read_bytes()
    manifest = json.loads((package.RELEASE / "manifest.json").read_bytes())
    require(ab.sha(a2) == manifest["zip_sha256"], "Unexpected Alpha 2 comparison archive")
    older = package.read_zip(a2)[package.FONT]
    images, results = {}, {}
    for tag, args, name in (("base", paint.isolated(rt, work), ab.FONT),
                            ("alpha1", paint.isolated(rt, work, "PriorSerif", older), "PriorSerif-Bold.ttf"),
                            ("selected", active, FACE)):
        images[tag], results[tag] = prior.snapshot(rt, *args, data, name, ids=SAMPLES, scales=SCALES)
    for n in SAMPLES:
        for scale, r in zip(SCALES, chosen[n][1], strict=True):
            require(results["selected"][str(n)][str(scale)]["sha256"] == r.digest,
                    f"Sample drifted from verified title {n}")
    plans = {n: chosen[n][0][:2] for n in SAMPLES}
    return {f"d1-a3-{s}.png": board(rt, s, SAMPLES, plans, images, results, shortened={}, paired=breaks)
            for s in SCALES}


def previous(rt, work, data, chosen):
    """Re-evaluate A2 against the new offscreen case using the same masks and raster path."""
    old = package.read_zip((package.RELEASE / prior.ARCHIVE).read_bytes())[package.FONT]
    paths, unit = paint.isolated(rt, work, "PriorLayout", old)
    fail, hit, marker = [], [], []
    size = {n: 22 for n in data.titles}
    with (HERE / prior.DECISIONS).open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            size[int(row["n"])] = int(row["size"])
    with paint.painter(rt, paths) as render:
        for n, title in sorted(data.titles.items()):
            r = fit.measure(render, data, n, title, unit["unit_font"], "PriorLayout-Bold.ttf", 200)
            if not r.ok(200):
                fail.append(n)
                if r.hits * 100 > r.pixels * fit.LIMIT:
                    hit.append(n)
                if r.marker < 4:
                    marker.append(n)
    short = prior.short_names(data.titles)
    return dict(tooltip_failed=fail, over_model=len(hit), near_marker=len(marker),
                restored=len(short), larger_unchanged_spelling=sum(chosen[n][0][0] > size[n]
                                                                  for n in size if n not in short),
                smaller_unchanged_spelling=sum(chosen[n][0][0] < size[n] for n in size if n not in short))


def outputs(rt, work, source, data, control, generated, selected):
    chosen, breaks, gaps = selected
    face, state, aliases, plans, lines = compile_face(data, control, generated, chosen, breaks)
    with base._open(source) as original, base._open(face) as final:
        require(base._cmap_signature(original) == base._cmap_signature(final), "Changed cmap or UVS")
        glyphs = final["maxp"].numGlyphs
        require(glyphs == 65535-font.CAPACITY+len(state.variants)+len(lines)+1, "Wrong glyph budget")
        points = len(final.getBestCmap())
        uvs = sum(len(v) for t in final["cmap"].tables if t.format == 14 for v in t.uvsDict.values())
    blob = package.make_zip(face, edition=EDITION)
    require(blob == package.make_zip(face, edition=EDITION), "Irreproducible ZIP")
    with prior.staging() as isolated:
        audit = package.verify_zip(rt, isolated, blob, edition=EDITION)
        active = package.open_enabled(rt, isolated, edition=EDITION)
        path = Path(active[0].font_dir_abs(FACE))
        actual = path.read_bytes()
        require(path == isolated / "user" / EDITION.name / EDITION.font and actual == face,
                "Unexpected mounted font")
        spacing = check_pairs(rt, active, data, actual, lines, aliases, gaps)
        proof = menu.proof(rt, active=active[1])
        case = proof["cases"][0]["internal"]
        require(case["title_anchor_after_shadow"] == [472, 2*ab.Y] and case["title_font_size_px"] == 44
                and case["title_font_family_yaml"] == EDITION.family, "Wrong reinforcement binding")
        witness = ab.visual_reference(actual, state, plans, compound=aliases)
        checks = ab.check_pixels(rt, source, control, actual, data.titles, plans, witness, (22, 33, 44), generated)
        print("Raster checks", checks["22"], flush=True)
        layout, csv_bytes = prior.measure_archive(rt, *active, data, chosen, {}, set(), {}, edition=EDITION,
                                                  scales=SCALES, samples=SAMPLES, two_lines=breaks)
        pngs = charts(rt, work, data, active, chosen, breaks)
        restored, sheets, _, mounted = package.new_context(rt, isolated, False, edition=EDITION)
        require(sheets["unit"] == data.unit and mounted == [package.BASE_PACKAGE], "Withdrawal failure")
        before_paths, before_unit = paint.isolated(rt, work)
        def sample(paths, unit):
            return prior.snapshot(rt, paths, unit, data, ab.FONT, ids=SAMPLES, scales=SCALES)[1]
        require(sample(restored, sheets["unit"]) == sample(before_paths, before_unit),
                "Withdrawal changed sample pixels")
        profiles.check_assets(rt, data)
    previous_stats = previous(rt, work, data, chosen)
    stats = dict(titles=len(chosen), retained=len(chosen), short=0, two_lines=len(lines),
                 full_size_unmodified=sum(p == (22, False, data.titles[n]) for n, (p, _) in chosen.items()),
                 full_size_halt=sum(p[:2] == (22, True) for p, _ in chosen.values()),
                 tiers=dict(Counter(p[0] for p, _ in chosen.values())), variants=len(state.variants),
                 blank=int(bool(state.blank)), glyphs=glyphs, available=65535-glyphs, codepoints=points,
                 uvs=uvs, rules=len(plans), generated_rules=len(generated),
                 prefix_rules=sum(t.startswith(" ") for t in plans))
    _, stable = rt.iso.check_baseline()
    artifacts = {**pngs, SELECTED: csv_bytes}
    report = prior.dump(dict(build=25892462, channel="D1 Alpha 3", base="v1.5.1", source=ab.UPSTREAM,
                            source_sha256=ab.sha(source), subset_sha256=ab.sha(control), fonttools="4.69.1",
                            harfbuzz="8.1.1", live=False, installed=False, cold_withdrawal=True,
                            selection=stats, layout=layout, package=audit, checks=checks,
                            tooltip=proof, alpha2_comparison=previous_stats, two_lines=spacing,
                            artifacts={n: ab.sha(b) for n, b in artifacts.items()},
                            inputs={n: ab.sha((HERE/n).read_bytes()) for n in
                                    (BREAKS, prior.DECISIONS, prior.NAMES, "d1-layout.json", "d1-roster.json")}))
    manifest = prior.dump(dict(build=25892462, version="D1 Alpha 3", channel="alpha", live_game_tested=False,
                               language="chi", automatic_language_isolation=False, base_version="v1.5.1",
                               base_zip_sha256=stable["zip_sha256"], archive=ARCHIVE, zip_sha256=ab.sha(blob),
                               files_sha256=audit["files_sha256"], report_sha256=ab.sha(report),
                               report="../../reports/dynamic-font-feasibility/stage2/"+REPORT))
    print("Selection", stats, flush=True)
    return {**{HERE/n: b for n, b in artifacts.items()}, HERE/REPORT: report,
            EDITION.release/"manifest.json": manifest, EDITION.release/ARCHIVE: blob}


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
        source, _, titles = ab.inputs(rt, args.source)
        data = fit.load(rt, work, titles, layouts=menu.layouts(rt))
        control = font.subset(source)
        generated = guards.generated(rt, data)
        single = select.singles(rt, work, data, control, titles, "Full")
        selected = selection(rt, work, data, control, generated, single)
        files = outputs(rt, work, source, data, control, generated, selected)
    for path, blob in files.items():
        require(path.resolve() == path and path.parent in (HERE, EDITION.release)
                and not path.is_symlink(), "Unsafe output path")
        if args.record:
            path.write_bytes(blob)
        else:
            require(path.read_bytes() == blob, f"Archived output differs at {path.name}")
        print(path.name, ab.sha(blob))


if __name__ == "__main__":
    main()
