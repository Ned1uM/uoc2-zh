"""Cold-load both D1 trials in an isolated tree. No writes to a user's installation."""
import csv
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

import d1_a3_reinforcement as menu
import d1_a5_roster as roster
import d1_a6 as current
import d1_candidates as native
import d1_fallback as fallback
import d1_paint as paint
import d1_population as population
import d1_profiles as profiles
import d1_serif_alpha as alpha
import d1_serif_package as pkg
from d1_paint import require

HERE = Path(__file__).resolve().parent
DICTIONARIES = {
    pkg.A5: (roster.REVIEW, 317, "29fa6d057d5a7d524a39ec81cc22bb9f4daf22744f29a18df89680d1909c8fad"),
    pkg.A6: (current.REVIEW, 500, "78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979"),
}


def archive(edition):
    directory = edition.release
    meta = json.loads((directory / "manifest.json").read_bytes())
    blob = (directory / (edition.name + ".zip")).read_bytes()
    report = (HERE / ("d1-a5.json" if edition == pkg.A5 else "d1-a6.json")).read_bytes()
    require(pkg.sha(blob) == meta["zip_sha256"] and pkg.sha(report) == meta["report_sha256"],
            "Archive or report differs from the manifest")
    files = pkg.read_zip(blob, edition=edition)
    require({k: pkg.sha(v) for k, v in files.items()} == meta["files_sha256"], "Package members changed")
    return files, json.loads(report)


def dictionary(yaml, stable, edition):
    """Overlay only pinned review keys. Derive the bytes independently of D1's position table."""
    commit, count, expected = DICTIONARIES[edition]
    entries, white, blue, _ = roster._review(commit, count)
    changes = {row["key"]: row for row in (*white.values(), *blue.values())}
    words = yaml.load(stable, Loader=yaml.CSafeLoader)
    for key, row in changes.items():
        require(words[key] == row["old"], f"Unexpected base text for {key}")
        words[key] = row["text"]
    require(len(words) == 16786 and sum(len(v) if isinstance(v, dict) else 1 for v in words.values()) == 16841,
            "Unexpected localization form count")
    raw = yaml.dump(words, Dumper=yaml.CSafeDumper, encoding="utf-8", allow_unicode=True,
                    sort_keys=False, default_style='"', width=100000)
    require(pkg.sha(raw) == expected and yaml.load(raw, Loader=yaml.CSafeLoader) == words,
            "Review bytes differ from the separately verified trial")
    return raw, entries


def replay(rt, paths, unit, words, entries, report):
    """Resolve every official unit title by its own key, including former aliases."""
    titles, _ = population.population()
    get, errors = fallback.native_locale(words, {})
    review = report["review"]
    positions = HERE / "d1-a6-positions.csv"
    require(rt.p.sha(positions) == report["artifacts"][positions.name], "Position evidence changed")
    with positions.open(encoding="utf8", newline="") as file:
        rows = {int(row["n"]): row for row in csv.DictReader(file)}
    resolved, seen = {}, set()
    splits = 0
    for title in titles:
        variants = set()
        for n in title.ids:
            key = entries[n]["k"]
            revision = review["white"].get(str(n))
            index = revision["test_n"] if revision else title.n
            text = get(key)
            require(key not in seen and text == (revision["text"] if revision else title.text)
                    and resolved.setdefault(text, index) == index, f"Wrong title for {n}")
            seen.add(key)
            variants.add(text)
        splits += len(variants) > 1
    require(splits == 78, "Changed shared-title split count")
    require((len(seen), len(resolved)) == (6399, 5436) and
            all(r["key"] in seen for r in review["white"].values()), "Unexpected review coverage")
    resources = profiles.read_roster()[2]
    with paint.painter(rt, paths) as draw:
        for scale, layout in menu.layouts(rt, active=unit).items():
            anchor = tuple(layout["title_anchor_after_shadow"])
            w, h = (i-2*layout["shadow"] for i in layout["window_size"])
            for text, n in resolved.items():
                rec, _ = draw(unit["unit_font"], text, scale, anchor)
                left, top, right, bottom = rec["ink"]["bounds"]
                margin = min(left, top, w-right, h-bottom) - layout["border"]
                expected = rows[n]
                require(not rec["missing"] and rec["font"] == Path(pkg.A6.font).name
                        and margin == int(expected[f"frame_{scale}"]) and [top, bottom] ==
                        [int(expected[f"{k}_{scale}"]) for k in ("top", "bottom")],
                        f"Trial placement differs at {n}/{scale}")
            tested = set()
            for item in review["blue"].values():
                text = get(item["key"])
                require(text == item["text"], "Wrong subtitle")
                variant, = [v for v in item["variants"] if v["text"] == text]
                for kind in item["types"]:
                    target = variant["scales"][str(scale)][kind]
                    at = (anchor[0], unit["unit_type_h"]*scale//100)
                    desc, = resources[kind]["definitions"]
                    asset = rt.p.GAME / "_packages" / desc["source"]
                    definition = rt.p.yaml.load(asset.read_bytes(), Loader=rt.p.yaml.CSafeLoader)
                    require(definition["name_brief"] == item["key"], "Subtitle definition changed")
                    color = unit["unit_type_colors"][definition["faction"]]
                    rec, _ = draw(unit["unit_type_font"], text, scale, at, color)
                    require(not rec["missing"] and rec["font"] == target["font"]
                            and rec["ink"]["sha256"] == target["ink_sha256"]
                            and rec["ink"]["bounds"] == target["bounds"], f"Subtitle drift at {kind}/{scale}")
                    tested.add(kind)
            require(len(tested) == 43 and not errors, "Unresolved trial labels")
            print("Replay", scale, "keys", len(seen), "titles", len(resolved), "types", len(tested), flush=True)
    return seen, {t.text for t in titles}


def mismatched(rt, paths, unit, unsupported, expected):
    """Count actual left-edge escapes when a previous character string has no matching rule."""
    results = {}
    with paint.painter(rt, paths) as draw:
        for scale, layout in menu.layouts(rt, active=unit).items():
            at = tuple(layout["title_anchor_after_shadow"])
            outside = 0
            for text in sorted(unsupported):
                rec, _ = draw(unit["unit_font"], text, scale, at)
                require(not rec["missing"], "Missing glyph in mismatch control")
                outside += rec["ink"]["bounds"][0] < layout["border"]
            results[scale] = outside
    require(results == expected, "Unexpected mismatch clipping counts")
    print("Unpaired", unit["unit_font"]["font_family"], len(unsupported), "outside left", results, flush=True)


def exercise(rt, work, stable):
    dictionaries, packages, reports, snapshots = {}, {}, {}, {}
    for edition in DICTIONARIES:
        packages[edition], reports[edition] = archive(edition)
        dictionaries[edition], snapshots[edition] = dictionary(rt.p.yaml, stable, edition)
        for name, blob in packages[edition].items():
            path = pkg.safe_child(work, "staging", edition.name, *name.split("/"))
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(blob)
    for name in ("mods", "user"):
        pkg.safe_child(work, name).mkdir()
    path = pkg.safe_child(work, "user", pkg.BASE_PACKAGE, *rt.iso.LANGUAGE_FILE.split("/"))
    path.parent.mkdir(parents=True)
    original = controls = last_raw = None

    def load(edition, raw, enabled):
        nonlocal original, controls, last_raw
        if raw != last_raw:
            path.write_bytes(raw)
            last_raw = raw
        context = pkg.new_context(rt, work, enabled, edition=edition)
        paths, styles, _, _ = context
        info = pkg.observe(rt, work, context, ["chi"], pkg.sha(raw))["chi"]
        if original is None:
            require(not enabled and raw == stable, "Expected a clean baseline")
            original, controls = styles, info["other_fonts_sha256"]
        expected = deepcopy(original)
        if enabled:
            expected["unit"]["unit_font"]["font_family"] = edition.family
            expected["unit"]["unit_h"] = edition.unit_h
            require(info["title"]["sha256"] == pkg.sha(packages[edition][edition.font]), "Wrong D1 font")
        require(styles == expected and info["other_fonts_sha256"] == controls, "Unexpected style change")
        selected = Path(paths.join_abs(*rt.iso.LANGUAGE_FILE.split("/"), package=None))
        require(selected == path and selected.read_bytes() == raw, "Wrong active dictionary")
        return info, paths, styles["unit"], rt.p.yaml.load(selected.read_bytes(), Loader=rt.p.yaml.CSafeLoader)

    old, new = dictionaries[pkg.A5], dictionaries[pkg.A6]
    baseline = load(pkg.A5, stable, False)[0]
    previous, _, _, prior = load(pkg.A5, old, True)
    load(pkg.A5, old, False)
    trial, paths, unit, words = load(pkg.A6, new, True)
    require(words.keys() == prior.keys() and sum(prior[k] != words[k] for k in prior) == 208,
            "Incorrect A5 to A6 text delta")
    keys, base_texts = replay(rt, paths, unit, words, snapshots[pkg.A6], reports[pkg.A6])
    require(load(pkg.A6, new, False)[3] == words, "Removing D1 changed the reviewed dictionary")
    require(load(pkg.A6, new, True)[0] == trial, "Reload changed Alpha 6")
    require(load(pkg.A6, stable, True)[0]["title"] == trial["title"], "Dictionary removal changed D1")
    require(load(pkg.A6, stable, False)[0] == baseline, "Cold withdrawal failed")
    # The stable strings have rules in both fonts. Restrict this negative control to
    # names actually selected from one review but unknown to the opposite edition.
    older, newer = ({mapping[k] for k in keys} for mapping in (prior, words))
    require(len(older | base_texts) == 5642 and len(newer | base_texts) == 5815, "Unexpected title unions")
    _, paths, unit, active = load(pkg.A6, old, True)
    unsupported = older - base_texts - newer
    require(len(unsupported) == 23 and active == prior, "Unexpected older trial mismatch")
    mismatched(rt, paths, unit, unsupported, {100: 23, 150: 23, 200: 23})
    load(pkg.A6, old, False)
    _, paths, unit, active = load(pkg.A5, new, True)
    unsupported = newer - base_texts - older
    require(len(unsupported) == 196 and active == words, "Unexpected newer trial mismatch")
    mismatched(rt, paths, unit, unsupported, {100: 57, 150: 46, 200: 57})
    require(load(pkg.A5, old, True)[0] == previous, "Rollback to Alpha 5 failed")
    print("OK: stable, A5, A6, independent withdrawal, re-enable and rollback")


def main():
    # Supply the archived baseline even on machines running a different trial.
    directory = pkg.A6.release.parent / "v1.5.1"
    with ZipFile(directory / "UoC2_ZH_Proofread-v1.5.1.zip") as store:
        stable = store.read(pkg.BASE_PACKAGE + "/" + native.iso.LANGUAGE_FILE)
    with alpha.staging() as work:
        reference = pkg.safe_child(work, "reference")
        language = reference / native.iso.LANGUAGE_FILE
        language.parent.mkdir(parents=True)
        language.write_bytes(stable)
        with patch.object(native.p, "INSTALLED", reference), paint.runtime() as rt:
            require(stable == pkg.base_dictionary(rt), "Stable archive differs")
            exercise(rt, work, stable)


if __name__ == "__main__":
    main()
