"""Replay the frozen D1 checks while the D2 sheets are actually mounted."""
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent / "stage2"
if str(STAGE) not in sys.path:
    sys.path.insert(0, str(STAGE))

import d1_a7_verify as d1
import d1_a7_roster as roster
from d1_paint import require


def _evidence(base_zip):
    """Bind the released base to the exact candidate used to measure D1."""
    meta = json.loads((HERE.parents[2] / "release/enhanced-v1.0.0-rc.1/manifest.json").read_bytes())
    actual = roster.read_dictionary(base_zip, version=meta["base_version"],
                                    zip_sha256=meta["base_zip_sha256"], yaml_sha256=meta["base_yaml_sha256"])
    source = json.loads((d1.EDITION.release / "manifest.json").read_bytes())
    releases = base_zip.parent.parent

    def sibling(version):
        return releases / version / f"{d1.package.BASE_PACKAGE}-{version}.zip"

    previous = roster.read_dictionary(sibling(roster.STABLE), **roster.PREVIOUS)
    candidate = roster.read_dictionary(sibling(roster.TARGET), version=roster.TARGET,
                                        zip_sha256=source["base_zip_sha256"], yaml_sha256=source["base_yaml_sha256"])
    require(actual.version == "v1.5.3" and actual.raw == candidate.raw
            and source["report_sha256"] == meta["report_sha256"]
            and source["zip_sha256"] == meta["source_zip_sha256"],
            "D1 layout evidence belongs to a different pairing")
    _, report = d1.archived(candidate)
    for key in (d1.EDITION.font, d1.package.PATCH):
        require(report["package"]["files_sha256"][key] == meta["files_sha256"][key],
                f"Released D1 resource differs from the recorded one: {key}")
    return (roster.historical(), previous, actual), report


def replay(rt, work, base_zip, paths, unit_dict):
    """Use the callback's native paths and merged unit sheet, with no second mount."""
    versions, report = _evidence(Path(base_zip).resolve(strict=True))
    positions = d1.csv_by_id("d1-a7-positions.csv")
    designs = d1.csv_by_id("d1-a7-designs.csv")
    _, _, titles = d1.serif.inputs(rt, rt.p.FONT_DIR / d1.serif.FONT)
    data, editions, subtitles, checks = roster.load(rt, work, titles, versions)
    coverage = d1.counts(editions[-1])
    require(coverage == report["dictionary_coverage"][roster.TARGET]
            and checks == report["inventory"] and data.titles.keys() == designs.keys() == positions.keys()
            and d1.pair_table(editions) == (STAGE / "d1-a7-candidate-pairs.csv").read_bytes()
            and roster.tutorial_names(rt, versions, editions) == report["tutorial_95_unit_20"],
            "D1 roster no longer matches the frozen reference")
    tooltip = d1.menu.proof(rt, active=unit_dict)
    require(tooltip == report["tooltip"], "D1 reinforcement viewport changed under D2")
    scales = d1.replay(rt, data, (paths, unit_dict), editions[-1], subtitles, positions, designs)
    require(set(scales) == {100, 150, 200}
            and all(s["titles"] == coverage["titles"] and s["pairs"] == coverage["known_pairs"]
                    for s in scales.values()), "Incomplete D1 replay")
    d1.profiles.check_assets(rt, data)
    # Retain measured coverage without duplicating per-unit identifiers or paths.
    summary = {}
    for scale, row in scales.items():
        worst, *_ = row["max_single_model"]
        summary[str(scale)] = dict(row, max_single_model=worst)
    return dict(live_game_tested=False, coverage=coverage, assets_checked=len(data.catalog),
                unit_types=len(data.resources), scales=summary, reinforcement=tooltip)
