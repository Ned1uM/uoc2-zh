"""Reproduce D3 Alpha 2 in an isolated research directory, without an install ZIP."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import a2_checks as c
import a2_raster as raster
import d3_cp
from d3_font import Fonts
import d3_related
import d3_roster
import d3_run
import d3_wrap


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+"\n").encode()


def evidence(name, data, record):
    target = c.HERE / name
    if target.resolve() != target or target.parent != c.HERE:
        raise ValueError("Unexpected evidence target")
    if record:
        target.write_bytes(data)
    if target.read_bytes() != data:
        raise ValueError("Unreproduced evidence: " + name)
    print(name, sha256(data).hexdigest(), flush=True)


def other_views(game, base, font, rows, original, measurements, ref):
    before = d3_related.verify(game, base, font, rows, original)
    wrap = d3_wrap.verify(game, base, font)
    if json.loads(encoded(before)) != ref["other_views"] or wrap != ref["tooltip_wrap"]:
        raise ValueError("Review the selector and enroute baselines")
    # D3 is the only surface that changes. Rerun the player-faction filter.
    final = {(150, 20): {"hq_name": {k: {"lost_ink_x": v["spare"] < 0}
                                    for k, v in measurements[150].items()}}}
    after = d3_related.verify(game, base, font, rows, final)
    expected = before["detail"] | {"horizontal_ink_loss": 0, "affected_rows": 0}
    if after != before | {"detail": expected}:
        raise ValueError("Unexpected non-detail differences")
    return dict(original=before, detail_after=after["detail"], unchanged=["selector", "enroute"],
                tooltip_wrap=wrap, screen_and_mouse_verified=False)


def detail(game, base, css, source, derived, rows, counts, stats, targets, ref, result):
    import a2_geometry
    import a2_boards

    result["controller"] = d3_cp.verify(game, base)
    if json.loads(encoded(result["controller"])) != ref["controller"]:
        raise ValueError("CP controller no longer reproduces the pinned reference")
    images = {}
    with Fonts(game) as font:
        result["raster"], data, masks = raster.verify(
            game, base, font, source, derived, counts, targets, ref)
        images["titles.csv"] = raster.table(counts, rows, data, result["designs"])
        result["other_views"] = other_views(game, base, font, rows, stats, data, ref)
        print("D3 title masks, D2 bonus styles and separate entry points checked.", flush=True)
        result["geometry"] = a2_geometry.verify(game, font, rows, css, masks)
        images["comparison.png"] = a2_boards.comparison(game, font, rows, masks, data)
        images["all-titles.png"] = a2_boards.all_titles(game, font, masks, data, targets)
        images["proportions.png"], result["trials"] = a2_boards.trials(game, font, source, masks, ref)
    return images


def run(game, base, wheel, part, record):
    if record and part != "all":
        raise ValueError("Recording evidence requires a fresh full replay")
    meta, ref, source = c.inputs(game, base, wheel)
    css = (c.HERE / "hq_sheet_chi.css").read_bytes()
    scope = c.css_scope(game, css)
    raw, roster = d3_roster.collect(game, base)
    rows, references = d3_run._evidence(raw)
    if json.loads(encoded(roster)) != ref["roster"] or references != ref["references"]:
        raise ValueError("Review the build, dictionary and HQ roster")
    with Fonts(game) as font:
        counts, stats, targets = raster.inventory(game, font, rows, ref)
    import a2_font
    derived, designs = a2_font.build(source, targets)
    face = raster.inspect_font(source, derived)
    if face["family"] != c.FAMILY or designs.keys() != targets.keys():
        raise ValueError("Unexpected family or unused targets")
    print("Verified stable pair and built the shared face in memory:", face["derived_sha256"], flush=True)
    if part in ("all", "mount"):
        import d3_a2_mount
        loaded = d3_a2_mount.verify(game, base, c.STABLE, wheel, css, derived)
        regression = encoded(loaded)
        if part == "mount":
            evidence("regression.json", regression, False)
            return
    else:
        frozen = json.loads((c.HERE / "a2.json").read_bytes())
        regression = d3_roster.pinned(c.HERE / "regression.json", frozen["artifacts_sha256"]["regression.json"])
        loaded = json.loads(regression)
    active = loaded["states"]["d1_d2_d3"]
    if (active["hq_sheet_chi_sha256"] != scope["css_sha256"]
            or active["shared_font_sha256"] != face["derived_sha256"]
            or loaded["base_zip_sha256"] != meta["base_zip_sha256"]
            or loaded["stable_zip_sha256"] != meta["zip_sha256"]
            or loaded["states"]["d1_d2_restored"]["shared_font_sha256"] != face["source_sha256"]
            or not loaded["withdrawn"] or not loaded["d3_withdrawn"]):
        raise ValueError("Rerun the mount and rollback checks on this derived face")
    result = dict(prototype="D3 Alpha 2", build=25892462, language="chi", reference_scale=150,
                  ignore_system_ui_scaling=True, base_version=meta["base_version"], stable=meta["version"],
                  live_game_tested=False, released=False, installed=False, alpha1_reference_sha256=c.A1_SHA,
                  input_sha256=d3_run.INPUTS, roster=roster, references=references,
                  css=scope, font=face, designs=designs, sizes=c.size_report(source, derived, css))
    files = detail(game, base, css, source, derived, rows, counts, stats, targets, ref, result)
    files["regression.json"] = regression
    result["artifacts_sha256"] = {k: sha256(v).hexdigest() for k, v in
                                  (files | {"hq_sheet_chi.css": css}).items()}
    files["a2.json"] = encoded(result)
    for name, data in files.items():
        evidence(name, data, record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=c.BASE)
    parser.add_argument("--game", type=Path, default=c.GAME)
    parser.add_argument("--wheel", type=Path, default=c.WHEEL)
    parser.add_argument("--part", choices=("all", "mount", "detail"), default="all",
                        help="detail reuses the matching regression.json; all runs both checks")
    parser.add_argument("--record", action="store_true", help="Refresh Alpha 2 evidence after a full run only")
    args = parser.parse_args()
    run(*(p.resolve(strict=True) for p in (args.game, args.base, args.wheel)), args.part, args.record)
