"""Derive per-title advance changes without altering outlines or a run of digits."""
import csv
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import re
from unittest.mock import patch

import d1_mixed_spacing as mixed
import d1_refine as refine
from d1_paint import require

HERE = Path(__file__).resolve().parent
# High-resolution outline reserves and caps in the source's 1,000-unit em.
LIMITS = ((30, 48), (20, 62), (15, 78))
SIZES = (22, 33)


def load_cases(titles):
    with (HERE / "d1-remaining.csv").open(encoding="utf8") as data:
        cases = {int(r["n"]): r for r in csv.DictReader(data)}
    with (HERE / "d1-alpha-names.csv").open(encoding="utf8") as data:
        rows = list(csv.DictReader(data))
    require(len(cases) == len(rows) == 54 and [int(r["n"]) for r in rows] == sorted(cases),
            "Alpha changes must be limited to the D1-E failures")
    display, notes = {}, {}
    for row in rows:
        n = int(row["n"])
        old = titles[n]
        new = row["display"] or old
        require(old == cases[n]["title"] and row["reason"].strip(), f"Stale entry at {n}")
        require(re.findall(r"[A-Za-z]+|[0-9]+", old) == re.findall(r"[A-Za-z]+|[0-9]+", new),
                f"Identifier changed at {n}")
        for token in ("残部", "主力", "缺编", "战斗群", "快速", "师", "团"):
            require((token in old) == (token in new), f"Missing or added {token} at {n}")
        require("部分兵力" not in old or "部分" in new or new.endswith("一部"),
                f"Missing strength marker at {n}")
        display[n], notes[n] = new, row["reason"]
    require(len(set((titles | display).values())) == len(titles), "Ambiguous short title")
    return cases, display, notes


def keep_clear(cairo, face, text, tier, requested):
    """Back off individual cuts on pixel boundaries at either UI scale."""
    glyphs = face.getGlyphSet()
    names = refine.glyph_sequence(face, text, tier)
    em = face["head"].unitsPerEm
    advances = [face["hmtx"].metrics[g][0] for g in names]
    starts = [0]
    for step in advances:
        starts.append(starts[-1] + step)

    @lru_cache(maxsize=1024)
    def mask(i, px, phase):
        return refine.mask_edges(cairo, glyphs, names[i], px, em, phase / em, threshold=32)

    def gap(i, x, following, px):
        a, left = divmod(x * px, em)
        b, right = divmod(following * px, em)
        return refine.horizontal_gap(mask(i, px, left), mask(i+1, px, right), b-a)

    limits = []
    for i in range(len(text)-1):
        require(not text[i:i+2].isdecimal() or not requested[i], "Changed digit pair")
        limits.append([1 if text[i:i+2] == "T”" else min(0, gap(i, starts[i], starts[i+1], px) or 0)
                       for px in SIZES])

    @lru_cache(None)
    def walk(i, shift):
        if i == len(text)-1:
            return (0,)
        target = requested[i]
        choices = [target] if target >= 0 else [*range(target, 0, 5), 0]
        for delta in choices:
            left, right = starts[i]+shift, starts[i+1]+shift+delta
            if any((value := gap(i, left, right, px)) is not None and value < minimum
                   for px, minimum in zip(SIZES, limits[i], strict=True)):
                continue
            tail = walk(i+1, shift+delta)
            if tail is not None:
                return (delta, *tail)
        return None

    result = walk(0, 0)
    require(result is not None, f"No separated rendering for {text}")
    return list(result)


def plan(cairo, base, targets, level):
    from fontTools.ttLib import TTFont
    reserve, cap = LIMITS[level]
    with patch.multiple(refine, RESERVE=reserve, CAP=cap), patch.multiple(mixed, RESERVE=reserve, CAP=cap):
        first = refine.refine_plan(cairo, base, targets)
        cuts, _ = mixed.extend_plan(cairo, base, first)
    with TTFont(BytesIO(base), lazy=True) as face:
        return {text: (mode, keep_clear(cairo, face, text, mode, deltas))
                for text, (mode, deltas) in cuts.items()}


def final_plans(cairo, base, cases, display):
    # Keep the lighter setting unless the independent direct rendering needed more.
    second = {10521, 11379, 12277, 12354, 12355, 12978, 13257, 13258, 13378, 13442,
              13473, 13523, 13693, 13981, 16157, 16720}
    third = {11409, 12549, 15405, 15847, 16162}
    require(not second & third and second | third <= display.keys(), "Unexpected spacing group")
    levels = {n: (2 if n in third else 1 if n in second else 0) for n in display}
    plans = {}
    for level in range(len(LIMITS)):
        selected = {display[n]: cases[n]["tier"] for n in display if levels[n] == level}
        plans.update(plan(cairo, base, selected, level))
    return plans, levels
