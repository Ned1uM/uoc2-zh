"""Audit the shipped Alpha 3 bytes, trial-only manifest and saved offline runs."""
import argparse
import json
from pathlib import Path

import trial as t
from trial import check, digest, pinned, HERE, FONT, CSS, rc, inputs

MANIFEST = t.FOLDER / "manifest.json"
RENDER = "b745b7ccfa6dcb3368145fc5ef6c1b2a36ba477e6d6f4f238a4812619edb3a2d"
ROUTES = "218530aa3210eefd84e7622e0a37f957e170a8428fee3f69594dbbd022f5456a"
MOUNT = "f0315e1f973f391206c3965783c6d074419a17393b4a4edaae7d6788566f57d6"


def validate(meta, files, mount, render, routes):
    old, reference = t.references()
    check(mount["trial_zip_sha256"] == render["actual_zip_sha256"] == t.ZIP_SHA
          and mount["files_sha256"] == rc.hashes(files)
          and mount["base_yaml_sha256"] == meta["base_yaml_sha256"] == render["base_yaml_sha256"]
          and mount["base_zip_sha256"] == meta["base_zip_sha256"] == render["base_zip_sha256"]
          and mount["stable_zip_sha256"] == meta["zip_sha256"] == render["stable_zip_sha256"]
          and render["zip_bytes"] == t.ARCHIVE.stat().st_size == meta["zip_bytes"] + render["archive_delta"]
          and mount["version"] == render["version"] == t.VERSION
          and mount["build"] == render["build"] == routes["build"] == meta["build"]
          and not any(result["live_game_tested"] for result in (mount, render, routes)),
          "The verification results refer to a different package or test phase")
    states = mount["states"]
    check(mount["scratch_removed"] and mount["restored_stable"] and mount["restored_base"]
          and set(states) == set(reference["states"]) and len(states) == 6
          and states["d1_d2_restored"] == states["d1_d2"]
          and states["d1_d2_d3_remounted"] == states["d1_d2_d3"]
          and states["base_restored"] == states["base"]
          and states["d1_d2_d3"]["shared_font_sha256"] == digest(files[FONT])
          and states["d1_d2_d3"]["hq_sheet_chi_sha256"] == digest(files[CSS])
          and states["d1_d2_restored"]["shared_font_sha256"] == meta["files_sha256"][FONT]
          and states["d1_d2_restored"]["hq_sheet_chi_sha256"] is None
          and states["base_restored"]["shared_font_sha256"] is None
          and mount["replays"] == reference["replays"], "Incomplete restoration or D1/D2 replay")
    check(render["comparison_sha256"] == t.A2_SHA and render["adjacent_views_match"]
          and not render["installed"] and render["reference_ui_scale"] == 150
          and all(render[k] == old[k] for k in ("font", "css", "raster", "geometry"))
          and all(render["runtime_sections"][k] == digest((json.dumps(
              old[k], sort_keys=True, ensure_ascii=False, indent=2)+"\n").encode())
                  for k in ("controller", "raster", "geometry", "other_views", "trials", "font", "css")),
          "Incomplete Alpha 3 rendering or UI checks")
    for name, h in render["regenerated_artifacts"].items():
        check(h == old["artifacts_sha256"][name], "Wrong comparison artifact")
        pinned(t.A2 / name, h)
    check(not routes["scenarios"]["balaton"]["samples"]["1JA"]["requires_other_side"]
          and routes["scenarios"]["balaton"]["samples"]["6SS"]["requires_other_side"],
          "Review the test checklist and the Balaton side")


def manifest(base):
    meta, files = t.audit(base)
    mount = json.loads(pinned(HERE / "cold-load.json", MOUNT))
    render = json.loads(pinned(HERE / "render.json", RENDER))
    routes = json.loads(pinned(HERE / "routes.json", ROUTES))
    validate(meta, files, mount, render, routes)
    docs = t.DOCS + "a3/"
    info = dict(version=t.VERSION, tag=t.TAG, channel="alpha", components=["D1", "D2", "D3"],
                build=meta["build"], language=meta["language"], package=rc.ROOT, archive=t.ARCHIVE.name,
                zip_bytes=t.ARCHIVE.stat().st_size, zip_sha256=t.ZIP_SHA, files_sha256=rc.hashes(files),
                **{k: meta[k] for k in ("base_version", "base_tag", "base_archive", "base_zip_sha256",
                                         "base_yaml_sha256")},
                sources=dict(stable=dict(version=meta["version"], tag=meta["tag"], zip_sha256=meta["zip_sha256"],
                                         manifest="../enhanced-v1.1.0/manifest.json",
                                         manifest_sha256=inputs.verify_stable.STABLE_MANIFEST),
                             D3=dict(version="D3 Alpha 2", commit=t.A2_COMMIT,
                                     report=t.DOCS+"a2/a2.json", report_sha256=t.A2_SHA,
                                     shared_font=FONT, original_sha256=meta["files_sha256"][FONT],
                                     derived_sha256=digest(files[FONT]), css=CSS, css_sha256=digest(files[CSS]))),
                reference_ui_scale=150, ignore_system_ui_scaling=True, automatic_language_isolation=False,
                offline_verified=True, live_game_tested=False, installed=False, stable_release=False,
                test_scope="D3 Alpha 3 小范围试装。实际 ZIP 三档离线回放及两种撤回通过，未实机。正式配套不变。",
                evidence=docs+"README.md", report=docs+"cold-load.json", report_sha256=MOUNT,
                rendering=docs+"render.json", rendering_sha256=RENDER,
                checklist=docs+"TESTS.md", routes=docs+"routes.json", routes_sha256=ROUTES)
    return rc.encoded(info)


def verify(base, record=False):
    data = manifest(base)
    if record:
        t.write_once(MANIFEST, data)
    check(data == MANIFEST.read_bytes(), "Manifest differs from actual ZIP or evidence")
    check({p.name for p in t.FOLDER.iterdir()} == {t.ARCHIVE.name, MANIFEST.name, "OFL.txt", t.README},
          "Unexpected file in the release directory")
    print(t.VERSION, t.ZIP_SHA, "manifest", digest(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=inputs.BASE)
    parser.add_argument("--record", action="store_true", help="Write the trial manifest once after verification")
    args = parser.parse_args()
    verify(args.base.resolve(), args.record)
