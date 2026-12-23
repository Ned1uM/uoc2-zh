"""Measure unmodified then progressively smaller whole titles, on both real UI scales."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_clearance as gap
import d1_paint as paint
import d1_profiles as profiles
import d1_serif as ab
import d1_serif_font as base
from d1_paint import require

SCALES = (100, 150)
STEPS = ((22, False), *((size, True) for size in range(22, 13, -1)))
LIMIT = 12


def uniform(control, text, size, half, *, postscript=base.POSTSCRIPT, place=None):
    """Independent oracle. Force every relevant glyph to one design, without matching any name."""
    from fontTools.otlLib.builder import buildCoverage, buildLookup, buildSingleSubstSubtable
    from fontTools.ttLib.tables import otTables as ot
    if (size, half) == base.CONTROL:
        return control
    # In sorted strings U+0020 sorts first and would be mistaken for the engine's
    # automatic prefix. Here a normal internal or trailing space must scale, too.
    inventory = "".join(sorted(set(text), key=lambda ch: (ch == " ", ch)))
    state = base.expand(control, [{inventory: (size, half)}], postscript=postscript)
    with base._open(state.outlines) as face:
        face.setGlyphOrder(list(state.glyph_order))
        table = face["GSUB"].table
        mapping = {g: a for (g, _, _), a in state.variants.items()}
        require(len(mapping) == len(state.variants) and mapping, "Ambiguous uniform tier")
        # Auto-inserted leading spaces must retain the original advance. Ordinary
        # internal or trailing spaces have a preceding glyph and scale with the name.
        first = len(table.LookupList.Lookup)
        lookups, roots = [], []
        space = face.getBestCmap()[32]
        if space in mapping:
            names = face.getReverseGlyphMap()
            swap = buildSingleSubstSubtable({space: mapping.pop(space)})
            lookups.append(buildLookup([swap], table="GSUB"))
            sub = ot.ChainContextSubst()
            sub.Format = 3
            sub.BacktrackCoverage = [buildCoverage(names, names)]
            sub.InputCoverage = [buildCoverage([space], names)]
            sub.LookAheadCoverage = []
            move = ot.SubstLookupRecord()
            move.SequenceIndex, move.LookupListIndex = 0, first
            sub.SubstLookupRecord = [move]
            roots.append(first + len(lookups))
            lookups.append(buildLookup([sub], table="GSUB", extension=True))
        roots.append(first + len(lookups))
        lookups.append(buildLookup([buildSingleSubstSubtable(mapping)], table="GSUB"))
        base._append_lookups(table, "calt", lookups, roots)
        if state.positioning:
            base._install_gpos(face, state.positioning)
        if place is not None:
            place(face, state.variants)
        return base._save(face)


def load(rt, work, titles, *, layouts=None):
    masks = {}
    data = profiles.load_all(rt, work, None, build_fonts=False, strong_masks=masks, layouts=layouts)
    require(data.titles == titles and len(data.resources) == 589 and data.distinct_images == 239,
            "Roster or resources changed")
    require((sum(map(len, data.direct.values())), sum(map(len, data.conditional.values()))) ==
            (9357, 1185), "Explicit or conditional pair count changed")
    data.strong = masks
    return data


@dataclass(frozen=True)
class Result:
    width: int
    bounds: list
    margin: int
    anchor: int
    subtitle: int
    marker: int
    model: int
    hits: int
    pixels: int
    kind: str
    prefix: bool
    digest: str

    def ok(self, scale, limit=LIMIT):
        guard = scale // 50
        return (self.anchor >= 0 and min(self.margin, self.subtitle, self.marker) >= guard
                and self.hits * 100 <= self.pixels * limit)


def measure(render, data, n, text, style, filename, scale, audit=None, *, anchor_y=ab.Y, fingerprint=None):
    layout = data.layouts[scale]
    right = layout["title_anchor_after_shadow"][0]
    at = (right, anchor_y * scale // 100)
    rec, canvas = render(style, text, scale, at)
    body, plain = render(paint.without_shadow(style), text, scale, at)
    for item in (rec, body):
        x, y, width, height = item["painted_rect"]
        rect = item["rect"]
        # Negative initial bearings cause an automatic leading space followed by cropping.
        # Keep both edges measurable. Only the *left* edge can move by the bearing.
        require(not item["missing"] and item["font"] == filename and item["px"] == 22*scale//100
                and y == rect["y"] and height == rect["h"] and x + width == rect["x"] + rect["w"]
                and (x == rect["x"] or item["prefixed_space"] and abs(x-rect["x"]) <= abs(item["bearing"])),
                f"Unexpected font or layout for {n} at {scale}")
    require(rec["painted_rect"] == body["painted_rect"], "Body shifted")
    left, top, end, bottom = rec["ink"]["bounds"]
    w, h = layout["window_size"]
    margin = min(left, top, w-2*layout["shadow"]-end, h-2*layout["shadow"]-bottom) - layout["border"]
    name = profiles.profile(canvas)
    marker = min((x-data.markers[scale][y]-1 for y, x in name.left.items()
                  if y in data.markers[scale]), default=999)
    rows = gap.mask(plain, 128)
    pixels = sum(map(len, rows.values()))
    require(pixels, f"Invisible title {n}")
    bits = {y: sum(1 << x for x in xs if x >= 0) for y, xs in rows.items()}
    types = profiles.types_for(data, n)
    obstacles = data.get(types, scale)
    model, _, subtitle = profiles.distances(obstacles, name, 0, layout["border"])

    def overlap(kind):
        art = data.strong[kind, scale]
        return sum((art.get(y, 0) & row).bit_count() for y, row in bits.items())

    counts = [(overlap(kind), kind) for kind in types]
    hits, kind = max(counts)
    if audit is not None:
        # Verify the combined envelope against every contributing type, including upgrades.
        pairs = [(profiles.distances(data.portraits[k, scale], name, 0, layout["border"]), h, k)
                 for h, k in counts]
        require(min(g[0] for g, _, _ in pairs) == model and min(g[2] for g, _, _ in pairs) == subtitle,
                "Per-pair clearance disagrees with composite envelope")
        for (model_gap, _, subgap), count, k in pairs:
            audit(n, scale, k, model_gap, subgap, count, pixels)
    digest = rec["ink"]["sha256"] if fingerprint is None else fingerprint(rec, canvas, body, plain)
    return Result(rec["painted_rect"][2], rec["ink"]["bounds"], margin, right-end, subtitle, marker,
                  model, hits, pixels, kind, rec["prefixed_space"], digest)


def fits(rows, limit=LIMIT, *, scales=SCALES):
    return all(r.ok(s, limit) for r, s in zip(rows, scales, strict=True))


def trial(rt, work, data, control, targets, collect, label="Trial", neighbors=False,
          *, scales=SCALES, make_face=uniform):
    """Always test the complete display string. Never inspect just its advance width."""
    pending = set(targets)
    next_tier = set()
    for step, (size, half) in enumerate(STEPS):
        ids = sorted(n for n in pending | next_tier if size < 22 or not half or ab.PUNCT.intersection(targets[n]))
        next_tier = set()
        if not ids:
            continue
        print(label, size, half, len(ids), flush=True)
        face = make_face(control, "".join(targets[n] for n in ids), size, half)
        family = label + str(step)
        paths, unit = paint.isolated(rt, work, family, face)
        style = unit["unit_font"]
        with paint.painter(rt, paths) as render:
            for n in ids:
                display = targets[n]
                rows = tuple(measure(render, data, n, display, style, family+"-Bold.ttf", scale)
                             for scale in scales)
                plan = (size, half and bool(ab.PUNCT.intersection(display)), display)
                collect(n, plan, rows)
                if n in pending and fits(rows, scales=scales):
                    pending.remove(n)
                    if neighbors and 16 <= size <= 21:
                        next_tier.add(n)
    return pending


def specs(plan):
    size, half, text = plan
    return frozenset((ch, size) for ch in text if size < 22 or half and ch in ab.PUNCT)


def pack(best, neighbors, budget, fixed=()):
    """Share rare variants. Only measured, adjacent tiers are eligible, at most once per ID."""
    current = {n: specs(plan) for n, plan in best.items()}
    counts = Counter(key for keys in current.values() for key in keys)
    for plan in fixed:
        counts.update(specs(plan))
    moves = {n: specs(plan) for n, plan in neighbors.items()}
    chosen = set()
    while len(counts) > budget:
        groups = defaultdict(list)
        for n in sorted(moves):
            for key in current[n]:
                groups[key].append(n)
        batches = {(n,) for n in moves}
        # Some variants are shared across related names, e.g. consecutive battalions.
        batches.update(tuple(ids) for key, ids in groups.items() if len(ids) == counts[key] <= 8)
        choice = None
        for ids in batches:
            removed = Counter(g for n in ids for g in current[n])
            added = set().union(*(moves[n] for n in ids))
            saved = sum(counts[g] == times and g not in added for g, times in removed.items())
            gain = saved - sum(g not in counts for g in added)
            if gain <= 0:
                continue
            size = best[ids[0]][0]
            # Prefer larger faces. Never sacrifice an original or punctuation-only title.
            cost = len(ids) * (22-size+3)
            rank = (Fraction(cost, gain), -size, ids)
            if choice is None or rank < choice:
                choice = rank
        require(choice is not None, f"No verified fit within {budget} variants ({len(counts)} needed)")
        for n in choice[2]:
            counts.subtract(current[n])
            counts.update(moves.pop(n))
            chosen.add(n)
        counts += Counter()  # drop zero counts
    return chosen


def compile_rules(titles, selections):
    plans = {}
    for n, (plan, rows) in selections.items():
        text = titles[n]
        if plan == (22, False, text):
            continue
        plans[text] = plan
        # The engine uses a measuring run and a separate paint run for negative bearings.
        if any(r.prefix for r in rows):
            plans[" " + text] = (*plan[:2], " " + plan[2])
    return plans


def select(rt, work, data, control, short, budget, fixed=()):
    """Exhaust every authorized full-name design before admitting a display-only spelling."""
    best, neighbors, original = {}, {}, {}

    def collect(n, plan, rows):
        if plan[2] == data.titles[n]:
            original[n] = (plan, rows)
        if fits(rows):
            table = neighbors if n in best else best
            table[n] = (plan, rows)

    failed = trial(rt, work, data, control, data.titles, collect, "Full", neighbors=True)
    require(failed == set(short), f"Revisit display list {sorted(failed ^ set(short))}")
    pending = trial(rt, work, data, control, short, collect, "Display", neighbors=True)
    require(not pending and set(best) == set(data.titles), f"Unfitted display titles {sorted(pending)}")
    plans = {n: p for n, (p, _) in best.items()}
    near = {n: p for n, (p, _) in neighbors.items()}
    before = len(set().union(*(specs(plan) for plan in (*plans.values(), *fixed))))
    # One blank glyph pads spellings shorter than their inputs. All others are shared.
    moved = pack(plans, near, budget - int(any(len(t) < len(data.titles[n]) for n, t in short.items())), fixed)
    chosen = {n: neighbors[n] if n in moved else best[n] for n in best}
    return chosen, original, moved, before
