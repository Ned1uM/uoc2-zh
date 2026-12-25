"""Preserve proven designs and refit affected complete titles on the three native rasters."""
import csv
from io import StringIO
from pathlib import Path

import d1_a3_font as a3
import d1_a4_select as vertical
import d1_a5_select as double
import d1_a6_font as font
import d1_a6_select as prior
import d1_serif_package as package
import d1_serif_font as serif
from d1_paint import require


HERE = Path(__file__).resolve().parent
EDITION = package.A7
SCALES = vertical.SCALES
BREAKS = HERE / "d1-a7-breaks.csv"
BUFFS = "皇家东肯特团（Buffs）第4营"


def build_font(control, plans, lines, offsets):
    tracking = {text: amount for text, amount in prior.TRACKING.items() if text in plans}
    blob, state, aliases = font.build(control, plans, lines, offsets, tracking=tracking,
                                    postscript=EDITION.postscript)
    if BUFFS not in plans:
        return blob, state, aliases

    import fontTools.subset  # Registers lookup remapping on the OpenType table classes.

    with serif._open(control) as source, serif._open(blob) as face:
        cmap = source.getBestCmap()
        f, ff = cmap[ord("f")], cmap[0xFB00]
        original = source["GSUB"].table.LookupList.Lookup
        first, = (i for i, lookup in enumerate(original) for subtable in lookup.SubTable
                  for ligature in getattr(getattr(subtable, "ExtSubTable", subtable), "ligatures", {}).get(f, ())
                  if ligature.Component == [f] and ligature.LigGlyph == ff)
        table = face["GSUB"].table
        end = len(original)
        total = len(table.LookupList.Lookup)
        require(first in serif._feature_indexes(table, "liga") and end < total
                and not getattr(table, "FeatureVariations", None), "Unexpected source Latin layout")
        # Match the entire input string while the two f glyphs are still separate.
        # Both old and new lookup groups keep their own ordering and all references.
        order = [*range(first), *range(end, total), *range(first, end)]
        table.LookupList.subset_lookups(order)
        table.FeatureList.subset_lookups(order)
        return serif._save(face), state, aliases


def subset(source):
    return a3.subset(source, family=EDITION.family, version="0.7", alpha=7)


def read_breaks(titles, path):
    if not path.exists():
        return {}
    by_text = {text: n for n, text in titles.items()}
    pairs = {}
    with path.open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            a, b = row["first"], row["second"]
            n = by_text.get(a+b)
            require(n is not None and n not in pairs and a and b, f"Stale reviewed break: {a!r} / {b!r}")
            pairs[n] = a, b
    return pairs


def select(rt, work, data, control, generated, reviewed):
    previous = {n: text for n, text in data.titles.items() if n < 40000}
    choices, breaks, prefixes = prior.designs(previous)
    revisions = {}

    def fit_changed(targets, directory):
        directory.mkdir()
        for n in targets:
            choices.pop(n, None)
            breaks.pop(n, None)
        prefixes.difference_update(targets)
        selected, remaining = prior.refit_singles(
            rt, directory, data, control, targets=targets, postscript=EDITION.postscript, min_size=14,
        )
        require(targets == selected.keys() | remaining and not remaining - reviewed.keys(),
                f"Review new or conflicting line breaks: {[(n, data.titles[n]) for n in sorted(remaining - reviewed.keys())]}")
        compounds = {n: reviewed[n] for n in remaining}
        pairs, failures = double.pairs(rt, directory, data, control, compounds)
        require(not failures, f"Unfitted reviewed compounds: {[(n, data.titles[n]) for n in sorted(failures)]}")
        breaks.update(compounds)
        revisions.update(compounds)
        for n, (size, half, prefix) in (selected | pairs).items():
            choices[n] = size, half, data.titles[n]
            if prefix:
                prefixes.add(n)

    def place(directory):
        directory.mkdir()
        return vertical.position(
            rt, directory, data, control, generated, frozenset(), choices, breaks,
            prefixes, revisions, build=build_font, double_levels=double.DOUBLE,
            single=prior.fixed, model_limit=prior.MODEL,
        )

    changed = set(data.titles) - previous.keys()
    if changed:
        fit_changed(changed, work / "new")
    print("Reused designs", len(previous), "new", len(changed), flush=True)
    try:
        result = place(work / "anchor")
    except vertical.UnfittedPositions as error:
        retest = {n for _, n in error.failures}
        require(retest <= choices.keys(), f"Generated-name guard failed: {error.failures}")
        reviewed = breaks | reviewed
        print("Refitting existing titles", error.failures, flush=True)
        fit_changed(retest, work / "retier")
        result = place(work / "anchorRefit")

    chosen, pairs, _, _, _, offsets = result
    require(all(offsets[plan[2]] == prior.OFFSET for n, (plan, _) in chosen.items() if n not in pairs),
            "A single-line title escaped the shared offset")
    return result


def design_table(selection):
    chosen, compounds, _, plans, _, _ = selection
    buffer = StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("n", "size", "half", "prefix", "first", "second"))
    for n, ((size, half, text), _) in sorted(chosen.items()):
        first, second = compounds.get(n, (text, ""))
        writer.writerow((n, size, int(half), int(" " + text in plans), first, second))
    return buffer.getvalue().encode()
