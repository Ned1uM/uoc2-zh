"""Cold-load the actual enhanced v1.1.0-rc.1 ZIP with the paired base ZIP."""
import json
from pathlib import Path
import sys
import build_rc as rc


D2 = Path(__file__).resolve().parents[1] / "d2"
for directory in (D2, D2 / "a2", D2 / "a3", D2 / "a4", D2.parent / "stage2"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import a4_mount
import a4_native_headers
import a4_score_geometry
import a4_titles
import a4_type
import d2_replay
import d2_run as a1
from d1_paint import require


ENGINE = a4_mount._engine
A4_REPORT = D2 / "a4/a4.json"
A4_SHA256 = rc.A4_REPORT


def _check(report, reference, section):
    require(json.loads(json.dumps(report)) == reference, "A4 evidence mismatch: " + section)


def _archives(base_zip, candidate_zip, reference):
    stable = a4_mount._stable_pair()
    prior = reference["isolation"]
    require(prior["base_zip_sha256"] == stable["base_zip_sha256"]
            and prior["d1_zip_sha256"] == stable["zip_sha256"], "Unexpected A4 pairing")
    base = ENGINE._archive(base_zip, stable["base_zip_sha256"], ENGINE.BASE, [ENGINE.STRINGS])
    require(ENGINE._sha(base[ENGINE.STRINGS]) == stable["base_yaml_sha256"], "Wrong base dictionary")
    d1, d2 = stable["files_sha256"], prior["added_sha256"]
    require(d1.keys().isdisjoint(d2), "A4 replaces a D1 member")
    expected = d1 | d2
    zip_digest = rc.ARCHIVE_SHA
    enhanced = ENGINE._archive(candidate_zip, zip_digest, ENGINE.ENHANCED, expected)
    hashes = {name: ENGINE._sha(data) for name, data in enhanced.items()}
    require(hashes == expected | {"README.txt": hashes["README.txt"]}
            and hashes["README.txt"] != d1["README.txt"] and enhanced["README.txt"].strip(),
            "Candidate members differ from the verified D1 and D2 resources")
    return base, enhanced, hashes, zip_digest


def _replay(rt, work, base_zip, paths, unit, dictionary, reference):
    d1 = d2_replay.replay(rt, work, base_zip, paths, unit)
    _check(d1, reference["d1"], "D1 roster, painting and reinforcement")
    words = rt.p.yaml.load(dictionary, Loader=rt.p.yaml.CSafeLoader)
    headers = a4_native_headers.verify(rt, paths, a4_titles.titles(words), a4_type.HEADER_SET)
    geometry = a4_score_geometry.verify(rt, paths)
    _check(headers, reference["headers"], "D2 native headers")
    _check(geometry, reference["geometry"], "D2 geometry and map legend")
    return {scale: dict(titles=d1["scales"][scale]["titles"], pairs=d1["scales"][scale]["pairs"],
                        objective_headers=header["objective"]["titles"], score_headers=header["score"]["titles"],
                        objective_layouts=geometry["scales"][scale]["layouts"],
                        score_layouts=geometry["scales"][scale]["score"]["layouts"],
                        legend_highlights=geometry["scales"][scale]["legend"]["checked_highlights"])
            for scale, header in headers["scales"].items()}


def verify(base_zip: Path, candidate_zip: Path, wheel: Path) -> dict:
    """Verify the three cold mounts and replay the native D1 and D2 evidence."""
    base_zip, candidate_zip, wheel = (Path(path).resolve(strict=True) for path in (base_zip, candidate_zip, wheel))
    reference = json.loads(a1.corpus.pinned(A4_REPORT, A4_SHA256))
    prior = reference["isolation"]
    base, enhanced, files, zip_digest = _archives(base_zip, candidate_zip, reference)
    a1.corpus.pinned(wheel, reference["wheel_sha256"])
    game = a1.GAME.resolve(strict=True)
    for path, digest in a1.INPUTS.items():
        a1.corpus.pinned(game / "_packages/base" / path, digest)
    a1.d1.load_fonttools(wheel)
    states = {}
    with ENGINE._scratch() as mount:
        loader = ENGINE._runtime(game, mount)
        loader.iso.policy_check([name for name in enhanced if name.startswith(("config/", "assets/"))])
        (mount / "mods").mkdir()
        user = mount / "user"
        active, parked = user / ENGINE.ENHANCED, mount / "withdrawn"
        ENGINE._write(user / ENGINE.BASE, base)
        dictionary = base[ENGINE.STRINGS]
        base_files = {ENGINE.BASE + "/" + ENGINE.STRINGS: ENGINE._sha(dictionary)}
        paired_files = base_files | {ENGINE.ENHANCED + "/" + name: digest for name, digest in files.items()}
        with ENGINE._ttf(loader.p) as ttf:
            states["base"], _, original, baseline = ENGINE._state(loader, ttf, mount, {}, base_files, None, None)
            _check(states["base"], prior["states"]["base"], "base")
            ENGINE._write(active, enhanced)
            states["d1_d2"], paths, sheets, _ = ENGINE._state(loader, ttf, mount, ENGINE.D1 | a4_mount.D2,
                                                            paired_files, original, baseline)
            _check(states["d1_d2"], prior["states"]["d1_d2"], "d1_d2")
            with (a1.d1.paint.scratch_space() as work, a1.roster.isolated_runtime(work, a1.roster.historical()),
                  a1.d1.paint.runtime() as rt):
                scales = _replay(rt, work, base_zip, paths, sheets["unit"], dictionary, reference)
            require(active.resolve() == active and parked.resolve() == parked, "Unsafe withdrawal paths")
            active.rename(parked)
            withdrawn = {p.relative_to(parked).as_posix(): ENGINE._sha(p.read_bytes())
                         for p in parked.rglob("*") if p.is_file()}
            require(withdrawn == files, "Enhancement bytes changed during replay")
            states["base_restored"], *_ = ENGINE._state(loader, ttf, mount, {}, base_files, original, baseline)
            _check(states["base_restored"], prior["states"]["base_restored"], "base_restored")
            require(states["base_restored"] == states["base"], "Base state was not restored")
        ENGINE._check_inputs(loader.iso, loader.guard)
    require(ENGINE._sha(base_zip.read_bytes()) == prior["base_zip_sha256"]
            and ENGINE._sha(candidate_zip.read_bytes()) == zip_digest, "Archives changed during replay")
    return dict(build=prior["build"], base_zip_sha256=prior["base_zip_sha256"], candidate_zip_sha256=zip_digest,
                a4_report_sha256=A4_SHA256, wheel_sha256=reference["wheel_sha256"], members=len(files),
                states={name: {key: record[key] for key in ("packages", "patches", "dictionary_sha256",
                                                           "controls_sha256", "sheet_sha256", "unchanged_styles")}
                        for name, record in states.items()},
                scales=scales, styles_checked=prior["styles_checked"], withdrawn=True,
                reinforcement_equal=True, live_game_tested=False)
