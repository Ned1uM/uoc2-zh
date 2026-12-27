"""Cold-load the stable pair with the D3 CSS and a replacement shared face.

Keep the D3 entry point distinct from the historical d2/a2/a2_mount.py.
"""
import json
from pathlib import Path
import re
import sys
from unittest.mock import patch

import a2_legend
import a4_mount
import a4_report
import a4_run
import a4_strike
import a4_type
import build_rc as rc
import d3_css
import d3_mount
import replay_rc
import verify_stable
from d2_metrics import Raster

HERE = Path(__file__).resolve().parent
ENGINE = a4_mount._adapter()
ENGINE.HERE = HERE
CSS = d3_mount.CSS
FAMILY = a4_mount.D2["objective.bonus_name_font"]
FONT = "assets/fonts/" + a4_mount.filename(FAMILY)
FIELDS = ENGINE.D1 | a4_mount.D2
BONUS_STYLE = "objective.bonus_name_font"
SCALES = (100, 150, 200)


def _check_payload(css, derived):
    rule = rb"\s*#hq_name\s*\{\s*font-family\s*:\s*" + FAMILY.encode("ascii") + rb"\s*;?\s*\}\s*"
    rc.check(isinstance(css, bytes) and re.fullmatch(rule, css),
             "D3 CSS must only set #hq_name to the shared family")
    rc.check(isinstance(derived, bytes) and len(derived) >= 12 and derived.startswith((b"OTTO", b"\0\1\0\0")),
             "Supply the derived OpenType font bytes")


def _archives(base, stable):
    meta = verify_stable.audit(base)
    rc.check(stable.name == meta["archive"] and FONT in meta["files_sha256"] and CSS not in meta["files_sha256"],
             "Expected the stable D1/D2 v1.1.0 archive")
    dictionary = ENGINE._archive(base, meta["base_zip_sha256"], ENGINE.BASE, [ENGINE.STRINGS])
    enhanced = ENGINE._archive(stable, meta["zip_sha256"], ENGINE.ENHANCED, meta["files_sha256"])
    rc.check(rc.digest(dictionary[ENGINE.STRINGS]) == meta["base_yaml_sha256"]
             and rc.hashes(enhanced) == meta["files_sha256"], "Actual stable pair differs from manifest")
    return meta, dictionary, enhanced


def _hq_fonts(rt, ttf, paths, cascade, active, css_sha256, expected_font_sha256):
    css_file = paths.ui_css_dir_abs(Path(CSS).name)
    css = Path(css_file).read_bytes() if css_file else None
    rc.check((rc.digest(css) if css is not None else None) == css_sha256, "Wrong input to HQ cascade")
    tracker = rt.iso.TrackingTTF(ttf)
    _, Scratch, _ = rt.iso.native_scratch(paths, tracker)
    scratch = Scratch()
    scratch._fonts = {}
    report = {}
    try:
        for scale in SCALES:
            nodes, _, _ = cascade._cascade(css, scale, "chi")
            sizes = d3_css._title_sizes(nodes, 20, scale)
            entries = {}
            for name, px in sizes.items():
                node = nodes[name + "/text"]
                filename = scratch._ttf_font_filename(node, None)
                selected = Path(paths.font_dir_abs(filename)).resolve(strict=True)
                handle = scratch._ttf_font(node, None)
                opened, size = tracker.opens[handle]
                digest = rt.p.sha(selected)
                rc.check(opened.resolve() == selected and size == px, f"Unexpected HQ font open: {name}/{scale}")
                if name == "hq_name" and css is not None:
                    rc.check(selected == active / FONT and digest == expected_font_sha256
                             and ttf.TTF_FontFaceFamilyName(handle) == FAMILY.encode("ascii")
                             and ttf.TTF_FontFaceStyleName(handle) == b"Bold",
                             "The Chinese title did not open the derived shared bold face")
                    path = "$ENHANCED/" + FONT
                else:
                    rc.check(selected.is_relative_to(rt.p.BASE), f"Unexpected stock HQ face: {name}")
                    path = "$BASE_GAME/" + selected.relative_to(rt.p.BASE).as_posix()
                entries[name] = dict(path=path, sha256=digest, px=px)
            report[str(scale)] = entries
    finally:
        for handle in tracker.opens:
            ttf.TTF_CloseFont(handle)
    return report


def _raster_files(rt, paths, stable_sides):
    files = {weight: rt.p.FONT_DIR / f"NotoSerifCJKsc-{weight}.otf" for weight in ("Bold", "Regular")}
    files.update({panel: Path(paths.font_dir_abs(field.filename)) for panel, field in a4_type.FIELDS.items()})
    files.update({alias: files[panel] for alias, panel in a4_type.SHARED.items()})
    # The archived side-run replay already verifies the stable deadlines against
    # the frozen measurements, including widths, unblank columns and near misses.
    # Use these pinned stable side faces as the two bitmap reference aliases.
    files.update(stable_sides)
    return files


def _replay_d2_body(rt, paths, rows, selected, words, stable_sides, reference):
    shared, paint = a4_run.body_paint(rt, paths, rows, selected)
    with Raster(rt, _raster_files(rt, paths, stable_sides)) as raster:
        with patch.object(a2_legend, "DEFAULT_GAME", rt.p.GAME):
            legend = a2_legend.verify(raster, words)
        strike = a4_strike.verify(raster, rows)
        gaps = a4_report.verify_gaps(raster, rows)
    results = dict(shared=shared, native_paint=paint, legend=legend, strike=strike, ink_gaps=gaps)
    for key, result in results.items():
        replay_rc._check(result, reference[key], key)
    return results


def _replay_pair(rt, work, base_zip, paths, sheets, dictionary, reference, replay_inputs):
    # D1 uses the archived v1.5.1 dictionary to recreate the stock profiles.
    # Keep that auxiliary package search separate from the actual stable pair.
    d1_profile_root = work / "d1-profiles"
    d1_profile_root.mkdir(exist_ok=True)
    with patch.object(replay_rc.a4_titles, "DEFAULT_GAME", rt.p.GAME):
        scales = replay_rc._replay(rt, d1_profile_root, base_zip, paths, sheets["unit"], dictionary, reference)
    for scale, counts in scales.items():
        geometry = reference["geometry"]["scales"][scale]
        counts["objective_click_rectangles"] = geometry["unchanged_hit_rectangles"]
        counts["score_row_click_rectangles"] = geometry["score"]["row_hit_rectangles"]
    rows, selected, words, stable_sides = replay_inputs
    d2 = _replay_d2_body(rt, paths, rows, selected, words, stable_sides, reference)
    return dict(scales=scales, d1_sha256=rt.iso.digest(reference["d1"]),
                d2_raster_sha256=rt.iso.digest({k: d2[k] for k in ("shared", "native_paint", "legend", "strike")}
                                               | {"headers": reference["headers"]}),
                d2_geometry_sha256=rt.iso.digest(reference["geometry"]),
                d2_ink_gaps_sha256=rt.iso.digest(d2["ink_gaps"]),
                d2_body_draws={panel: {scale: r["draws"] for scale, r in records.items()}
                               for panel, records in d2["native_paint"].items()},
                d2_legend_masks={scale: r["unchanged"] for scale, r in d2["legend"]["scales"].items()},
                d2_deadline_draws={scale: r["deadlines"] for scale, r in d2["shared"]["scales"].items()},
                d2_strike_coverage=d2["strike"]["coverage"], reinforcement_equal=True,
                reinforcement=reference["d1"]["reinforcement"])


def _replay_inputs(rt, work, base, paths, enhanced, reference):
    with patch.object(replay_rc.a1, "GAME", rt.p.GAME):
        _, rows, extra, inventory = replay_rc.a1.samples(base)
    replay_rc._check(inventory, reference["inventory"], "D2 row corpus")
    # Recover the exact A4 name selection using the archived fitter and the
    # identical, verified deadline metrics of the two stable side faces.
    side_files = {"old_" + alias: "assets/fonts/" + a4_type.FIELDS[a4_type.SHARED[alias]].filename
                  for alias in ("turn", "time")}
    scratch = work / "stable-side-faces"
    ENGINE._write(scratch, {name: enhanced[name] for name in side_files.values()})
    sides = {alias: scratch / name for alias, name in side_files.items()}
    with Raster(rt, _raster_files(rt, paths, sides)) as raster:
        selected = a4_type.old.select(raster, rows + extra)
    selected["score"][a4_type.a4_nord.SCORE] = a4_type.SCORE_LIMIT
    rc.check(all(len(runs) == reference["widths"][panel]["selected_names"] for panel, runs in selected.items()),
             "D2 Alpha 4 fitter selection changed")
    return rows, selected, replay_rc.a1.corpus.load_dictionary(base), sides


def _move(source, target, root):
    rc.check(all(path.is_relative_to(root) and path.resolve() == path and not path.is_junction()
                 for path in (source, target)) and not target.exists(), "Unsafe D3 withdrawal path")
    source.rename(target)


def verify(game: Path, base: Path, stable: Path, wheel: Path, css: bytes, derived: bytes) -> dict:
    """Open both actual ZIPs read-only, then mount and withdraw D3 in isolation."""
    _check_payload(css, derived)
    game, base, stable, wheel = (Path(path).resolve(strict=True) for path in (game, base, stable, wheel))
    meta, dictionary, enhanced = _archives(base, stable)
    members = meta["files_sha256"]
    changes = {FONT: rc.digest(derived), CSS: rc.digest(css)}
    rc.check(changes[FONT] != members[FONT], "The derived font is identical to the stable face")
    modified = members | changes
    accepted = json.loads(rc.pinned(rc.HERE / "acceptance.json", rc.REPLAY_SHA))
    reference = json.loads(rc.pinned(replay_rc.A4_REPORT, replay_rc.A4_SHA256))
    rc.check(accepted["files_sha256"] == members and accepted["base_zip_sha256"] == meta["base_zip_sha256"]
             and accepted["a4_report_sha256"] == replay_rc.A4_SHA256, "Wrong frozen acceptance pair")
    rc.pinned(wheel, reference["wheel_sha256"])
    for path, digest in replay_rc.a1.INPUTS.items():
        rc.pinned(game / "_packages/base" / path, digest)
    states, replays = {}, {}
    with patch.object(sys, "path", sys.path.copy()), ENGINE._scratch() as work:
        replay_rc.a1.d1.load_fonttools(wheel)
        rt = ENGINE._runtime(game, work)
        cascade = d3_css._Replay(game)
        rt.iso.policy_check([name for name in modified if name.startswith(("assets/", "config/"))])
        (work / "mods").mkdir()
        user = work / "user"
        active, offload = user / ENGINE.ENHANCED, work / "withdrawn"
        original_font, trial = work / "stable-bonus.ttf", work / "d3"
        active_font, active_css = active / FONT, active / CSS
        ENGINE._write(user / ENGINE.BASE, dictionary)
        ENGINE._write(trial, {FONT: derived, CSS: css})
        original = baseline = combined_resolved = None
        base_files = {ENGINE.BASE + "/" + ENGINE.STRINGS: meta["base_yaml_sha256"]}

        def load(name, files):
            scope = "d1_d2" if files else "base"
            full = base_files | {ENGINE.ENHANCED + "/" + k: v for k, v in files.items()}
            with ENGINE._ttf(rt.p) as ttf:
                row, paths, raw, resolved = ENGINE._state(rt, ttf, work, FIELDS if files else {}, full,
                                                          original, baseline)
                install = rt.p.native("uoc2/paths.pyc", "_Paths._path_decorator_abs", {"_Paths": type(paths)})
                install("ui_css_dir_abs", str(Path(d3_mount.CSS_DIR)))
                css_state = d3_mount._css_state(rt, paths, active, files.get(CSS))
                hq = _hq_fonts(rt, ttf, paths, cascade, active, files.get(CSS), files.get(FONT))
            expected = reference["isolation"]["states"][scope]
            if CSS in files:
                opened = expected["opened"]
                expected = expected | {"opened": opened | {BONUS_STYLE: opened[BONUS_STYLE] | {"sha256": changes[FONT]}}}
            replay_rc._check(row, expected, name)
            summary = {key: row[key] for key in accepted["states"][scope]}
            replay_rc._check(summary, accepted["states"][scope], name + " accepted state")
            if combined_resolved is not None and files:
                allowed = {lang + "/" + BONUS_STYLE for lang in ENGINE.LANGUAGES} if CSS in files else set()
                expected_resolved = {k: (v | {"sha256": changes[FONT]} if k in allowed else v)
                                     for k, v in combined_resolved.items()}
                rc.check(resolved == expected_resolved, "Unexpected resolved style change: " + name)
            if states:
                rc.check(css_state["stock_css_sha256"] == states["base"]["stock_css_sha256"],
                         "Original style inventory changed: " + name)
                for scale, fonts in hq.items():
                    stock = states["base"]["hq_fonts"][scale]
                    if CSS in files:
                        stock = stock | {"hq_name": fonts["hq_name"]}
                    rc.check(fonts == stock, "HQ commander or CP font changed: " + name)
            summary.update(css_state, hq_fonts=hq, resolved_sha256=rt.iso.digest(resolved), opened=row["opened"],
                           members_sha256=rt.iso.digest(full), shared_font_sha256=files.get(FONT))
            states[name] = summary
            print("Verified isolated state:", name, flush=True)
            return paths, raw, resolved

        _, original, baseline = load("base", {})
        rc.check(states["base"]["stock_css_checked"] == 93, "Original style inventory differs from Alpha 1")
        ENGINE._write(active, enhanced)
        _, _, combined_resolved = load("d1_d2", members)
        active_css.parent.mkdir()
        _move(active_font, original_font, work)
        _move(trial / FONT, active_font, work)
        _move(trial / CSS, active_css, work)
        paths, sheets, _ = load("d1_d2_d3", modified)

        renderer = replay_rc.a1.d1.paint
        probe = replay_rc.a1.roster.native.p
        attrs = {key: getattr(rt.p, key) for key in ("GAME", "LIB", "BASE", "BIN", "FONT_DIR", "INSTALLED")}
        # Historical D1 helpers reference their own probe module. Redirect those
        # references for this context, including the old dictionary reads.
        with patch.multiple(probe, **attrs), renderer.runtime() as draw:
            inputs = _replay_inputs(draw, work, base, paths, enhanced, reference)
            replays["d1_d2_d3"] = _replay_pair(draw, work, base, paths, sheets, dictionary[ENGINE.STRINGS],
                                              reference, inputs)
            _move(active_css, trial / CSS, work)
            _move(active_font, trial / FONT, work)
            _move(original_font, active_font, work)
            rc.check(rc.hashes({name: (trial / name).read_bytes() for name in changes}) == changes,
                     "Withdrawn D3 resources differ")
            paths, sheets, _ = load("d1_d2_restored", members)
            replays["d1_d2_restored"] = _replay_pair(draw, work, base, paths, sheets, dictionary[ENGINE.STRINGS],
                                                   reference, inputs)

        _move(active_font, original_font, work)
        _move(trial / FONT, active_font, work)
        _move(trial / CSS, active_css, work)
        load("d1_d2_d3_remounted", modified)
        _move(active, offload, work)
        removed = {p.relative_to(offload).as_posix(): rt.p.sha(p) for p in offload.rglob("*") if p.is_file()}
        rc.check(removed == modified and rt.p.sha(original_font) == members[FONT], "Withdrawn resources differ")
        load("base_restored", {})
        for before, after in (("base", "base_restored"), ("d1_d2", "d1_d2_restored"),
                              ("d1_d2_d3", "d1_d2_d3_remounted")):
            rc.check(states[before] == states[after], "Cold load differs: " + after)
        rc.check(replays["d1_d2_d3"] == replays["d1_d2_restored"], "D1/D2 replay differs after D3 withdrawal")
        ENGINE._check_inputs(rt.iso, rt.guard)
    rc.pinned(base, meta["base_zip_sha256"])
    rc.pinned(stable, meta["zip_sha256"])
    return dict(build=meta["build"], base_version=meta["base_version"], stable_version=meta["version"],
                base_zip_sha256=meta["base_zip_sha256"], stable_zip_sha256=meta["zip_sha256"],
                stable_manifest_sha256=verify_stable.STABLE_MANIFEST, wheel_sha256=reference["wheel_sha256"],
                acceptance_sha256=rc.REPLAY_SHA, d2_a4_sha256=replay_rc.A4_SHA256, states=states, replays=replays,
                stable_members=len(members), stable_files_sha256=members,
                changed_files_sha256=changes, styles_checked=accepted["styles_checked"],
                resident_languages=list(ENGINE.LANGUAGES), d1_d2_unchanged=True, d3_withdrawn=True, withdrawn=True,
                live_game_tested=False)
