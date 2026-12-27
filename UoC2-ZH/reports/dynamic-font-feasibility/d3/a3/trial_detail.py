"""Repeat all Alpha 2 HQ, CP, bonus and adjacent-view checks from the actual Alpha 3 ZIP."""
from zipfile import ZipFile

import trial
from trial import check, digest, pinned, inputs, FONT, CSS
import d3_a2 as previous
import a2_raster
import d3_roster
import d3_run
from d3_font import Fonts

REPORT = trial.HERE / "render.json"


def compare(game, base, wheel):
    meta, ref, source = inputs.inputs(game, base, wheel)
    audit_meta, files = trial.audit(base)
    check(meta == audit_meta, "Stable pair changed")
    old, _ = trial.references()
    css, derived = files[CSS], files[FONT]
    rerun = dict(css=inputs.css_scope(game, css), font=a2_raster.inspect_font(source, derived))
    raw, rerun["roster"] = d3_roster.collect(game, base)
    rows, rerun["references"] = d3_run._evidence(raw)
    with Fonts(game) as font:
        counts, stats, targets = a2_raster.inventory(game, font, rows, ref)
    check(targets == {k: v["source_width_150"] for k, v in old["designs"].items()},
          "Changed roster, widths or title set")
    rerun["designs"] = old["designs"]
    images = previous.detail(game, base, css, source, derived, rows, counts, stats, targets, ref, rerun)
    for key, record in rerun.items():
        check(previous.encoded(record) == previous.encoded(old[key]), "Changed Alpha 2 section: " + key)
    expected = old["artifacts_sha256"]
    check(set(images) == set(expected) - {"regression.json", "hq_sheet_chi.css"}, "Missing output")
    for name, data in images.items():
        check(data == pinned(trial.A2 / name, expected[name]), "Image or table drift: " + name)
    with ZipFile(trial.ARCHIVE) as archive, ZipFile(inputs.STABLE) as original:
        def packed(z, key):
            return z.getinfo(trial.rc.ROOT + "/" + key).compress_size
        size = inputs.size_report(source, derived, css)
        check(size == old["sizes"] and size["derived_deflate9"] == packed(archive, FONT)
              and size["css_deflate9"] == packed(archive, CSS), "Wrong compression parameters")
        extra = packed(archive, trial.README) - packed(original, trial.README)
        check(size["projected_zip"] + extra == trial.ARCHIVE.stat().st_size,
              "Archive size changed beyond the instruction sheet")
    after = trial.audit(base)
    check(after[0] == meta and after[1] == files, "Archive modified during replay")
    return dict(version=trial.VERSION, build=meta["build"], language="chi", reference_ui_scale=150,
                ignore_system_ui_scaling=True, actual_zip_sha256=trial.ZIP_SHA,
                base_zip_sha256=meta["base_zip_sha256"], base_yaml_sha256=meta["base_yaml_sha256"],
                stable_zip_sha256=meta["zip_sha256"], comparison_sha256=trial.A2_SHA,
                runtime_sections={key: digest(previous.encoded(value)) for key, value in rerun.items()},
                regenerated_artifacts={name: digest(data) for name, data in images.items()},
                css=rerun["css"], font=rerun["font"], raster=rerun["raster"],
                cp_replays={k: rerun["controller"][k] for k in ("initial_replays", "synthetic_replays")},
                geometry=rerun["geometry"], adjacent_views_match=True,
                zip_bytes=trial.ARCHIVE.stat().st_size, stable_zip_bytes=size["stable_zip"],
                archive_delta=size["projected_zip_delta"]+extra, instructions_deflate_delta=extra,
                shared_font_delta=size["font_delta"], shared_deflate_delta=size["font_deflate9_delta"],
                css_deflate=size["css_deflate9"], css_headers=size["css_headers"],
                live_game_tested=False, installed=False)


if __name__ == "__main__":
    parser = trial.cli(__doc__)
    parser.add_argument("--record", action="store_true", help="Record an actual-archive raster run once")
    args = parser.parse_args()
    result = compare(args.game.resolve(), args.base.resolve(), args.wheel.resolve())
    data = previous.encoded(result)
    if args.record:
        trial.write_once(REPORT, data)
    check(REPORT.read_bytes() == data, "Trial output mismatch")
    print(REPORT.name, digest(data))
