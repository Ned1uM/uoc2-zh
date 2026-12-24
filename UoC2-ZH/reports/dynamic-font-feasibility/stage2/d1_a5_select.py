"""Fit the union of the stable and reviewed names using the original three raster targets."""
import csv
from pathlib import Path

import d1_a3_double as double
import d1_a4_select as vertical
import d1_a5_font as font
import d1_paint as paint
import d1_serif as ab
import d1_serif_fit as fit
from d1_paint import require

HERE = Path(__file__).resolve().parent
TABLE = "d1-a5-designs.csv"
SCALES = vertical.SCALES
# All markers apply, even for the 17th: the new translation unifies two different keys.
DOUBLE = vertical.DOUBLE + (135, -46, -91, 180, -137, -182)


def singles(rt, work, data, control, pending):
    """Measure each new full title from original size down, including stock punctuation first."""
    selected = {}
    pending = set(pending)
    for step, (size, half) in enumerate(fit.STEPS):
        keys = sorted(n for n in pending if step != 1 or ab.PUNCT.intersection(data.titles[n]))
        if not keys:
            continue
        text = "".join(data.titles[n] for n in keys)
        face = fit.uniform(control, text, size, half, postscript=font.POSTSCRIPT)
        family = f"Single{step}"
        paths, unit = paint.isolated(rt, work, family, face)
        with paint.painter(rt, paths) as draw:
            for n in keys:
                title = data.titles[n]
                tests = [vertical.projector(draw, data, n, title, unit["unit_font"], s,
                                            filename=family+"-Bold.ttf") for s in SCALES]
                pick = vertical.choose(tests, vertical.STOCK+vertical.UP if size == 22 else vertical.SCALED)
                if pick:
                    compact = half and bool(ab.PUNCT.intersection(title))
                    selected[n] = size, compact, any(row.prefix for row in pick[1])
                    pending.remove(n)
        print("Single", size, half, len(keys), "remaining", len(pending), flush=True)
    return selected, pending


def designs(base, titles, *, table=HERE / TABLE):
    """Preserve the old designs outside the reviewed delta, then refit every vertical position."""
    require(all(titles.get(n) == text for n, text in base.items()), "Original repertoire changed")
    choices, breaks, prefixes, _ = vertical.designs(base)
    changed, delta = {}, {}
    with table.open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["n"])
            size = int(row["size"])
            first, second = row["first"], row["second"]
            text = first + second
            require(n not in delta and titles.get(n) == text and first and
                    row["half"] in ("0", "1") and row["prefix"] in ("0", "1"), f"Invalid design at {n}")
            compact, prefix = row["half"] == "1", row["prefix"] == "1"
            if second:
                require(12 <= size <= 14 and not prefix, f"Review two-line readability at {n}")
                changed[n] = breaks[n] = (first, second)
            else:
                require(14 <= size <= 22 and n not in breaks, f"Invalid single row at {n}")
            require((not compact or ab.PUNCT.intersection(text)) and
                    (size == 22 or compact == bool(ab.PUNCT.intersection(text))), f"Punctuation drift at {n}")
            choices[n] = (size, compact, text)
            if prefix:
                prefixes.add(n)
            delta[n] = (size, compact, prefix)
    require(delta.keys() == (titles.keys() - base.keys()) | {11236}, "Incomplete or excessive design delta")
    require(breaks[11236] == ('党卫军第17“古兹·冯·伯利辛根”', '装甲掷弹兵师'), "17th split changed")
    return choices, breaks, prefixes, changed, delta


def select(rt, work, data, control, generated, base, *, refit=False):
    choices, breaks, prefixes, changed, delta = designs(base, data.titles)
    if refit:
        first, pending = singles(rt, work, data, control, data.titles.keys() - base.keys())
        require(pending == set(changed) - {11236}, "Review the single-line cutover")
        second, failed = pairs(rt, work, data, control, changed)
        require(not failed and first | second == delta, "Review the saved tiers and semantic breaks")
    return vertical.position(rt, work, data, control, generated, frozenset(), choices, breaks,
                             prefixes, changed, build=font.build, double_levels=DOUBLE)


def pairs(rt, work, data, control, breaks):
    """Select the largest measured size at a reviewed semantic break, without dropping any characters."""
    pending, selected = set(breaks), {}
    for size in sorted(double.DESIGNS, reverse=True):
        if not pending:
            break
        rows = {data.titles[n]: breaks[n] for n in sorted(pending)}
        outlines, aliases = double.append(control, rows, design=dict.fromkeys(rows, size))
        face, points = double.reference(outlines, aliases)
        family = f"Pair{size}"
        paths, unit = paint.isolated(rt, work, family, face)
        style = unit["unit_font"]
        with paint.painter(rt, paths) as draw:
            for n in sorted(pending):
                title = data.titles[n]
                word = points[title]
                tests = [vertical.projector(draw, data, n, word, style, s, filename=family+"-Bold.ttf")
                         for s in SCALES]
                pick = vertical.choose(tests, DOUBLE)
                if not pick:
                    continue
                gaps = []
                for s in SCALES:
                    at = data.layouts[s]["title_anchor_after_shadow"][0], vertical.ANCHOR*s//100
                    _, raw = draw(paint.without_shadow(style), word, s, at)
                    gaps.append(double.line_gap(raw))
                if all(g >= s//50 for s, g in zip(SCALES, gaps)):
                    selected[n] = size, bool(ab.PUNCT.intersection(title)), False
                    pending.remove(n)
        print("Double", size, "remaining", sorted(pending), flush=True)
    return selected, pending
