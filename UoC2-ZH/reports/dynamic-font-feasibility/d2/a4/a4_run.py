"""Build and measure Alpha 4 inside a disposable package tree. No game launch."""
import argparse
import json
from pathlib import Path

import a4_type as current
import a4_baseline
import a4_board
import a4_identity
import a4_ink
import a4_mount
import a4_native_headers
import a4_nord
import a4_report
import a4_score_geometry
import a4_sharing
import a4_strike
import a4_titles
import a3_paint
import a3_resources
import a2_legend
import d2_run as one
from d1_paint import require
from d2_metrics import Raster, SCALES

HERE = Path(__file__).resolve().parent


def _check_mount(rt, paths, fields):
    require(set(fields) == set(one.FIELDS), "Missing body field")
    for panel, field in fields.items():
        stock = one.FIELDS[panel]
        sheet = "score" if panel == "score" else "objective"
        require((field.base, field.style, field.weight) == (stock.base, stock.style, stock.weight)
                and field.family == a4_mount.D2[sheet+"."+field.style], "Body style differs: "+panel)
    files = {Path(paths.font_dir_abs(a4_mount.filename(name))).resolve(strict=True)
             for name in a4_mount.FAMILIES}
    require(len(files) == 4, "Each of the four A4 faces must resolve independently")
    for sheet, padding in a4_mount.PADDINGS.items():
        _, raw = rt.iso.load_style(paths, sheet+".yml")
        require(raw["side_padding"] == padding, "Incorrect sheet margin")
        for slot, family in a4_mount.D2.items():
            section, prop = slot.split(".")
            if section == sheet:
                require(raw[prop]["font_family"] == family, "Incorrect style: "+slot)


def body_paint(rt, paths, rows, selected):
    # Preserve the A3 probe's real font draws and edge cases but bind A4's eight slots.
    paint = a3_paint._private(Path(a3_paint.__file__))
    paint.a3_mount = a4_mount
    paint._check_mount = _check_mount
    return paint.verify(rt, paths, rows, selected, current.FIELDS)


def compare(old, report):
    for key in ("inventory", "controls", "shared", "native_paint", "legend", "vertical", "d1",
                "reference_scale", "wheel_sha256", "live_game_tested"):
        require(report[key] == old[key], "Unexpected change to "+key)
    require(old["pixels"]["body"] == report["pixels"]["body"], "Run or control coverage changed")
    iso = report["isolation"]
    for key in ("build", "base_zip_sha256", "d1_zip_sha256", "styles_checked", "mounted_callback",
                "d1_unchanged", "withdrawn", "live_game_tested"):
        require(iso[key] == old["isolation"][key], "Cold load mismatch: "+key)
    expected_changes = {key+".font_family" for key in a4_mount.D2} | {
        sheet+".side_padding" for sheet in a4_mount.PADDINGS}
    require(iso["d1_version"] == "v1.0.0" and iso["base_version"] == "v1.5.3"
            and len(iso["sheet_changes"]) == len(expected_changes)
            and set(iso["sheet_changes"]) == expected_changes,
            "Unexpected active pair or sheet scope")
    for state, entry in iso["states"].items():
        expected = 8 if state == "d1_d2" else 12
        require(entry["score_side_padding"] == entry["objective_side_padding"] == expected,
                "Incorrect margins in "+state)
    for scale in map(str, SCALES):
        header = report["headers"]["scales"][scale]
        require("subtitle_overlap" in header and header["objective"]["titles"] == 269
                and header["objective"]["unchanged"] == 268
                and header["objective"]["mounted"]["outside_frame"] == 0,
                "Missing or changed header regression at "+scale)
        require(report["geometry"]["scales"][scale]["legend"]["checked_highlights"] == 292,
                "Incomplete legend coverage at "+scale)
    for panel, field in current.FIELDS.items():
        meta = report["fonts"][panel]
        require(meta["sha256"] == iso["added_sha256"]["assets/fonts/"+field.filename],
                "Font did not come from checked mount")
        for key in ("source_sha256", "codepoints", "weight", "license_preserved", "uvs_entries",
                    "deadline_labels", "retained_metrics", "line_metrics_preserved"):
            require(meta[key] == old["fonts"][panel][key], f"Font coverage changed: {panel}.{key}")
    return dict(archive_sha256=a4_baseline.REPORT_SHA256, widths_sha256=a4_baseline.WIDTHS_SHA256,
                d1_equal=True, legend_masks_equal=True, bonus_vertical_equal=True)


def resources(ref, fonts):
    old = ref["resources"]["a3"]
    new = a3_resources._sizes({field.filename: fonts[field.family] for field in current.FIELDS.values()},
                               {a4_mount.filename(family) for family in a4_mount.FAMILIES})
    delta = new["raw_bytes"]-old["raw_bytes"]
    require(new["count"] == old["count"] == 4 and delta < 65536, "Unexpected A4 font cost")
    return dict(a3_raw_bytes=old["raw_bytes"], change_bytes=delta, a4=new)


def measured(rt, files, rows, extra, selected, padded, titles, dictionary, result, out, ref):
    with Raster(rt, files) as raster:
        result["legend"] = a2_legend.verify(raster, dictionary)
        result["sharing"] = a4_sharing.verify(raster, rows, titles, dictionary)
        result["nordland"] = a4_nord.verify(raster)
        result["ink"] = a4_ink.verify(raster)
        result["strike"] = a4_strike.verify(raster, rows)
        result["ink_gaps"] = a4_report.verify_gaps(raster, rows)
        out["a4-comparison.png"] = a4_board.board(raster, rows, result)
        print("Shared headers, Nordland and score strikethrough checked")
        result["widths"], out["a4-widths.csv"] = a4_report.analyze(raster, rows, extra, selected, ref)
        result["pixels"] = dict(body=one.coverage(raster, rows+extra, selected, one.CONTROLS, padded))
        print("Counters, side runs, neighboring strings and all row masks checked")


def run(base_zip, wheel, cache=None):
    ref = a4_baseline.load()
    for path, digest in one.INPUTS.items():
        one.corpus.pinned(one.GAME / "_packages/base" / path, digest)
    one.corpus.pinned(wheel, one.WHEEL_SHA)
    one.d1.load_fonttools(wheel)
    cases, rows, extra, inventory = one.samples(base_zip)
    words = one.corpus.load_dictionary(base_zip)
    titles = a4_titles.titles(words)
    result = dict(prototype="D2 Alpha 4", reference_scale=150, live_game_tested=False,
                  inventory=inventory, controls=one.controls(words, cases), wheel_sha256=one.WHEEL_SHA,
                  scenarios=dict(records=len(titles), keys=len({t["key"] for t in titles}),
                                 names=len({t["name"] for t in titles}), locales_sha256=a4_titles.LOCALES_SHA256,
                                 labels_sha256=a4_titles.LABELS_SHA256))
    out = {}
    print("Corpus:", len(titles), "scenario sources,", len(rows), "rows,", len(extra), "supplements")
    with (one.d1.paint.scratch_space() as work, one.roster.isolated_runtime(work, one.roster.historical()),
          one.d1.paint.runtime() as rt):
        files = a4_baseline.reference_files(rt, work, rows, extra, cache, wheel=wheel)
        fonts, selected, padded = current.build(rt, files, rows, extra, titles)
        result["resources"] = resources(ref, fonts)

        def mounted(paths, unit):
            result["fonts"] = {}
            for panel, field in current.FIELDS.items():
                path = Path(paths.font_dir_abs(field.filename))
                binary = fonts[field.family]
                require(path.read_bytes() == binary, "Loader selected different font: "+panel)
                result["fonts"][panel] = a4_identity.validate(files[field.weight], binary, field.family)
                files[panel] = path
            for alias, panel in current.SHARED.items():
                files[alias] = files[panel]
            print("Mounted four validated fonts")
            result["geometry"] = a4_score_geometry.verify(rt, paths)
            result["headers"] = a4_native_headers.verify(rt, paths, titles, current.HEADER_SET)
            result["shared"], result["native_paint"] = body_paint(rt, paths, rows, selected)
            print("Native layouts and painted headings checked")
            measured(rt, files, rows, extra, selected, padded, titles, words, result, out, ref)
            with Raster(rt, files) as raster:
                result["vertical"] = one.vertical(raster, cases+one.counted_pairs(cases, extra))
            print("Replaying D1 with Alpha 4")
            result["d1"] = one.replay(rt, work, base_zip, paths, unit)

        result["isolation"] = a4_mount.verify(one.GAME, base_zip, a4_mount.D1_ZIP, fonts, on_mounted=mounted)
    result = json.loads(json.dumps(result))
    result["baseline"] = compare(ref, result)
    result["artifacts_sha256"] = {k: one.digest(blob) for k, blob in out.items()}
    out["a4.json"] = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=one.corpus.DEFAULT_ARCHIVE)
    parser.add_argument("--wheel", type=Path, default=one.WHEEL)
    parser.add_argument("--reference-dir", type=Path, help="Read four SHA-verified A3 references")
    parser.add_argument("--record", action="store_true", help="Save only after all checks pass")
    args = parser.parse_args()
    for name, blob in run(args.base.resolve(), args.wheel.resolve(), args.reference_dir).items():
        path = HERE / name
        if args.record:
            path.write_bytes(blob)
        require(path.read_bytes() == blob, "Unexpected evidence: "+name)
        print(name, one.digest(blob))
    print("D2 Alpha 4 offline replay verified.")
