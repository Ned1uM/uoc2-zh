"""D1 Alpha 5. One optional title font for v1.5.1 and the pinned v1.5.2 review."""
import argparse
from collections import Counter
from functools import partial
from pathlib import Path
import sys

import d1_a3_reinforcement as menu
import d1_a4 as prior
import d1_a5_font as font
import d1_a5_roster as roster
import d1_a5_select as select
import d1_a5_sheet as sheet
import d1_paint as paint
import d1_serif as ab
import d1_serif_fit as fit
import d1_serif_package as package
import d1_serif_security as guards
from d1_paint import require

HERE = Path(__file__).resolve().parent
EDITION = package.A5


def outputs(rt, work, source, stable, control, *, refit=False):
    baseline = fit.load(rt, work, stable, layouts=menu.layouts(rt))
    data, review = roster.augment(rt, work, baseline)
    print("Corpus", review["counts"], flush=True)
    generated = guards.generated(rt, data)
    selection = select.select(rt, work, data, control, generated, stable, refit=refit)
    chosen, breaks, _, _, _, _ = selection
    require(all(plan[2] == data.titles[n] for n, (plan, _) in chosen.items()), "Changed spelling")
    require(not any(r.marker < scale//50 for _, rows in chosen.values()
                    for r, scale in zip(rows, select.SCALES, strict=True)), "Emblem clearance failed")
    scope = dict(inactive_markers=[], shared_title=11236, revised_key=11235,
                 kinds=sorted(data.direct[11236]), old_exemption_removed=True)
    require(review["white"]["11235"]["test_n"] == 11236 and
            "ss_wpzgr_dlc10" in scope["kinds"], "Unexpected 17th division coverage")
    review["double_sizes"] = dict(Counter(chosen[n][0][0] for n in breaks))
    review["new_doubles"] = len(set(breaks) - stable.keys())
    ids = [b for _, _, b, *_ in sheet.records(data, review)]
    print("Fitted", len(chosen), review["double_sizes"], flush=True)
    return prior.outputs(rt, work, source, data, control, generated, selection, scope,
                         edition=EDITION, build=font.build, audit_lines=font.audit,
                         compare=partial(sheet.compare, review=review), sample_ids=ids,
                         extra_inputs=(select.TABLE, "../../../release/d1-alpha4/manifest.json"),
                         extra=dict(review=review))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--record", action="store_true", help="Write verified artifacts instead of comparing")
    parser.add_argument("--refit", action="store_true", help="Also remeasure the saved size choices")
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--source", type=Path)
    src.add_argument("--fetch", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(args.wheel.resolve()))
    import fontTools
    require(fontTools.__version__ == "4.69.1", "Use the verified FontTools version")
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
