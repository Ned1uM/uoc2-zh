"""Replay a D1 release against the exact paired base ZIP and the Alpha 7 evidence."""
import argparse
import json
from dataclasses import replace
from pathlib import Path

import d1_a7_verify as original
import d1_a7_roster as roster
import d1_serif_package as package
from d1_paint import require

HERE = Path(__file__).resolve().parent


def read_manifest(folder):
    return json.loads((folder / "manifest.json").read_bytes())


def check(main_release, enhanced, wheel):
    base = read_manifest(main_release)
    meta = read_manifest(enhanced)
    source = read_manifest(package.A7.release)
    require(meta["base_tag"] == meta["base_version"] == base["version"] == main_release.name
            and meta["base_archive"] == base["archive"]
            and base["source_candidate"] == source["base_version"] == roster.TARGET
            and meta["build"] == base["build"] == source["build"] == 25892462
            and meta["base_zip_sha256"] == base["zip_sha256"] == source["base_zip_sha256"]
            and meta["base_yaml_sha256"] == base["yaml_sha256"] == source["base_yaml_sha256"]
            and meta["source_zip_sha256"] == source["zip_sha256"]
            and meta["source_tag"] == "enhanced-d1-alpha7" and meta["source_version"] == source["version"]
            and meta["report_sha256"] == source["report_sha256"]
            and (enhanced / meta["report"]).resolve() == HERE / "d1-a7.json"
            and meta["tag"] == enhanced.name == "enhanced-" + meta["version"]
            and meta["components"] == ["D1"] and meta["language"] == "chi",
            "Pair metadata or build mismatch")
    require(meta["package"] == "UoC2-ZH-Enhanced"
            and meta["archive"] == meta["package"] + "-" + meta["version"] + ".zip"
            and base["archive"] == package.BASE_PACKAGE + "-" + base["version"] + ".zip",
            "Unexpected download name")
    pair = base["enhancement"]
    paired = meta
    if meta["channel"] == "stable":
        # The frozen base manifest still names the candidate tested in game.
        # Accept the new tag only for an exact promotion of that archive.
        require(pair["tag"] == "enhanced-v1.0.0-rc.1" and meta["version"] == "v1.0.0"
                and meta["live_game_tested"] is True, "Unexpected stable D1 release")
        folder = enhanced.parent / pair["tag"]
        paired = read_manifest(folder)
        require(paired["channel"] == "candidate" and paired["tag"] == meta["source_candidate_tag"]
                and paired["version"] == meta["source_candidate"]
                and paired["archive"] == meta["package"] + "-" + paired["version"] + ".zip"
                and paired["zip_sha256"] == meta["source_candidate_zip_sha256"] == meta["zip_sha256"]
                and all(paired[k] == meta[k] for k in ("package", "build", "language", "components",
                                                       "base_version", "base_tag", "base_archive",
                                                       "base_zip_sha256", "base_yaml_sha256", "files_sha256"))
                and (folder / paired["archive"]).read_bytes() == (enhanced / meta["archive"]).read_bytes(),
                "Stable D1 differs from its paired candidate")
    else:
        require(meta["channel"] == "candidate", "Unknown D1 release channel")
    require(all(pair[k] == paired[k] for k in ("tag", "zip_sha256", "components", "archive", "version")),
            "Base manifest points to another enhancement")
    actual = roster.read_dictionary(main_release / base["archive"], version=base["version"],
                                    zip_sha256=base["zip_sha256"], yaml_sha256=base["yaml_sha256"])
    prev = main_release.parent / roster.STABLE / (package.BASE_PACKAGE + "-" + roster.STABLE + ".zip")
    editions = (roster.historical(), roster.read_dictionary(prev, **roster.PREVIOUS), actual)
    # The immutable A7 evidence names the source candidate. Compare bytes before
    # using its design and position tables for the new, identical dictionary.
    candidate = roster.read_dictionary(
        main_release.parent / roster.TARGET / (package.BASE_PACKAGE + "-" + roster.TARGET + ".zip"),
        version=roster.TARGET, zip_sha256=source["base_zip_sha256"], yaml_sha256=source["base_yaml_sha256"])
    require(actual.raw == candidate.raw, "Dictionary changes need a fresh layout review")
    old_zip, report = original.archived(candidate)
    orig = package.read_zip(old_zip, edition=package.A7)
    edition = replace(package.A7, name=meta["package"], release=enhanced)
    blob = (enhanced / meta["archive"]).read_bytes()
    files = package.read_zip(blob, edition=edition)
    instructions = files[package.INSTRUCTIONS].decode("utf8")
    require(package.sha(blob) == meta["zip_sha256"]
            and {key: package.sha(value) for key, value in files.items()} == meta["files_sha256"]
            and blob == package.make_zip(orig[edition.font], edition=edition)
            and all(files[k] == orig[k] for k in (edition.font, package.PATCH, package.LICENSE))
            and all(token in instructions for token in (meta["version"], meta["package"],
                                                        base["archive"], base["yaml_sha256"])),
            "ZIP or contents differ")
    original.load_fonttools(wheel)
    positions = original.csv_by_id("d1-a7-positions.csv")
    designs = original.csv_by_id("d1-a7-designs.csv")
    with original.paint.scratch_space() as work, roster.isolated_runtime(work, editions[0]), original.paint.runtime() as rt:
        _, _, titles = original.serif.inputs(rt, rt.p.FONT_DIR / original.serif.FONT)
        data, records, subtitles, checks = roster.load(rt, work, titles, editions)
        require(checks == report["inventory"] and data.titles.keys() == designs.keys() == positions.keys()
                and original.pair_table(records) == (HERE / "d1-a7-candidate-pairs.csv").read_bytes()
                and roster.tutorial_names(rt, editions, records) == report["tutorial_95_unit_20"],
                "Title or subtitle inventory changed")
        with original.alpha.staging() as isolated:
            audit = package.verify_zip(rt, isolated, blob, edition=edition, dictionary=actual.raw)
            require(audit["withdrawn"] == report["package"]["withdrawn"]
                    and audit["files_sha256"] == meta["files_sha256"], "Unexpected cold load")
            active = package.open_enabled(rt, isolated, edition=edition)
            require(original.menu.proof(rt, active=active[1]) == report["tooltip"], "Reinforcement viewport differs")
            original.replay(rt, data, active, records[-1], subtitles, positions, designs)
            _, restored, _, mounted = package.new_context(rt, isolated, False, edition=edition)
            require(restored["unit"] == data.unit and mounted == [package.BASE_PACKAGE],
                    "Independent withdrawal failed")
        original.profiles.check_assets(rt, data)
    print("Paired ZIPs, actual titles, reinforcements and isolated withdrawal verified.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, required=True, help="Main release directory")
    cli.add_argument("--enhanced", type=Path, required=True, help="Enhanced release directory")
    cli.add_argument("--wheel", type=Path, required=True, help="Verified FontTools wheel")
    args = cli.parse_args()
    check(args.base.resolve(), args.enhanced.resolve(), args.wheel.resolve())
