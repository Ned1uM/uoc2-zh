"""D1 Alpha 6. One optional title font for v1.5.1 and the pinned v1.5.2 review."""
import argparse
from collections import Counter
from functools import partial
from pathlib import Path
import sys

import d1_a3_reinforcement as menu
import d1_a4 as prior
import d1_a6_font as font
import d1_a5_roster as roster
import d1_a6_select as select
import d1_a6_sheet as sheet
import d1_paint as paint
import d1_serif as ab
import d1_serif_fit as fit
import d1_serif_package as package
import d1_serif_security as guards
from d1_paint import require

HERE = Path(__file__).resolve().parent
EDITION = package.A6
REVIEW = "40ec303563cd33dccd73df2fc23b4e4357bf020e"


def outputs(rt, work, source, stable, control, *, refit=False):
    baseline = fit.load(rt, work, stable, layouts=menu.layouts(rt))
    data, review = roster.augment(rt, work, baseline, review=REVIEW, white_count=500,
                                   union=(5392, 443, 20, 5815))
    print("Corpus", review["counts"], flush=True)
    generated = guards.generated(rt, data)
    selection, delta = select.select(rt, work, data, control, generated, stable, refit=refit)
    chosen, breaks, _, _, lines, offsets = selection
    require(all(value == select.OFFSET for title, value in offsets.items() if title not in lines),
            "A single line escaped the common offset")
    for n in (12549, 13258):
        rows = chosen[n][1]
        require([r.bounds for r in rows] == [[59, 14, 236, 35], [90, 20, 354, 49], [118, 29, 472, 66]],
                f"Unexpected tracked sample bounds {n}")
    require([r.bounds for r in chosen[14335][1]] ==
            [[79, 12, 236, 37], [119, 17, 355, 53], [158, 24, 471, 71]], "73rd shifted")
    require(all(plan[2] == data.titles[n] for n, (plan, _) in chosen.items()), "Changed spelling")
    require(not any(r.marker < scale//50 for _, rows in chosen.values()
                    for r, scale in zip(rows, select.vertical.SCALES, strict=True)), "Emblem clearance failed")
    scope = dict(inactive_markers=[], shared_title=11236, revised_key=11235,
                 kinds=sorted(data.direct[11236]), old_exemption_removed=True)
    require(review["white"]["11235"]["test_n"] == 11236 and
            "ss_wpzgr_dlc10" in scope["kinds"], "Unexpected 17th division coverage")
    review["double_sizes"] = dict(Counter(chosen[n][0][0] for n in breaks))
    review["new_doubles"] = len(set(breaks) - stable.keys())
    ids = [b for _, _, b, *_ in sheet.records(data, review)]
    print("Fitted", len(chosen), review["double_sizes"], flush=True)
    return prior.outputs(rt, work, source, data, control, generated, selection, scope,
                         edition=EDITION, build=select.BUILD, audit_lines=font.audit,
                         compare=partial(sheet.compare, review=review), sample_ids=ids,
                         tracking=select.TRACKING,
                         archive_options=dict(single_limit=select.INK, model_limit=select.MODEL),
                         extra_inputs=(select.TABLE, select.prior.TABLE, "d1-a5.json",
                                       "../../../release/d1-alpha5/manifest.json"),
                         extra=dict(review=review, tracking=select.TRACKING, single_offset=select.OFFSET,
                                    versus_alpha5=delta))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--baseline", type=Path, help="Directory of the verified v1.5.1 package")
    parser.add_argument("--record", action="store_true", help="Write verified artifacts instead of comparing")
    parser.add_argument("--refit", action="store_true", help="Also remeasure the saved size choices")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", type=Path)
    src.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wheel.resolve()))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use the verified FontTools version")
    if args.baseline:
        import d1_candidates as native
        native.p.INSTALLED = args.baseline.resolve(strict=True)
    with paint.runtime() as rt, paint.scratch_space() as work:
        source, _, stable = ab.inputs(rt, args.source)
        files = outputs(rt, work, source, stable, font.subset(source), refit=args.refit)
    for path, blob in files.items():
        require(path.resolve() == path and path.parent in (HERE, EDITION.release)
                and not path.is_symlink(), "Unsafe output path")
        if args.record:
            path.write_bytes(blob)
        else:
            require(path.read_bytes() == blob, f"Archived output differs at {path.name}")
        print(path.name, ab.sha(blob))


if __name__ == "__main__":
    main()
