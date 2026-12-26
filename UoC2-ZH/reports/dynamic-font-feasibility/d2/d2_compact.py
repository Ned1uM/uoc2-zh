"""Compact regular-face GSUB rules without admitting extra counter values."""
from collections import defaultdict
from itertools import product


def _patterns(face, rules):
    # Each column is an explicit list of (input glyph, output glyph) pairs.
    # Only the decimal count after 当前： may vary, never the threshold.
    cmap = face.getBestCmap()
    digits = {cmap[ord(c)] for c in "0123456789"}
    marker = tuple(cmap[ord(c)] for c in "当前：")
    end = cmap[ord("）")]
    advances = face["hmtx"].metrics
    blocks = defaultdict(list)
    for before, after in sorted(rules.items()):
        columns = tuple(((a, b),) for a, b in zip(before, after, strict=True))
        start = len(before) - 1
        if before[-1] == end:
            while start and before[start - 1] in digits:
                start -= 1
        if before[start-len(marker):start] != marker:
            start = len(before) - 1
        blocks[len(before), start].append(columns)

    for (length, start), patterns in sorted(blocks.items()):
        for index in reversed(range(start, length-1)):
            groups = defaultdict(list)
            for columns in patterns:
                ((src, dst),) = columns[index]
                # All other columns, including every output glyph and any
                # previously merged digit sets, must be strictly identical.
                key = (columns[:index], columns[index+1:], advances[dst][0])
                groups[key].append((src, dst))
            patterns = [head + (tuple(sorted(pairs)),) + tail
                        for (head, tail, _), pairs in groups.items()]
        yield from patterns


def _guard(length, coverage):
    """One class-zero guard pair per length skips any non-whole run."""
    from fontTools.ttLib.tables import otTables as ot

    sub = ot.ChainContextSubst()
    sub.Format = 2
    sub.Coverage = coverage
    classes = ot.ClassDef()
    classes.classDefs = {}  # class 0 covers every glyph, including .notdef
    sub.BacktrackClassDef = sub.InputClassDef = sub.LookAheadClassDef = classes
    group = ot.ChainSubClassSet()
    group.ChainSubClassRule = []
    for left, right in (([0], []), ([], [0])):
        guard = ot.ChainSubClassRule()
        guard.Backtrack, guard.Input, guard.LookAhead = left, [0] * (length-1), right
        guard.SubstLookupRecord = []
        group.ChainSubClassRule.append(guard)
    sub.ChainSubClassSet = [group]
    return sub


def compact(face, rules) -> int:
    """Install whole-glyph-run calt lookups and return the compact pattern count."""
    from fontTools.otlLib.builder import buildCoverage, buildLookup, buildSingleSubstSubtable
    from fontTools.ttLib.tables import otTables as ot
    import d1_serif_font as serif

    patterns = list(_patterns(face, rules))
    # Prove exact equivalence before emitting any GSUB. Every input must
    # appear once and carry the exact original per-position substitutions.
    unseen = dict(rules)
    for columns in patterns:
        for run in product(*columns):
            before, after = zip(*run)
            if unseen.pop(before, None) != after:
                raise ValueError("Counter compaction added, duplicated or altered a rule")
    if unseen:
        raise ValueError("Counter compaction omitted a rule")

    table = face["GSUB"].table
    offset = len(table.LookupList.Lookup)
    glyph_map = face.getReverseGlyphMap()
    by_length, moves = defaultdict(list), {}
    for columns in patterns:
        sub = ot.ChainContextSubst()
        sub.Format = 3
        sub.BacktrackCoverage, sub.LookAheadCoverage = [], []
        sub.InputCoverage, sub.SubstLookupRecord = [], []
        for index, pairs in enumerate(columns):
            replacements = dict(pairs)
            if len(replacements) != len(pairs):
                raise ValueError("Ambiguous counter substitution")
            sub.InputCoverage.append(buildCoverage(replacements, glyph_map))
            if all(a == b for a, b in pairs):
                continue
            record = ot.SubstLookupRecord()
            record.SequenceIndex = index
            record.LookupListIndex = offset + moves.setdefault(pairs, len(moves))
            sub.SubstLookupRecord.append(record)
        by_length[len(columns)].append(sub)

    lookups = [buildLookup([buildSingleSubstSubtable(dict(pairs))], table="GSUB")
               for pairs in moves]
    roots = []
    for length, subs in sorted(by_length.items(), reverse=True):
        heads = {g for sub in subs for g in sub.InputCoverage[0].glyphs}
        guard = _guard(length, buildCoverage(heads, glyph_map))
        roots.append(offset + len(lookups))
        lookups.append(buildLookup([guard, *subs], table="GSUB", extension=True))
    serif._append_lookups(table, "calt", lookups, roots)
    return len(patterns)
