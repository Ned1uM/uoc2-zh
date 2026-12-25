"""Verify the shipped Alpha 7 ZIP and actual candidate title/portrait combinations."""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path

import d1_a3_double as double
import d1_a3_reinforcement as menu
from d1_a7 import counts, load_fonttools, pair_table
import d1_a7_roster as roster
import d1_clearance as gap
import d1_paint as paint
import d1_profiles as profiles
import d1_serif as serif
import d1_serif_alpha as alpha
import d1_serif_package as package
from d1_paint import require


HERE = Path(__file__).resolve().parent
EDITION = package.A7


def archived(candidate):
    manifest = json.loads((EDITION.release / "manifest.json").read_bytes())
    zip_name = EDITION.name + ".zip"
    require(manifest["archive"] == zip_name and manifest["version"] == "D1 Alpha 7"
            and manifest["build"] == 25892462 and manifest["live_game_tested"] is False
            and manifest["base_version"] == candidate.version
            and manifest["base_zip_sha256"] == candidate.zip_sha256
            and manifest["base_yaml_sha256"] == candidate.yaml_sha256, "Mismatched release manifest")
    blob = (EDITION.release / zip_name).read_bytes()
    evidence = (HERE / "d1-a7.json").read_bytes()
    require(serif.sha(blob) == manifest["zip_sha256"]
            and serif.sha(evidence) == manifest["report_sha256"], "Archive or report fingerprint changed")
    report = json.loads(evidence)
    files = package.read_zip(blob, edition=EDITION)
    require({key: serif.sha(data) for key, data in files.items()} == manifest["files_sha256"]
            and blob == package.make_zip(files[EDITION.font], edition=EDITION),
            "Alpha 7 archive member fingerprints changed")
    require(files[package.LICENSE] == (package.A6.release / package.LICENSE).read_bytes(),
            "OFL changed from the verified source")
    require(report["dictionary_fingerprints"][-1] == candidate.fingerprint(), "Report dictionary differs")
    for group in ("artifacts", "inputs"):
        for filename, digest in report[group].items():
            require(serif.sha((HERE / filename).read_bytes()) == digest, f"Changed evidence: {filename}")
    return blob, report


def csv_by_id(filename):
    with (HERE / filename).open(encoding="utf8", newline="") as stream:
        rows = {}
        for row in csv.DictReader(stream):
            n = int(row["n"])
            require(n not in rows, f"Duplicate archived title ID {n}")
            rows[n] = row
        return rows


def replay(rt, data, active, rows, subtitles, positions, designs):
    """Use native loaded bytes and set intersections for all active candidate pairs."""
    texts, pairs = {}, defaultdict(set)
    for row in rows.values():
        n, text = row["test_n"], row["title"]
        require(texts.setdefault(n, text) == text, "Candidate alias collision")
        pairs[n].update((*row["direct"], *row["conditional"]))

    paths, unit = active
    conf = rt.p.BASE / "config/constants.yml"
    asset_scale = rt.p.yaml.safe_load(conf.read_bytes())["asset"]["scale"]
    all_counts = {}
    for scale, layout in menu.layouts(rt, active=unit).items():
        masks, model_areas, edges, stats = {}, {}, {}, defaultdict(list)
        at = tuple(layout["title_anchor_after_shadow"])
        border = layout["border"]
        guard = scale//50
        width, height = (v-2*layout["shadow"] for v in layout["window_size"])
        with paint.painter(rt, paths) as draw:
            for n, text in sorted(texts.items()):
                choice, position = designs[n], positions[n]
                compound = bool(choice["second"])
                require(text == choice["first"] + choice["second"]
                        and (compound or int(position["y_placement"]) == -319), f"Unexpected design at {n}")
                rec, surface = draw(unit["unit_font"], text, scale, at)
                _, plain = draw(paint.without_shadow(unit["unit_font"]), text, scale, at)
                left, top, right, bottom = rec["ink"]["bounds"]
                frame = min(left, top, width-right, height-bottom) - border
                title = profiles.profile(surface)
                marker = min((x-data.markers[scale][y]-1 for y, x in title.left.items()
                              if y in data.markers[scale]), default=999)
                require(not rec["missing"] and rec["font"] == Path(EDITION.font).name and rec["px"] == 22*scale//100
                        and min(frame, marker) >= guard
                        and [top, bottom, frame, marker] == [int(position[f"{key}_{scale}"])
                                                             for key in ("top", "bottom", "frame", "marker")],
                        f"Mounted frame, emblem or placement differs at {n}/{scale}")
                if compound:
                    stats["line_gap"].append(double.verify_surface(rec, surface, plain))
                ink = gap.mask(plain, 128)
                area = sum(map(len, ink.values()))
                require(area == int(position[f"pixels_{scale}"]), f"Title raster differs at {n}/{scale}")
                stats["frame_gap"].append(frame)
                stats["emblem_gap"].append(marker)
                for kind in sorted(pairs[n]):
                    if kind not in masks:
                        masks[kind] = gap.portrait_masks(rt, kind, layout, asset_scale, paths)[128]
                        model_areas[kind] = sum(map(len, masks[kind].values()))
                        source, = data.resources[kind]["definitions"]
                        desc = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / source["source"]).read_bytes())
                        sub_at = at[0], unit["unit_type_h"]*scale//100
                        blue = subtitles[kind][-1]
                        result, blue_raster = draw(unit["unit_type_font"], blue, scale, sub_at,
                                                   unit["unit_type_colors"][desc["faction"]])
                        require(not result["missing"], f"Missing candidate subtitle glyph at {kind}/{scale}")
                        edges[kind] = profiles.profile(blue_raster, True)
                    hits = gap.overlap(masks[kind], ink)
                    _, _, separation = profiles.distances(
                        profiles.Obstacle({}, edges[kind]), title, 0, border)
                    model_area = model_areas[kind]
                    require(separation >= guard and hits*100 <= area*(12 if compound else 25)
                            and (compound or 100*hits <= model_area*4),
                            f"Mounted title/model/subtitle conflict at {n}/{kind}/{scale}")
                    stats["subtitle_gap"].append(separation)
                    if not compound:
                        stats["model_coverage"].append((hits/model_area, n, kind))
        require(len(stats["subtitle_gap"]) == counts(rows)["known_pairs"], f"Missing pairs at scale {scale}")
        all_counts[scale] = dict(titles=len(texts), pairs=len(stats["subtitle_gap"]),
                                 frame_gap=min(stats["frame_gap"]), marker_gap=min(stats["emblem_gap"]),
                                 subtitle_gap=min(stats["subtitle_gap"]), line_gap=min(stats["line_gap"]),
                                 max_single_model=max(stats["model_coverage"]))
        print(f"Cold candidate replay {scale}: {all_counts[scale]}", flush=True)
    return all_counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    roster.add_arguments(parser)
    parser.add_argument("--wheel", type=Path, required=True)
    args = parser.parse_args()
    versions = roster.dictionaries(args)
    blob, report = archived(versions[-1])
    load_fonttools(args.wheel)
    designs = csv_by_id("d1-a7-designs.csv")
    positions = csv_by_id("d1-a7-positions.csv")
    with paint.scratch_space() as work, roster.isolated_runtime(work, versions[0]), paint.runtime() as rt:
        _, _, titles = serif.inputs(rt, rt.p.FONT_DIR / serif.FONT)
        data, editions, subtitles, checks = roster.load(rt, work, titles, versions)
        require(report["inventory"] == checks and data.titles.keys() == designs.keys() == positions.keys()
                and report["tutorial_95_unit_20"] == roster.tutorial_names(rt, versions, editions)
                and (HERE / "d1-a7-candidate-pairs.csv").read_bytes() == pair_table(editions),
                "Candidate title/type inventory differs")
        with alpha.staging() as isolated:
            audit = package.verify_zip(rt, isolated, blob, edition=EDITION, dictionary=versions[-1].raw)
            require(audit == report["package"], "Candidate isolation differs from recorded evidence")
            active = package.open_enabled(rt, isolated, edition=EDITION)
            require(menu.proof(rt, active=active[1]) == report["tooltip"], "Reinforcement viewport differs")
            replay(rt, data, active, editions[-1], subtitles, positions, designs)
            _, restored, _, mounted = package.new_context(rt, isolated, False, edition=EDITION)
            require(restored["unit"] == data.unit and mounted == [package.BASE_PACKAGE],
                    "Independent withdrawal changed mounted sheets")
        profiles.check_assets(rt, data)
    print("Candidate dictionary, ZIP, all exact title/type pairs and isolated withdrawal verified.")


if __name__ == "__main__":
    main()
