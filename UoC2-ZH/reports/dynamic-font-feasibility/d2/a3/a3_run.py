"""Rebuild Alpha 3 and verify its four real faces under the native cold loader."""
import argparse
import json
from pathlib import Path

import a3_type as current
import a3_baseline
import a3_edges
import a3_extremes
import a3_gaps
import a3_geometry
import a3_identity
import a3_mount
import a3_nord
import a3_paint
import a3_report
import a3_resources
import a3_sharing
import a2_legend
import a2_run as two
import d2_run as one
from d1_paint import require
from d2_metrics import Raster, SCALES

HERE = Path(__file__).resolve().parent


def references(rt, work, rows, wheel, prior, cache):
    """A cache is optional. Check every A2 font against its archived digest before opening."""
    if cache is None:
        _, archive, _, _ = two.build(rt, work, rows, wheel, two.a2_baseline.load())
    else:
        archive = {f.family: one.corpus.pinned(cache / f.filename, prior["fonts"][p]["sha256"])
                   for p, f in two.current.ALL.items()}
    files = {"Bold": rt.p.FONT_DIR / "NotoSerifCJKsc-Bold.otf",
             "Regular": rt.p.FONT_DIR / "NotoSerifCJKsc-Regular.otf",
             "Sans": rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf"}
    folder = work / "alpha2"
    folder.mkdir()
    for panel, field in two.current.ALL.items():
        blob = archive[field.family]
        require(one.digest(blob) == prior["fonts"][panel]["sha256"], f"Changed A2 face: {panel}")
        files["old_"+panel] = folder / field.filename
        files["old_"+panel].write_bytes(blob)
    return files, {f.filename: archive[f.family] for f in two.current.ALL.values()}


def check_masks(raster, rows, extra, selected, padded):
    # Include all real body runs, their strike states and adjacent counterexamples.
    # Exercise every current count 0..999 on both versions, not only the selected runs.
    matched = one.coverage(raster, rows + extra, selected, one.CONTROLS, padded)
    controls = {}
    names = sorted({s["name"] for s in extra})
    for scale in SCALES:
        px = 14*scale//100
        for text in names:
            require(raster.bitmap("description", px, text) == raster.bitmap("old_description", px, text),
                    f"Shared face changed a generated description: {text}")
        controls[str(scale)] = len(names)
    return dict(body=matched, extra_identical_to_a2=controls)


def run(base_zip, wheel, cache=None):
    prior = a3_baseline.load()
    for path, digest in one.INPUTS.items():
        one.corpus.pinned(one.GAME / "_packages/base" / path, digest)
    one.corpus.pinned(wheel, one.WHEEL_SHA)
    one.d1.load_fonttools(wheel)
    cases, rows, extra, audit = one.samples(base_zip)
    dictionary = one.corpus.load_dictionary(base_zip)
    report = dict(prototype="D2 Alpha 3", live_game_tested=False, reference_scale=150,
                  inventory=audit, controls=one.controls(dictionary, cases), wheel_sha256=one.WHEEL_SHA)
    output = {}
    with (one.d1.paint.scratch_space() as work, one.roster.isolated_runtime(work, one.roster.historical()),
          one.d1.paint.runtime() as rt):
        files, old = references(rt, work, rows + extra, wheel, prior, cache)
        fonts, selected, padded = current.build(rt, files, rows, extra)
        new = {f.filename: fonts[f.family] for f in current.FIELDS.values()}
        report["resources"] = a3_resources.measure(old, new)
        del old
        require(report["resources"]["saved"]["raw_bytes"] > 0, "D2 resource budget did not improve")
        print("Resources:", report["resources"]["saved"])

        def mounted(paths, unit):
            report["fonts"] = {}
            for panel, field in current.FIELDS.items():
                path = Path(paths.font_dir_abs(field.filename))
                blob = fonts[field.family]
                require(path.read_bytes() == blob, f"Unexpected file for {panel}")
                report["fonts"][panel] = dict(a3_identity.validate(files[field.weight], blob, field.family),
                                              file_bytes=len(blob))
                files[panel] = path
            for alias, panel in current.SHARED.items():
                files[alias] = files[panel]
            report["geometry"] = a3_geometry.verify(rt, paths)
            report["shared"], report["native_paint"] = a3_paint.verify(rt, paths, rows, selected, current.FIELDS)
            with Raster(rt, files) as raster:
                report["legend"] = a2_legend.verify(raster, dictionary)
                report["sharing"] = a3_sharing.verify(raster, rows, selected)
                report["ink_gaps"] = a3_gaps.verify(raster, rows)
                report["extremes"] = a3_extremes.verify(raster, rows)
                report["letter_spacing"] = a3_edges.verify(raster)
                report["nordland"] = a3_nord.verify(raster)
                report["readability"] = a3_report.readability(raster, rows)
                report["widths"], output["a3-widths.csv"] = a3_report.analyze(raster, rows, extra, selected, prior)
                focus = report["extremes"]["summary"]
                require(focus["wider"] == focus["greater_alpha_mass"] == 10 and not focus["newly_below_75"],
                        "Extremely narrow titles did not improve as expected")
                print("Replayed shared fields and ten focus titles:", focus)
                report["pixels"] = check_masks(raster, rows, extra, selected, padded)
                print("Whole-run, counter and non-target pixels verified")
                report["vertical"] = one.vertical(raster, cases + one.counted_pairs(cases, extra))
                from a3_board import board
                output["a3-comparison.png"] = board(raster, cases, report)
            print("Replaying D1 under the four mounted D2 faces")
            report["d1"] = one.replay(rt, work, base_zip, paths, unit)

        report["isolation"] = a3_mount.verify(one.GAME, base_zip, one.ZIP, fonts, on_mounted=mounted)
    report = json.loads(json.dumps(report))
    report["baseline"] = a3_baseline.compare(report)
    report["artifacts_sha256"] = {k: one.digest(v) for k, v in output.items()}
    output["a3.json"] = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=one.corpus.DEFAULT_ARCHIVE)
    parser.add_argument("--wheel", type=Path, default=one.WHEEL)
    parser.add_argument("--reference-dir", type=Path, help="Optional local directory of six SHA-pinned A2 fonts")
    parser.add_argument("--record", action="store_true", help="Write evidence only after a complete replay")
    args = parser.parse_args()
    for name, blob in run(args.base.resolve(), args.wheel.resolve(), args.reference_dir).items():
        target = HERE / name
        if args.record:
            target.write_bytes(blob)
        require(target.read_bytes() == blob, f"Rebuilt evidence differs: {name}")
        print(name, one.digest(blob))
    print("D2 Alpha 3 offline verification complete.")
