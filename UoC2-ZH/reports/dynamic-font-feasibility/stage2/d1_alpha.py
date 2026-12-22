"""Build or verify the Windows D1 Alpha 1 trial. No game launch or installed writes."""
import argparse
from collections import Counter
from contextlib import contextmanager, ExitStack
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import shutil
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_alpha_coverage as coverage
import d1_alpha_fit as fit
import d1_alpha_font as font
import d1_alpha_package as package
import d1_context as ctx
import d1_prefix as prefix
import d1_preview as preview
import d1_profiles as p
import d1_refine as refine
import d1_replay as replay
import d1_spacing as spacing
from d1_paint import require

OUT = HERE.parents[2] / "release/d1-alpha1"
LICENSE_SHA = "9401f4050f1b66c26b6ccdc8b0e14a3c1cc37aac122eda84386f25854a9bec72"
EXAMPLES = (10521, 11612, 12355, 12978, 13242, 13243, 13257, 15405, 15847)
ARCHIVE = package.PACKAGE + ".zip"
REPAIR = 15509


def dump(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


@contextmanager
def staged():
    work = HERE / (".alpha-pkg-" + uuid4().hex)
    work.mkdir()
    try:
        yield work
    finally:
        package.check_work(work)
        shutil.rmtree(work)


def check_font(master, face):
    from fontTools.ttLib import TTFont
    with TTFont(BytesIO(master)) as a, TTFont(BytesIO(face)) as b:
        require(a.getBestCmap() == b.getBestCmap() and
                all(a.reader[t] == b.reader[t] for t in ("GPOS", "GDEF")), "Core mappings changed")
        require(any(f.FeatureTag == "calt" for f in b["GSUB"].table.FeatureList.FeatureRecord),
                "No conditional feature")
        for name in b["name"].names:
            if name.nameID in (1, 3, 4, 6, 16):
                require(name.toUnicode().startswith(package.FAMILY), "Unexpected derivative family")
        for key in (0, 13, 14):
            rights = [n.toUnicode() for n in a["name"].names if n.nameID == key]
            require(rights and rights == [n.toUnicode() for n in b["name"].names if n.nameID == key],
                    "Missing source attribution")
        inventory = set(map(chr, b.getBestCmap()))
        require(all(set(s) <= inventory for s in coverage.SECURITY_TITLES + coverage.TACTICAL_TITLES),
                "Unmapped auxiliary title")
        return len(inventory)


def check_runs(rt, master, blob, titles, display, plans):
    """Independently typeset the displayed spellings. Exercise added characters at run boundaries."""
    expected_modes = {s: tier + "refined" for s, (tier, _) in plans.items()}
    expected_modes[titles[REPAIR]] = "narrow"
    direct = refine.build_refined(master, expected_modes, plans)
    display = {**display, REPAIR: titles[REPAIR]}
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    require(not font.source_prefixes(display), "Reassess automatic initial spacing")
    controls = set()
    for n in display:
        text = titles[n]
        controls.update([text*2, text+" ", "  "+text, " "+text, "A"+text, text+"A",
                         "联"+text, text+"挪", text+"h", text[:-1], text[1:],
                         "j"+text, text+"自", "\u00a0"+text])
    controls -= set(titles.values())
    auxiliary = set(coverage.SECURITY_TITLES) | set(replay.fallback_words()[0])
    require(not auxiliary.intersection(titles.values()), "Ambiguous diagnostic")
    registered = font.accepted_rules(titles)[0]
    plain = {t for n, t in titles.items() if n not in registered and n not in display}
    for px in (22, 33, 44):
        with ExitStack() as stack:
            raw, trial, expected = [stack.enter_context(ctx.font_handle(sdl, ttf, data, px))
                                    for data in (master, blob, direct)]
            for n, name in display.items():
                require(draw(trial, titles[n]) == draw(expected, name),
                        f"Different short-title pixels at {n}, {px} px")
            for text in sorted(controls | auxiliary | (plain if px != 44 else set())):
                require(draw(raw, text) == draw(trial, text), f"Unexpected match for {text!r} at {px}")
    return dict(exact_per_size=len(display), boundaries_per_size=len(controls),
                auxiliary_per_size=len(auxiliary), pixels=[22, 33, 44], plain_per_ui_size=len(plain))


def earlier(rt, work, inputs, base, cases):
    """Reproduce the D1-E rendering of all 54 failures for the before column."""
    modes = {inputs.titles[n]: row["tier"] for n, row in cases.items()}
    paths, unit = replay.activate(rt, work, inputs, "AlphaEarlier", spacing.build_from_spaced(base, modes))
    samples = preview.samples(rt, paths, unit, inputs, cases)
    for n, row in cases.items():
        require([g[0] for g in samples[n]["gaps"]] == [int(row[f"gap_{s}"]) for s in p.gap.SCALES],
                f"Reference gap changed at {n}")
    return samples


def measure_all(rt, paths, unit, inputs, before, display, plans, levels, notes):
    """Measure the unpacked ZIP and all type-specific masks, including the optional markers."""
    counters = Counter()
    changes, digest, repair = {}, sha256(), None
    with p.paint.painter(rt, paths) as render:
        fallback = replay.fallback_metrics(render, unit, inputs)
        historical = json.loads((HERE / "d1-replay.json").read_bytes())["fallback"]
        overflow = {s for s, row in fallback.items() if min(row["left"]) < 0}
        require(overflow == {s for s, row in historical.items() if min(row["left"]) < 0}
                and all(fallback[s]["group"] == "diagnostic" for s in overflow),
                "Recheck unresolved literal titles")
        for n in sorted(inputs.titles):
            data = p.measure(render, inputs, n, unit["unit_font"], unit["unit_h"])
            sig = p.signature(data)
            digest.update(replay.raster_line(n, sig))
            for (rec, _), scale, margin in zip(data, p.gap.SCALES, p.pos.MARGIN, strict=True):
                require(rec["font"] == Path(package.FONT).name and
                        rec["ink"]["bounds"][0] >= inputs.layouts[scale]["border"] + margin,
                        f"Wrong file or left-edge overflow at {n}")
            types = p.types_for(inputs, n)
            limits = p.margins_for(inputs, data, types)
            individual = []
            for kind in types:
                label = "direct" if kind in inputs.direct[n] else "segment"
                gaps = p.margins_for(inputs, data, (kind,))
                individual.append(gaps)
                counters[label + "_pairs"] += 1
                counters[label + "_pass"] += p.fits(gaps)
            require(p.worst(individual) == limits and p.fits(limits), f"Layout failure at {n}: {limits}")
            counters["titles_pass"] += p.fits(limits)
            counters["titles_clear"] += min(map(min, limits)) >= 0
            if n == REPAIR:
                require(all(prefix.measurement_matches(r) and not r["prefixed_space"] for r, _ in data),
                        "Unexpected correction geometry")
                repair = dict(n=n, title=inputs.titles[n], old_clearance=before[n]["gaps"],
                              clearance=limits, widths=[w for w, _ in sig], tier="narrow")
            if n in display:
                require(all(prefix.measurement_matches(r) and not r["prefixed_space"] for r, _ in data),
                        f"Drawing disagrees with measurement at {n}")
                name = display[n]
                changes[n] = dict(original=inputs.titles[n], display=name, reason=notes[n],
                                  ids=sorted(i for i, primary in inputs.aliases.items() if primary == n),
                                  type_count=len(types), old_clearance=before[n]["gaps"], clearance=limits,
                                  widths=[w for w, _ in sig], tier=plans[name][0], deltas=plans[name][1],
                                  reserve_cap=fit.LIMITS[levels[n]])
            if counters["titles_pass"] % 1500 == 0:
                print("Rendered", counters["titles_pass"], flush=True)
    require(repair and (counters["titles_pass"], counters["direct_pass"], counters["segment_pass"]) ==
            (5392, 9357, 1185), "Incomplete acceptance")
    return dict(counts=dict(counters), changes=changes, raster_sha256=digest.hexdigest(),
                coverage_repair=repair, diagnostic_overflow=len(overflow),
                fallback_count=len(fallback), fallback_sha256=replay.sha(dump(fallback)))


def outputs(source):
    sources = {"smiley": source}
    license_bytes = (OUT / package.LICENSE).read_bytes()
    require(replay.sha(license_bytes) == LICENSE_SHA, "Check v2.0.1 upstream license")
    instructions = (OUT / package.INSTRUCTIONS).read_bytes()
    with p.paint.runtime() as rt, p.paint.scratch_space() as temp, staged() as work:
        _, stable = rt.iso.check_baseline()
        inputs = p.load_all(rt, temp, sources, build_fonts=False)
        base = replay.expanded_base(sources, inputs.titles)
        cases, display, notes = fit.load_cases(inputs.titles)
        require(sum(inputs.titles[n] != name for n, name in display.items()) == 39,
                "The Alpha selection changed")
        plans, levels = fit.final_plans(rt.cairo, base, cases, display)
        master = coverage.extend(base, source, full=True)
        print("Replaying D1-E and building Alpha", flush=True)
        before = earlier(rt, temp, inputs, base, cases)
        # Adding all source characters alters auto-hinting at a few boundaries.
        # For 15509 the original style uses no conditional substitution.
        paths, unit = replay.activate(rt, temp, inputs, "AlphaUnadjusted", master)
        before.update(preview.samples(rt, paths, unit, inputs, [REPAIR]))
        require(inputs.titles[REPAIR] == "哈特内克战斗群" and not p.fits(before[REPAIR]["gaps"]),
                "Review the full-coverage correction")
        face = font.build(master, inputs.titles, display, plans=plans, narrow=(REPAIR,))
        points = check_font(master, face)
        require(points == 9440, "Unexpected character coverage")
        print("Title font", points, replay.sha(face), flush=True)
        blob = package.make_zip(face, license_bytes, instructions)
        require(blob == package.make_zip(face, license_bytes, instructions), "Nonrepeatable archive")
        package_report = package.verify_zip(rt, work, blob)
        paths, unit = package.open_enabled(rt, work)
        actual = (work / "user" / package.PACKAGE / package.FONT).read_bytes()
        require(actual == face, "Unpacked font mismatch")
        checks = check_runs(rt, master, actual, inputs.titles, display, plans)
        print("Verified packaged font", checks, flush=True)
        result = measure_all(rt, paths, unit, inputs, before, display, plans, levels, notes)
        after = preview.samples(rt, paths, unit, inputs, EXAMPLES)
        images = {f"d1-alpha-{px}.png": preview.board(rt, source, EXAMPLES, before, after, index,
                                                       labels=("D1-E", "Alpha 1"))
                  for index, px in enumerate(fit.SIZES)}
        _, baseline, _, mounted = package.new_context(rt, work, False)
        require(baseline["unit"] == inputs.unit and mounted == [package.BASE_PACKAGE],
                "Withdrawal after drawing failed")
        p.check_assets(rt, inputs)
        require(rt.iso.digest(inputs.catalog) == replay.baseline()[0]["assets_sha256"], "Changed game data")
    result.update(package=package_report, codepoints=points, live=False, restored=True,
                  anchor=p.ANCHOR, scales=p.gap.SCALES, margins=p.pos.MARGIN, rules=checks,
                  source_sha256=coverage.SOURCE_SHA, master_sha256=replay.sha(master),
                  images={name: replay.sha(data) for name, data in images.items()},
                  inputs={key: replay.sha((HERE / key).read_bytes()) for key in
                          ("d1-acceptance.json", "d1-remaining.csv", "d1-alpha-names.csv")})
    report = dump(result)
    manifest = dict(build=25892462, version="D1 Alpha 1", channel="alpha", live_game_tested=False,
                    language="chi", automatic_language_isolation=False, base_version="v1.5.1",
                    base_zip_sha256=stable["zip_sha256"], archive=ARCHIVE, zip_sha256=replay.sha(blob),
                    files_sha256=package_report["files_sha256"], report_sha256=replay.sha(report),
                    report="../../reports/dynamic-font-feasibility/stage2/d1-alpha.json")
    return {**{HERE / name: data for name, data in images.items()}, HERE / "d1-alpha.json": report,
            OUT / "manifest.json": dump(manifest), OUT / ARCHIVE: blob}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use FontTools 4.69.1")
    source = ctx.load_source(args.archives / ctx.ARCHIVES["smiley"][2])
    for dest, data in outputs(source).items():
        require(dest == dest.resolve() and dest.parent in (OUT, HERE) and not dest.is_symlink(),
                "Unsafe archive destination")
        if args.record:
            dest.write_bytes(data)
        else:
            require(dest.read_bytes() == data, "Different archived result for " + dest.name)
        print(dest.name, replay.sha(data))


if __name__ == "__main__":
    main()
