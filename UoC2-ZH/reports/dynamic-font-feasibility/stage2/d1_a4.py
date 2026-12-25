"""Rebuild and independently reload the Alpha 4 two-line and baseline trial package."""
import argparse
from collections import Counter
import csv
from io import StringIO
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_a3 as previous
import d1_a3_double as double
import d1_a3_reinforcement as menu
import d1_a4_font as font
import d1_a4_marker as marker
import d1_a4_proof as proof
import d1_a4_select as select
import d1_a4_sheet as sheet
import d1_paint as paint
import d1_profiles as profiles
import d1_serif as ab
import d1_serif_alpha as prior
import d1_serif_fit as fit
import d1_serif_font as base
import d1_serif_package as package
import d1_serif_security as guards
from d1_paint import require

EDITION = package.A4
ARCHIVE = EDITION.name + ".zip"
REPORT = "d1-a4.json"
POSITIONS = "d1-a4-positions.csv"
SCALES = select.SCALES


def check_pairs(rt, active, data, lines, breaks, revisions, audit):
    gaps = {s: [] for s in SCALES}
    with paint.painter(rt, active[0]) as draw:
        for n in breaks:
            title = data.titles[n]
            for s in SCALES:
                at = data.layouts[s]["title_anchor_after_shadow"][0], EDITION.unit_h*s//100
                style = active[1]["unit_font"]
                record, canvas = draw(style, title, s, at)
                _, plain = draw(paint.without_shadow(style), title, s, at)
                require(not record["prefixed_space"], "Unexpected double-line prefix")
                gaps[s].append(double.verify_surface(record, canvas, plain))
    top_long = [n for n in breaks if audit[data.titles[n]]["widths"][0] > audit[data.titles[n]]["widths"][1]]
    return dict(whole_names=len(lines), changed=sorted(revisions), upper_longer=len(top_long),
                exceptions=sorted(set(breaks)-set(top_long)),
                exact_outline_commands=sum(r["commands"] for r in audit.values()),
                min_punctuation_gap_units=min(r["punctuation_gap"] for r in audit.values()
                                              if r["punctuation_gap"] is not None),
                min_body_gap={str(s): min(gaps[s]) for s in SCALES})


def positions(chosen, offsets, breaks):
    table = StringIO()
    writer = csv.writer(table, lineterminator="\n")
    fields = ("top", "bottom", "frame", "subtitle", "marker", "hits", "pixels")
    writer.writerow(["n", "y_placement", *(f"{key}_{scale}" for scale in SCALES for key in fields)])
    for n, ((_, _, text), rows) in sorted(chosen.items()):
        writer.writerow([n, offsets[text], *(x for r in rows for x in
                            (r.bounds[1], r.bounds[3], r.margin, r.subtitle, r.marker, r.hits, r.pixels))])
    levels = {}
    for name, ids in (("regular", [n for n, (p, _) in chosen.items() if p[0] == 22]),
                      ("scaled", [n for n, (p, _) in chosen.items() if p[0] < 22 and n not in breaks]),
                      ("paired", breaks)):
        levels[name] = dict(Counter(offsets[chosen[n][0][2]] for n in ids))
    return table.getvalue().encode(), levels


def outputs(rt, work, source, data, control, generated, selection, emblems, *,
            edition=EDITION, build=font.build, audit_lines=None, compare=sheet.compare,
            sample_ids=sheet.KINDS, extra_inputs=(), extra=None, tracking=None, archive_options=None,
            paired=None, extra_artifacts=None, extra_boundary=()):
    """Share the same isolated archive and raster checks across baseline-positioned editions."""
    number = {package.A4: 4, package.A5: 5, package.A6: 6, package.A7: 7}[edition]
    version = f"D1 Alpha {number}"
    archive = edition.name + ".zip"
    report_name = f"d1-a{number}.json"
    chosen, breaks, revisions, plans, lines, offsets = selection
    face, state, aliases = build(control, plans, lines, offsets)
    print("Font", ab.sha(face), len(state.variants), len(lines), flush=True)
    with base._open(source) as original, base._open(face) as final:
        require(base._cmap_signature(original) == base._cmap_signature(final), "Changed cmap or UVS")
        glyphs = final["maxp"].numGlyphs
        require(glyphs == 63035+len(state.variants)+len(lines)+1, "Wrong glyph budget")
        points = len(final.getBestCmap())
        uvs = sum(len(v) for t in final["cmap"].tables if t.format == 14 for v in t.uvsDict.values())
        for key in ("hmtx", "vmtx"):
            require(all(original[key][g] == final[key][g] for g in final.getBestCmap().values()),
                    f"Changed mapped metrics in {key}")
    blob = package.make_zip(face, edition=edition)
    require(blob == package.make_zip(face, edition=edition), "Irreproducible ZIP")
    with prior.staging() as isolated:
        audit = package.verify_zip(rt, isolated, blob, edition=edition,
                                   dictionary=None if paired is None else paired.raw)
        active = package.open_enabled(rt, isolated, edition=edition)
        path = Path(active[0].font_dir_abs(Path(edition.font).name))
        actual = path.read_bytes()
        require(path == isolated / "user" / edition.name / edition.font and actual == face,
                "Unexpected mounted font")
        geometry = (double.audit(actual, lines, aliases, descent=font.DESCENT) if audit_lines is None
                    else audit_lines(actual, lines, aliases, plans))
        spacing = check_pairs(rt, active, data, lines, breaks, revisions, geometry)
        tooltip = menu.proof(rt, active=active[1])
        case = tooltip["cases"][0]["internal"]
        require(case["title_anchor_after_shadow"] == [472, 2*edition.unit_h] and case["title_font_size_px"] == 44
                and case["title_font_family_yaml"] == edition.family, "Wrong reinforcement binding")
        pngs, samples = compare(rt, work, data, active, chosen)
        layout, _ = prior.measure_archive(rt, *active, data, chosen, {}, set(), {}, edition=edition,
                                          scales=SCALES, samples=sample_ids, two_lines=breaks,
                                          inactive_markers=frozenset(emblems["inactive_markers"]),
                                          fingerprint=select.fingerprint, **(archive_options or {}))
        # Compare every scaled variant with its source outline. Verify the actual
        # GSUB and GPOS separately against unconditional direct glyph runs.
        ab.visual_reference(actual, state, plans, compound=aliases)
        checks = proof.check_pixels(rt, source, control, actual, data.titles, plans, state, offsets,
                                    generated=generated, tracking=tracking, extra_boundary=extra_boundary)
        print("Raster checks", checks["22"], flush=True)
        restored, sheets, _, mounted = package.new_context(rt, isolated, False, edition=edition)
        require(sheets["unit"] == data.unit and mounted == [package.BASE_PACKAGE], "Withdrawal failure")
        before_paths, before_unit = paint.isolated(rt, work)

        def sample(paths, unit):
            return prior.snapshot(rt, paths, unit, data, ab.FONT, ids=sample_ids, scales=SCALES,
                                  anchor_y=unit["unit_h"])[1]

        require(sample(restored, sheets["unit"]) == sample(before_paths, before_unit),
                "Withdrawal changed sample pixels")
        profiles.check_assets(rt, data)
    csv_bytes, levels = positions(chosen, offsets, breaks)
    stats = dict(titles=len(chosen), retained=len(chosen), short=0, two_lines=len(lines),
                 full_size=sum(p[0] == 22 for p, _ in chosen.values()),
                 full_size_halt=sum(p[:2] == (22, True) for p, _ in chosen.values()),
                 tiers=dict(Counter(p[0] for p, _ in chosen.values())), variants=len(state.variants),
                 blank=int(bool(state.blank)), glyphs=glyphs, available=65535-glyphs, codepoints=points,
                 uvs=uvs, rules=len(plans), generated_rules=len(generated),
                 prefix_rules=sum(t.startswith(" ") for t in plans), placements=levels)
    _, stable = rt.iso.check_baseline()
    base_package = stable if paired is None else paired.fingerprint()
    artifacts = {**pngs, f"d1-a{number}-positions.csv": csv_bytes, **(extra_artifacts or {})}
    report = prior.dump(dict(build=25892462, channel=version, base=base_package["version"], source=ab.UPSTREAM,
                             source_sha256=ab.sha(source), subset_sha256=ab.sha(control), fonttools="4.69.1",
                             harfbuzz="8.1.1", live=False, installed=False, cold_withdrawal=True,
                             selection=stats, layout=layout, package=audit, checks=checks,
                             tooltip=tooltip, two_lines=spacing, marker_scope=emblems, comparison=samples,
                             artifacts={n: ab.sha(b) for n, b in artifacts.items()},
                             inputs={n: ab.sha((HERE/n).read_bytes()) for n in
                                     (select.BREAKS, previous.BREAKS, previous.SELECTED, "d1-layout.json",
                                      "d1-roster.json", "../../../release/d1-alpha3/manifest.json", *extra_inputs)},
                             **(extra or {})))
    manifest = prior.dump(dict(build=25892462, version=version, channel="alpha", live_game_tested=False,
                               language="chi", automatic_language_isolation=False, base_version=base_package["version"],
                               base_zip_sha256=base_package["zip_sha256"], archive=archive, zip_sha256=ab.sha(blob),
                               files_sha256=audit["files_sha256"], report_sha256=ab.sha(report),
                               report="../../reports/dynamic-font-feasibility/stage2/"+report_name,
                               **({} if paired is None else {"base_yaml_sha256": base_package["yaml_sha256"]})))
    print("Selection", stats, flush=True)
    return {**{HERE/n: b for n, b in artifacts.items()}, HERE/report_name: report,
            edition.release/"manifest.json": manifest, edition.release/archive: blob}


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
        emblems = marker.proof(rt, data)
        require(emblems["inactive_markers"] == [11236], "Unexpected campaign emblem exception")
        control = font.subset(source)
        generated = guards.generated(rt, data)
        selected = select.select(rt, work, data, control, generated, frozenset(emblems["inactive_markers"]))
        print("Fitted", Counter(selected[-1].values()), flush=True)
        files = outputs(rt, work, source, data, control, generated, selected, emblems)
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
