"""D1-E offline acceptance of the joint title mix, including the remaining A initials."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_combined as joint
import d1_preview as preview
import d1_profiles as p
import d1_replay as replay
from d1_paint import require

EXAMPLES = (10375, 11018, 15939, 11929, 11640, 13257, 11612)


def boundaries(rt, base, blob, originals, titles, edits, aliases):
    """Check real GSUB boundaries outside the registered whole strings."""
    import d1_context as ctx
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    draw = ctx.renderer(sdl, ttf)
    registered = {titles[n] for n in originals} | {" " + titles[n] for n in aliases}
    probes = set()
    for n in edits:
        text = titles[n]
        probes.update(("A"+text, text+"A", text*2, text+" ", "  "+text))
        if n not in aliases:
            probes.add(" "+text)
    probes -= registered
    for px in (22, 33):
        with ctx.font_handle(sdl, ttf, base, px) as plain, ctx.font_handle(sdl, ttf, blob, px) as mixed:
            for value in sorted(probes):
                require(draw(plain, value) == draw(mixed, value), f"Unexpected substitution at {value!r}")
    return len(probes) * 2


def old_samples(rt, work, inputs, source, old, previous):
    import d1_prefix as prefix
    import d1_spacing as sp
    small = prefix.base_font(source, inputs.titles.values())
    samples = {inputs.titles[n]: old[n] for n in EXAMPLES if n in old}
    paths, unit = replay.activate(rt, work, inputs, "D1Earlier", sp.build_from_spaced(small, samples))
    before = preview.samples(rt, paths, unit, inputs, EXAMPLES)
    for n in EXAMPLES:
        require(replay.raster_line(n, before[n]["signature"]) ==
                replay.raster_line(n, previous["original"][str(n)]), "Unverified earlier example")
    return before


def remaining(report):
    """One row per unresolved display string. Trial columns are never treated as adopted."""
    variants = json.loads((HERE / "d1-mixed-spacing.json").read_bytes())["titles"]
    table = StringIO(newline="")
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["n", "title", "failed_types", "tier", "gap_100", "gap_150",
                     "body_hits_100", "body_hits_150", "trial_gap_100", "trial_gap_150"])
    for n, row in sorted(report["failures"].items()):
        trial = variants[str(n)]
        require(not trial["passes"], "Unexpected residual")
        actual = p.worst(list(row["types"].values()))
        # A passing type may still govern the minimum subtitle gap. Compare only
        # the portrait gaps reported here with the full set of types.
        require([g[0] for g in actual] == [g[0] for g in trial["old"]["clearance"]],
                "Residual portrait gap changed")
        writer.writerow([n, trial["text"], len(row["types"]), trial["prior"],
                         *[g[0] for g in actual], *[hits[1] for hits in row["max_hits"]],
                         *[g[0] for g in trial["new"]["clearance"]]])
    return table.getvalue().encode()


def outputs(sources):
    """Check all known pairs against a single 670-codepoint candidate and its negative controls."""
    import d1_initial as initial
    import d1_mixed_spacing as spacing
    previous = json.loads((HERE / "d1-replay.json").read_bytes())
    first = json.loads((HERE / "d1-combined.json").read_bytes())
    old, aliases, tighter, repairs, plans = joint.choices()
    initials = initial.load_selection()
    additional, mixed_plans = spacing.load_refinements()
    require(not set(initials) & set(additional) and
            set(initials | additional) <= set(map(int, first["failures"])), "Second pass overlaps first")
    require(not set(plans) & set(mixed_plans), "Repeated spacing targets")
    edits = aliases | tighter | repairs | initials | additional
    mapping = old | edits
    plans.update(mixed_plans)
    with p.paint.runtime() as rt, p.paint.scratch_space() as work:
        inputs = p.load_all(rt, work, sources, build_fonts=False)
        base = replay.expanded_base(sources, inputs.titles)
        require(replay.sha(base) == previous["expanded_base_sha256"], "Different base")
        before = old_samples(rt, work, inputs, sources["smiley"], old, previous)
        expected = joint.reference(rt, work, inputs, base, edits, aliases, plans, initials=initials)
        print("Confirmed candidate edits", len(edits), flush=True)
        blob = joint.build(base, inputs.titles, mapping, aliases, plans, initials=initials)
        controls = boundaries(rt, base, blob, mapping, inputs.titles, edits, aliases | initials)
        print("Boundary rasters", controls, flush=True)
        paths, unit = replay.activate(rt, work, inputs, "D1Acceptance", blob)
        report = joint.assess(rt, paths, unit, inputs, expected, previous)
        for n, prior in first["changes"].items():
            current = report["changes"][int(n)]
            require(json.loads(json.dumps(current)) == prior, f"Lost prior adjustment at {n}")
        for n, row in report["failures"].items():
            require(json.loads(json.dumps(row)) == first["failures"][str(n)], f"Different residual at {n}")
        after = preview.samples(rt, paths, unit, inputs, EXAMPLES)
        images = {f"d1-acceptance-{px}.png": preview.board(
            rt, sources["smiley"], EXAMPLES, before, after, i) for i, px in enumerate((22, 33))}
        _, original = p.paint.isolated(rt, work)
        require(original == inputs.unit, "Rollback failed")
        p.check_assets(rt, inputs)
        require(rt.iso.digest(inputs.catalog) == replay.baseline()[0]["assets_sha256"], "Changed assets")
    print(report["counts"], flush=True)
    report.update(build=25892462, live=False, restored=True, anchor=p.ANCHOR,
                  scales=p.gap.SCALES, margins=p.pos.MARGIN, codepoints=previous["codepoints"],
                  font_sha256=replay.sha(blob), boundary_rasters=controls, initials=initials,
                  mixed_spacing=additional, registered=len(mapping), aliases=len(aliases | initials),
                  examples={n: dict(before=before[n], after=after[n]) for n in EXAMPLES},
                  inputs={name: replay.sha((HERE / name).read_bytes()) for name in
                          ("d1-combined.json", "d1-initial.json", "d1-mixed-spacing.json")},
                  images={name: replay.sha(raw) for name, raw in images.items()})
    table = remaining(report)
    report["remaining_sha256"] = replay.sha(table)
    return {**images, "d1-remaining.csv": table,
            "d1-acceptance.json": (json.dumps(report, indent=2)+"\n").encode()}


if __name__ == "__main__":
    p.paint.run_cli(outputs)
