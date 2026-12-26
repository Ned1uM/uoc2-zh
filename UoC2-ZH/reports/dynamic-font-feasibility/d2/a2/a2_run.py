"""Rebuild the Alpha 1 comparison and replay the Alpha 2 resources while mounted."""
import argparse
import json
from pathlib import Path
from unittest.mock import patch

import a2_type as current
import a2_baseline
import a2_mount
import a2_identity
import a2_gaps
import a2_legend
import a2_report
import a2_readability
import a2_sidepaint
import d2_paint
import d2_run as one
from d2_metrics import Raster, SCALES, pixels
from d1_paint import require

HERE = Path(__file__).resolve().parent


def build(rt, work, rows, wheel, prior):
    # Reproduce the reference without shipping the game's fonts or loading
    # a second enhancement in the package namespace.
    files, old, previous, _ = one.build(rt, rows, wheel)
    references = work / "references"
    references.mkdir()
    for p, field in current.A1.items():
        blob = old[field.family]
        require(one.digest(blob) == prior["fonts"][p]["sha256"], f"A1 face differs: {p}")
        files["old_"+p] = references / field.filename
        files["old_"+p].write_bytes(blob)
    fonts = current.deadlines(files, rows)
    for slot, field in current.SIDE.items():
        files[slot] = references / field.filename
        files[slot].write_bytes(fonts[field.family])
    with Raster(rt, files) as raster:
        chosen = current.select(raster, rows)
        padded = {p: sorted(s for s in chosen[p]
                            if any(raster.padded(f.weight, pixels(f.base, k), s) for k in SCALES))
                  for p, f in current.FIELDS.items()}
    for p, field in current.FIELDS.items():
        require(chosen[p].keys() <= previous[p].keys(), f"Newly compressed title: {p}")
        if p == "description":
            require(chosen[p] == previous[p], "Description targets changed")
            fonts[field.family] = old[field.family]
        else:
            fonts[field.family] = current.titles(rt, files["Bold"], p, chosen[p], padded[p])
        print("A2", p, len(chosen[p]), one.digest(fonts[field.family])[:12])
    return files, fonts, chosen, padded


def run(base_zip, wheel):
    prior = a2_baseline.load()
    for path, sha in one.INPUTS.items():
        one.corpus.pinned(one.GAME / "_packages/base" / path, sha)
    one.corpus.pinned(wheel, one.WHEEL_SHA)
    one.d1.load_fonttools(wheel)
    cases, rows, extra, audit = one.samples(base_zip)
    dictionary = one.corpus.load_dictionary(base_zip)
    report = dict(prototype="D2 Alpha 2", live_game_tested=False, reference_scale=150, inventory=audit,
                  controls=one.controls(dictionary, cases), wheel_sha256=one.WHEEL_SHA)
    output = {}
    with (one.d1.paint.scratch_space() as work, one.roster.isolated_runtime(work, one.roster.historical()),
          one.d1.paint.runtime() as rt):
        files, fonts, selected, padding = build(rt, work, rows + extra, wheel, prior)
        report["scratch_space_prefix"] = padding

        def mounted(paths, unit):
            report["fonts"] = {}
            for panel, field in current.ALL.items():
                path = Path(paths.font_dir_abs(field.filename))
                raw = fonts[field.family]
                require(path.read_bytes() == raw, f"Unexpected mounted file: {panel}")
                report["fonts"][panel] = dict(a2_identity.validate(files[field.weight], raw, field.family),
                                              file_bytes=len(raw))
                files[panel] = path
            report["shared"] = a2_sidepaint.verify(rt, paths, rows)
            with Raster(rt, files) as raster:
                report["legend"] = a2_legend.verify(raster, dictionary)
                report["ink_gaps"] = a2_gaps.verify(raster, rows)
                report["widths"], output["a2-widths.csv"] = a2_report.analyze(raster, rows, extra, selected, prior)
                report["readability"] = stats = a2_readability.evaluate(raster, rows)
                body = stats["titles"]
                require(body["width"]["narrower"] == body["ink_height"]["shorter"] == 0 and
                        body["original_pixels_restored"] > 0 and body["a2"]["below_75"] < body["a1"]["below_75"],
                        "Expected wider names and restored masks without loss of ink height")
                print("Titles", body["width"], "restored", body["original_pixels_restored"])
                report["pixels"] = one.coverage(raster, rows + extra, selected, one.CONTROLS, padding)
                print("Body raster and near-miss checks passed")
                report["vertical"] = vertical = one.vertical(raster, cases + one.counted_pairs(cases, extra))
                print("Vertical pairs", vertical["unique_pairs"])
                from a2_board import board
                output["a2-comparison.png"] = board(raster, cases)
            # Only change the list of expected font identities for the duration
            # of this probe. The native checks and underlying data are identical.
            with patch.object(d2_paint, "FIELDS", current.FIELDS):
                report["native_paint"] = d2_paint.verify(rt, paths, rows, selected)
            print("All native D2 draws verified. Replaying D1.")
            report["d1"] = one.replay(rt, work, base_zip, paths, unit)

        report["isolation"] = a2_mount.verify(one.GAME, base_zip, one.ZIP, fonts, on_mounted=mounted)
    report = json.loads(json.dumps(report))
    report["baseline"] = a2_baseline.compare(report)
    report["artifacts_sha256"] = {k: one.digest(v) for k, v in output.items()}
    output["a2.json"] = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=one.corpus.DEFAULT_ARCHIVE)
    parser.add_argument("--wheel", type=Path, default=one.WHEEL)
    parser.add_argument("--record", action="store_true", help="Refresh offline evidence after verification")
    args = parser.parse_args()
    for name, raw in run(args.base.resolve(), args.wheel.resolve()).items():
        path = HERE / name
        if args.record:
            path.write_bytes(raw)
        require(path.read_bytes() == raw, f"Rebuilt evidence differs: {name}")
        print(name, one.digest(raw))
    print("D2 Alpha 2 offline verification complete.")
