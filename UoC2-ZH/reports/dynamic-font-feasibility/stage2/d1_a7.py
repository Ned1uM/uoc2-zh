"""Build D1 Alpha 7 against the frozen base v1.5.3-rc.1 dictionary fingerprint."""
import argparse
import csv
from functools import partial
from io import StringIO
from pathlib import Path
import sys

import d1_a4 as pipeline
import d1_a6_font as font
import d1_a6_select as prior
import d1_a7_roster as roster
import d1_a7_select as design
import d1_a7_sheet as sheet
import d1_paint as paint
import d1_serif as serif
import d1_serif_security as guards
from d1_paint import require


HERE = Path(__file__).resolve().parent
EDITION = design.EDITION


def load_fonttools(wheel):
    sys.path.insert(0, str(wheel.resolve(strict=True)))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use FontTools 4.69.1")


def pair_table(editions):
    previous, current = editions[-2:]
    out = StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(("n", "key", "test_n", "previous", "title", "direct", "conditional"))
    for n, row in sorted(current.items()):
        writer.writerow((n, row["key"], row["test_n"], previous[n]["title"], row["title"],
                         " ".join(row["direct"]), " ".join(row["conditional"])))
    return out.getvalue().encode()


def counts(rows):
    direct, inferred = set(), set()
    by_text = {}
    for row in rows.values():
        label = row["title"]
        by_text[label] = row["test_n"]
        direct.update((label, kind) for kind in row["direct"])
        inferred.update((label, kind) for kind in row["conditional"])
    return dict(short_keys=len(rows), titles=len(by_text), direct=len(direct),
                conditional=len(inferred-direct), known_pairs=len(direct | inferred))


def build(rt, work, versions, source_path, *, preflight=False):
    source, _, titles = serif.inputs(rt, source_path or rt.p.FONT_DIR / serif.FONT)
    data, editions, subtitles, checked = roster.load(rt, work, titles, versions)
    before, after = editions[-2:]
    white = {n: row["title"] for n, row in after.items() if row["title"] != before[n]["title"]}
    blue = {kind for kind, labels in subtitles.items() if labels[-1] != labels[-2]}
    old_titles = {row["title"] for row in before.values()}
    candidate_first = sorted(set(white.values()) - old_titles)
    print("Resolved candidate", counts(after), flush=True)
    print(f"Changed official short keys {len(white)}, new distinct titles {len(candidate_first)}, "
          f"changed blue types {len(blue)}", flush=True)
    control = design.subset(source)
    generated = guards.generated(rt, data)
    reviewed = design.read_breaks(data.titles, design.BREAKS)
    selection = design.select(rt, work, data, control, generated, reviewed)
    if preflight:
        print(f"Preflight: {len(selection[0])} covered titles, {len(selection[1])} compound titles", flush=True)
        return {}
    sample_records = sheet.samples(data, editions, selection)
    compare = partial(sheet.compare, records=sample_records, subtitles=subtitles, compounds=selection[1])
    extras = (design.BREAKS.name,) if design.BREAKS.exists() else ()
    return pipeline.outputs(
        rt, work, source, data, control, generated, selection, dict(inactive_markers=[]),
        edition=EDITION, build=design.build_font, audit_lines=font.audit, compare=compare,
        sample_ids=sorted({test_n for test_n, _ in sample_records.values()}), tracking=prior.TRACKING,
        archive_options=dict(single_limit=prior.INK, model_limit=prior.MODEL),
        extra_boundary=("Buffs", "1st Buffs", "皇家东肯特团（Buffs）", "皇家东肯特团（Buﬀs）第4营"),
        extra_inputs=("d1-a6.json", prior.TABLE, *extras), paired=versions[-1],
        extra_artifacts={"d1-a7-designs.csv": design.design_table(selection),
                         "d1-a7-candidate-pairs.csv": pair_table(editions)},
        extra=dict(dictionary_fingerprints=[item.fingerprint() for item in versions],
                   dictionary_coverage={item.version: counts(rows)
                                        for item, rows in zip(versions, editions, strict=True)},
                   candidate_delta=dict(changed_short_keys=white, new_distinct_titles=candidate_first,
                                        changed_subtitle_types=sorted(blue)),
                   inventory=checked, tracking=prior.TRACKING, single_offset=prior.OFFSET,
                   visual_reference_native_scale=150, tutorial_95_unit_20=roster.tutorial_names(rt, versions, editions)),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    roster.add_arguments(parser)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--source", type=Path, help="Verified Noto Serif source; defaults to the original game font")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--record", action="store_true", help="Write the new Alpha 7 artifacts")
    mode.add_argument("--preflight", action="store_true", help="Complete the native fit without writing a package")
    args = parser.parse_args()
    versions = roster.dictionaries(args)
    load_fonttools(args.wheel)
    with paint.scratch_space() as work, roster.isolated_runtime(work, versions[0]), paint.runtime() as rt:
        outputs = build(rt, work, versions, args.source, preflight=args.preflight)
    for path, data in outputs.items():
        require(path == path.resolve() and path.parent in (HERE, EDITION.release)
                and not path.is_symlink(), f"Unsafe Alpha 7 artifact path: {path}")
        if args.record:
            path.write_bytes(data)
        else:
            require(path.read_bytes() == data, f"Alpha 7 reconstruction differs at {path.name}")
        print(path.name, serif.sha(data))


if __name__ == "__main__":
    main()
