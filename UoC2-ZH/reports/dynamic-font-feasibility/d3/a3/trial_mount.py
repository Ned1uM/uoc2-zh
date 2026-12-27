"""Replay the actual trial ZIP and replace the entire enhanced directory on rollback."""
import json
import sys
from unittest.mock import patch

import trial
from trial import HERE, check, digest, pinned, inputs, rc, FONT, CSS
import d3_a2_mount as a2
import d3_css
import d3_mount
import replay_rc

ENGINE = a2.a4_mount._adapter()
ENGINE.HERE = HERE
REPORT = HERE / "cold-load.json"


def cold_load(game, base, wheel):
    meta, package = trial.audit(base)
    trial_meta, frozen = trial.references()
    _, dictionary, stable = a2._archives(base, inputs.STABLE)
    members = rc.hashes(package)
    check(len(members) == 11 and members[FONT] == trial_meta["font"]["derived_sha256"],
          "Expected a full Alpha 3 trial")
    # Only the instructions differ from the isolated Alpha 2 experiment.
    prior = frozen["stable_files_sha256"] | frozen["changed_files_sha256"]
    check(members == prior | {trial.README: digest(trial.instructions())},
          "Runtime members differ from Alpha 2")
    reference = json.loads(pinned(replay_rc.A4_REPORT, replay_rc.A4_SHA256))
    pinned(wheel, reference["wheel_sha256"])
    for path, h in replay_rc.a1.INPUTS.items():
        pinned(game / "_packages/base" / path, h)
    states, replays = {}, {}
    with patch.object(sys, "path", sys.path.copy()), ENGINE._scratch() as work:
        replay_rc.a1.d1.load_fonttools(wheel)
        rt = ENGINE._runtime(game, work)
        cascade = d3_css._Replay(game)
        rt.iso.policy_check([name for name in members if name.startswith(("assets/", "config/"))])
        (work / "mods").mkdir()
        user = work / "user"
        active = user / ENGINE.ENHANCED
        parked, outside = work / "stable", work / "trial"
        ENGINE._write(user / ENGINE.BASE, dictionary)
        original = baseline = None

        def load(name, files):
            full = {ENGINE.BASE + "/" + ENGINE.STRINGS: meta["base_yaml_sha256"]}
            full.update({ENGINE.ENHANCED + "/" + k: v for k, v in files.items()})
            with ENGINE._ttf(rt.p) as ttf:
                row, paths, raw, resolved = ENGINE._state(rt, ttf, work, a2.FIELDS if files else {},
                                                          full, original, baseline)
                register = rt.p.native("uoc2/paths.pyc", "_Paths._path_decorator_abs", {"_Paths": type(paths)})
                register("ui_css_dir_abs", str(Path(d3_mount.CSS_DIR)))
                css = d3_mount._css_state(rt, paths, active, files.get(CSS))
                fonts = a2._hq_fonts(rt, ttf, paths, cascade, active, files.get(CSS), files.get(FONT))
            snapshot = row | css | dict(hq_fonts=fonts, shared_font_sha256=files.get(FONT),
                                        resolved_sha256=rt.iso.digest(resolved), members_sha256=rt.iso.digest(full))
            # Alpha 2 kept the two panel paddings in its A4 reference, outside the state summary.
            panels = reference["isolation"]["states"]["d1_d2" if files else "base"]
            expected = frozen["states"][name] | {
                key: panels[key] for key in ("objective_side_padding", "score_side_padding")}
            if CSS in files:
                check((active / trial.README).read_bytes() == trial.instructions(), "Old trial notes")
                # All original resource hashes, including dictionaries, were checked by _state.
                check(expected["members_sha256"] != snapshot["members_sha256"], "Old README still mounted")
                expected = expected | {"members_sha256": rt.iso.digest(full)}
            replay_rc._check(snapshot, expected, "Alpha 3 runtime state " + name)
            states[name] = snapshot
            print("ZIP cold load:", name, flush=True)
            return paths, raw, resolved

        _, original, baseline = load("base", {})
        ENGINE._write(active, stable)
        load("d1_d2", meta["files_sha256"])
        a2._move(active, parked, work)
        ENGINE._write(active, package)
        paths, sheets, _ = load("d1_d2_d3", members)
        renderer = replay_rc.a1.d1.paint
        probe = replay_rc.a1.roster.native.p
        attrs = {key: getattr(rt.p, key) for key in ("GAME", "LIB", "BASE", "BIN", "FONT_DIR", "INSTALLED")}
        with patch.multiple(probe, **attrs), renderer.runtime() as draw:
            samples = a2._replay_inputs(draw, work, base, paths, stable, reference)

            def replay(name, current, panels):
                report = a2._replay_pair(draw, work, base, current, panels, dictionary[ENGINE.STRINGS],
                                         reference, samples)
                replay_rc._check(report, frozen["replays"][name], name)
                replays[name] = report

            replay("d1_d2_d3", paths, sheets)
            a2._move(active, outside, work)
            a2._move(parked, active, work)
            paths, sheets, _ = load("d1_d2_restored", meta["files_sha256"])
            replay("d1_d2_restored", paths, sheets)
        a2._move(active, parked, work)
        a2._move(outside, active, work)
        load("d1_d2_d3_remounted", members)
        a2._move(active, outside, work)
        load("base_restored", {})
        for root, expected in ((outside, members), (parked, meta["files_sha256"])):
            check({p.relative_to(root).as_posix(): rt.p.sha(p) for p in root.rglob("*") if p.is_file()}
                  == expected, "Withdrawn archive bytes differ")
        for left, right in (("base", "base_restored"), ("d1_d2", "d1_d2_restored"),
                            ("d1_d2_d3", "d1_d2_d3_remounted")):
            check(states[left] == states[right], "Non-reversible state: " + right)
        check(replays["d1_d2_d3"] == replays["d1_d2_restored"], "D1/D2 drift after rollback")
        ENGINE._check_inputs(rt.iso, rt.guard)
    check(not work.exists(), "Temporary mount not removed")
    for path, h in ((trial.ARCHIVE, trial.ZIP_SHA), (base, meta["base_zip_sha256"]),
                    (inputs.STABLE, meta["zip_sha256"])):
        pinned(path, h)
    return dict(version=trial.VERSION, build=meta["build"], base_zip_sha256=meta["base_zip_sha256"],
                base_yaml_sha256=meta["base_yaml_sha256"], stable_zip_sha256=meta["zip_sha256"],
                trial_zip_sha256=trial.ZIP_SHA, files_sha256=members, wheel_sha256=reference["wheel_sha256"],
                alpha2_regression_sha256=trial_meta["artifacts_sha256"]["regression.json"],
                states=states, replays=replays, restored_stable=True, restored_base=True,
                scratch_removed=True, live_game_tested=False)


if __name__ == "__main__":
    parser = trial.cli(__doc__)
    parser.add_argument("--record", action="store_true", help="Record the full six states once")
    args = parser.parse_args()
    report = cold_load(args.game.resolve(), args.base.resolve(), args.wheel.resolve())
    data = json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True).encode() + b"\n"
    if args.record:
        trial.write_once(REPORT, data)
    check(REPORT.read_bytes() == data, "Actual ZIP replay diverged")
    print(REPORT.name, digest(data))
