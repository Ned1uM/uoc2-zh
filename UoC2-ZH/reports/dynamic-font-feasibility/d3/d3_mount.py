"""Offline D3 path selection and rollback over the actual paired archives.

Each phase creates a fresh native paths object and reopens the D1/D2 sheet
fonts. CSS cascade, layout and live game behaviour are outside this probe.
"""
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
with patch.object(sys, "path", [str(HERE.parent / "d2/a4"), str(HERE.parent / "rc11"), *sys.path]):
    import a4_mount
    import build_rc as rc

# Give the historical loader its own globals. Scratch must stay under D3,
# including when another probe in the same process also imports Alpha 4.
ENGINE = a4_mount._adapter()
ENGINE.HERE = HERE
CSS_DIR = "config/ui/css"
CSS = CSS_DIR + "/hq_sheet_chi.css"
FIELDS = ENGINE.D1 | a4_mount.D2


def _archives(base_zip, candidate_zip, reference):
    members = reference["files_sha256"]
    rc.check(reference["version"] == rc.VERSION and reference["components"] == ["D1", "D2"]
             and reference["candidate_zip_sha256"] == rc.ARCHIVE_SHA and CSS not in members,
             "Wrong candidate reference")
    base = ENGINE._archive(base_zip, reference["base_zip_sha256"], ENGINE.BASE, [ENGINE.STRINGS])
    enhanced = ENGINE._archive(candidate_zip, rc.ARCHIVE_SHA, ENGINE.ENHANCED, members)
    rc.check(rc.digest(base[ENGINE.STRINGS]) == reference["states"]["base"]["dictionary_sha256"]
             and rc.hashes(enhanced) == members, "Unexpected archive members")
    return base, enhanced


def _css_state(rt, paths, active, expected):
    """Query the native resolver, never infer selection from file existence."""
    def selected(name):
        match = paths.ui_css_dir_abs(name)
        return Path(match) if match else None

    stock = {}
    for path in (rt.p.BASE / CSS_DIR).glob("*.css"):
        rc.check(selected(path.name) == path, "Unexpected stock CSS source: " + path.name)
        stock[path.name] = rt.p.sha(path)
    rc.check({"hq_sheet.css", "sheet.css", "shared.css"} <= stock.keys(), "Missing stock CSS")
    for language in ENGINE.LANGUAGES:
        if language != "chi":
            rc.check(selected(f"hq_sheet_{language}.css") is None, "Unexpected localized HQ stylesheet")
    chosen = selected(Path(CSS).name)
    rc.check(chosen == (active / CSS if expected else None), "Unexpected Chinese HQ CSS source")
    digest = rt.p.sha(chosen) if chosen else None
    rc.check(digest == expected, "Chinese HQ CSS bytes differ")
    return dict(stock_css_checked=len(stock), stock_css_sha256=rt.iso.digest(stock),
                hq_sheet_sha256=stock["hq_sheet.css"], hq_sheet_chi_sha256=digest)


def verify(game: Path, base_zip: Path, candidate_zip: Path, css: bytes) -> dict:
    """Stage one extra file in the candidate and exercise both withdrawal paths."""
    rc.check(isinstance(css, bytes) and css.strip(), "Supply nonempty CSS bytes")
    reference = json.loads(rc.pinned(rc.HERE / "acceptance.json", rc.REPLAY_SHA))
    prior = json.loads(rc.pinned(rc.A4 / "a4.json", reference["a4_report_sha256"]))["isolation"]
    base, enhanced = _archives(base_zip, candidate_zip, reference)
    added = {CSS: rc.digest(css)}
    base_files = {ENGINE.BASE + "/" + ENGINE.STRINGS: rc.digest(base[ENGINE.STRINGS])}
    members = reference["files_sha256"]
    states = {}
    with ENGINE._scratch() as work:
        rt = ENGINE._runtime(Path(game).resolve(strict=True), work)
        rt.iso.policy_check([k for k in (*enhanced, CSS) if k.startswith(("assets/", "config/"))])
        (work / "mods").mkdir()
        user = work / "user"
        active, withdrawn = user / ENGINE.ENHANCED, work / "withdrawn"
        extra, parked = active / CSS_DIR, work / "parked-css"
        ENGINE._write(user / ENGINE.BASE, base)
        original = baseline = None

        def load(name, files):
            expected = base_files | {ENGINE.ENHANCED + "/" + k: v for k, v in files.items()}
            row, paths, raw, resolved = ENGINE._state(rt, ttf, work, FIELDS if files else {},
                                                       expected, original, baseline)
            key = "d1_d2" if files else "base"
            rc.check(row == prior["states"][key], "D1/D2 sheet or font drift: " + name)
            accepted = reference["states"][key]
            summary = {k: row[k] for k in accepted}
            rc.check(summary == accepted, "Candidate cold load mismatch: " + name)
            summary["resolved_sha256"] = rt.iso.digest(resolved)
            # Each isolated Paths class starts with only the font and YAML
            # decorators. Install the native CSS accessor used by Builder.
            install = rt.p.native("uoc2/paths.pyc", "_Paths._path_decorator_abs", {"_Paths": type(paths)})
            install("ui_css_dir_abs", str(Path(CSS_DIR)))
            summary.update(_css_state(rt, paths, active, files.get(CSS)))
            if states:
                rc.check(summary["stock_css_sha256"] == states["base"]["stock_css_sha256"],
                         "Unrelated CSS changed: " + name)
            if CSS in files:
                rc.check(summary == states["d1_d2"] | {"hq_sheet_chi_sha256": added[CSS]},
                         "D3 changed an existing style: " + name)
            states[name] = summary
            return raw, resolved

        with ENGINE._ttf(rt.p) as ttf:
            original, baseline = load("base", {})
            ENGINE._write(active, enhanced)
            load("d1_d2", members)
            ENGINE._write(active, {CSS: css})
            load("d1_d2_d3", members | added)
            rc.check(all(p.resolve() == p for p in (active, withdrawn, extra, parked)),
                     "Unsafe withdrawal paths")
            extra.rename(parked)
            load("d1_d2_restored", members)
            # Restore D3 first so that the whole-directory test includes the CSS.
            parked.rename(extra)
            load("d1_d2_d3_remounted", members | added)
            active.rename(withdrawn)
            removed = {p.relative_to(withdrawn).as_posix(): rt.p.sha(p)
                       for p in withdrawn.rglob("*") if p.is_file()}
            rc.check(removed == members | added, "Withdrawn enhancement contents differ")
            load("base_restored", {})
        rc.check(states["d1_d2"] == states["d1_d2_restored"]
                 and states["base"] == states["base_restored"], "Withdrawal did not restore prior state")
        ENGINE._check_inputs(rt.iso, rt.guard)
    rc.pinned(Path(base_zip), reference["base_zip_sha256"])
    rc.pinned(Path(candidate_zip), rc.ARCHIVE_SHA)
    return dict(build=reference["build"], base_version=prior["base_version"], candidate_version=rc.VERSION,
                base_zip_sha256=reference["base_zip_sha256"], candidate_zip_sha256=rc.ARCHIVE_SHA,
                candidate_members=len(members), added_sha256=added, states=states,
                styles_checked=reference["styles_checked"], resident_languages=list(ENGINE.LANGUAGES),
                d1_d2_unchanged=True, d3_withdrawn=True, withdrawn=True, live_game_tested=False)
