"""One tested baseline for every registered single line. Keep independent compound placements."""
import csv
from functools import partial
import json
from pathlib import Path

import d1_a4_select as vertical
import d1_a5_select as prior
import d1_a6_font as font
import d1_paint as paint
import d1_serif as ab
import d1_serif_fit as fit
from d1_paint import require

HERE = Path(__file__).resolve().parent
TABLE = "d1-a6-designs.csv"
OFFSET = -319
INK, MODEL = 25, 4
TRACKING = {'党卫军第2“帝国”装甲师': 10, '党卫军第3“骷髅”装甲师': 10}
BUILD = partial(font.build, tracking=TRACKING)


def fixed(probes):
    rows = tuple(project(OFFSET) for project in probes)
    if all(r.ok(s, INK) for r, s in zip(rows, vertical.SCALES, strict=True)):
        return OFFSET, rows


def designs(titles, table=HERE / TABLE):
    """The table omits ordinary, unprefixed, full-size single lines."""
    choices = {n: (22, False, t) for n, t in titles.items()}
    breaks, prefixes, changed = {}, set(), set()
    with table.open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n, size = int(row["n"]), int(row["size"])
            a, b = row["first"], row["second"]
            text = a+b
            require(a and titles.get(n) == text and n not in changed and
                    row["prefix"] in ("0", "1") and row["half"] in ("0", "1"), f"Stale design {n}")
            half = row["half"] == "1"
            prefix = row["prefix"] == "1"
            if b:
                require(12 <= size <= 14 and not prefix, f"Invalid compound {n}")
                breaks[n] = a, b
            else:
                require(14 <= size <= 22 and (size < 22 or half or prefix), f"Invalid single {n}")
            require((size == 22 and not half) or half == bool(ab.PUNCT.intersection(text)),
                    f"Unverified punctuation plan {n}")
            if prefix:
                prefixes.add(n)
            choices[n] = size, half, text
            changed.add(n)
    require(choices[14335] == (22, False, "近卫第73步兵师") and
            all(choices[n] == (17, True, text) for n, text in zip((12549, 13258), TRACKING, strict=True)),
            "Approved single-line samples changed")
    require(breaks[11236] == ('党卫军第17“古兹·冯·伯利辛根”', '装甲掷弹兵师'), "17th split changed")
    return choices, breaks, prefixes


def refit_singles(rt, work, data, control, *, targets=None, postscript=font.POSTSCRIPT, min_size=13):
    """Search in descending order. Project at the real widget anchor to preserve pixel rounding."""
    targets = data.titles if targets is None else targets
    pending = {n for n in targets if data.titles[n] not in TRACKING}
    selected = {}
    for i, (size, half) in enumerate(fit.STEPS):
        if size < min_size:
            break
        keys = sorted(n for n in pending if i != 1 or ab.PUNCT.intersection(data.titles[n]))
        if not keys:
            continue
        family = f"Tier{i}"
        face = fit.uniform(control, "".join(data.titles[n] for n in keys), size, half,
                           postscript=postscript)
        paths, unit = paint.isolated(rt, work, family, face)
        with paint.painter(rt, paths) as draw:
            for n in keys:
                text = data.titles[n]
                coverage = []
                probes = [vertical.projector(draw, data, n, text, unit["unit_font"], s,
                                              filename=family+"-Bold.ttf", coverage=coverage)
                          for s in vertical.SCALES]
                pick = fixed(probes)
                if pick and all(h*100 <= MODEL*a for h, a in coverage):
                    selected[n] = size, half and bool(ab.PUNCT.intersection(text)), any(r.prefix for r in pick[1])
                    pending.remove(n)
        print("Single", size, half, "remaining", len(pending), flush=True)
    return selected, pending


def changes(stable, choices, breaks):
    """Compare by the exact displayed string. A synthetic test ID may have been reused."""
    review = json.loads((HERE / "d1-a5.json").read_bytes())["review"]
    old = stable | {r["test_n"]: r["text"] for r in review["white"].values()}
    previous, pairs, *_ = prior.designs(stable, old)
    by_text = {text: n for n, text in old.items()}
    updated, larger, smaller, to_single, to_double = {}, [], [], [], []
    same = 0
    for n, (size, _, text) in choices.items():
        a = by_text.get(text)
        if n in breaks:
            if pairs.get(a) != breaks[n]:
                updated[n] = breaks[n]
            if a is not None and a not in pairs:
                to_double.append(n)
        elif a in pairs:
            to_single.append(n)
        elif a is not None:
            delta = size - previous[a][0]
            if delta:
                (larger if delta > 0 else smaller).append(n)
            else:
                same += 1
    return updated, dict(larger=len(larger), same=same, smaller=sorted(smaller),
                         to_single=sorted(to_single), to_double=sorted(to_double))


def select(rt, work, data, control, generated, stable, *, refit=False):
    choices, breaks, prefixes = designs(data.titles)
    updated, delta = changes(stable, choices, breaks)
    if refit:
        singles, pending = refit_singles(rt, work, data, control)
        require(pending == set(breaks), f"Review line breaks {pending ^ set(breaks)}")
        pairs, failed = prior.pairs(rt, work, data, control, breaks)
        expected = {n: (s, half, n in prefixes) for n, (s, half, text) in choices.items() if text not in TRACKING}
        require(not failed and singles | pairs == expected, "Review fitted tiers")
    # The actual archive is checked again for BOTH coverage ratios on every model,
    # including the two explicitly tracked strings and supplemental guards.
    result = vertical.position(rt, work, data, control, generated, frozenset(), choices, breaks,
                               prefixes, updated, build=BUILD, double_levels=prior.DOUBLE, single=fixed)
    return result, delta
