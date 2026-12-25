"""Fit vertical placement without reflowing or resizing the approved single-line titles."""
from copy import copy
import csv
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import d1_a3 as previous
import d1_a4_font as font
import d1_clearance as gap
import d1_paint as paint
import d1_profiles as profiles
import d1_serif_fit as fit
import d1_serif_package as package
import d1_serif_security as security
from d1_paint import require

HERE = Path(__file__).resolve().parent
SCALES = previous.SCALES
ANCHOR = package.A4.unit_h
BREAKS = "d1-a4-lines.csv"
# Ordered by preferred physical height. A reduced single starts at the approved 559th
# baseline. Try the stock height first for a full-size title, then back off as needed.
UP = (-319, -273, -228, -182, -137, -91, -46, 0, 45, 55, 90, 135, 180, 226, 272)
STOCK = (-546, -500, -455, -410, -364)
DOUBLE = (55, 90, 45, 0)
# A scaled title may have room *below* its preferred height when the model
# crosses its upper left corner. Test both directions, closest position first.
SCALED = tuple(sorted(UP+STOCK, key=lambda v: abs(v-UP[0])))


def shift(offset, scale):
    """HarfBuzz on this build rounds to 26.6 before SDL floors the bitmap origin."""
    return -round(offset * (22*scale//100) * 64 / 1000) // 64


def designs(titles):
    """Inherit Alpha 3's exhaustively fitted sizes. Only the reviewed line breaks change."""
    pairs = previous.read_breaks(titles)
    revisions = {}
    with (HERE / BREAKS).open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["n"])
            pair = row["first"], row["second"]
            require(n not in revisions and n in pairs and pair != pairs[n] and "".join(pair) == titles[n],
                    f"Unexpected break change at {n}")
            revisions[n] = pair
    pairs.update(revisions)
    choices = {n: (22, False, title) for n, title in titles.items()}
    prefixes, changed = set(), set()
    with (HERE / previous.SELECTED).open(encoding="utf8", newline="") as stream:
        for row in csv.DictReader(stream):
            n = int(row["n"])
            require(n not in changed and row["short"] == "0" and int(row["two_lines"]) == (n in pairs),
                    f"Stale Alpha 3 selection at {n}")
            choices[n] = int(row["size"]), bool(int(row["half"])), titles[n]
            if int(row["prefix"]):
                prefixes.add(n)
            changed.add(n)
    require(len(changed) == 1875 and len(pairs) == 114 and set(pairs) <= changed, "Wrong A3 inventory")
    return choices, pairs, prefixes, revisions


def rules(choices, generated, prefixes):
    plans = {p[2]: p for p in choices.values()}
    require(len(plans) == len(choices) and not plans.keys() & generated.keys(), "Duplicate full title")
    for n in prefixes:
        size, half, text = choices[n]
        require(" "+text not in plans, "Unexpected prefix collision")
        plans[" "+text] = size, half, " "+text
    plans.update(generated)
    return plans


def fingerprint(rec, canvas, body, plain):
    """Hash both visible BGRA rasters independently of empty surface padding.

    Result.bounds is compared separately, including the absolute coordinates.
    """
    h = sha256()
    for record, (surface, x, y) in ((rec, canvas), (body, plain)):
        x1, y1, x2, y2 = record["ink"]["bounds"]
        stride = surface.get_stride()
        raw = surface.get_data()
        h.update(f"{x1},{y1-rec['ink']['bounds'][1]},{x2},{y2-y1}:".encode())
        for row in range(y1-y, y2-y):
            h.update(raw[row*stride+4*(x1-x):row*stride+4*(x2-x)])
    return h.hexdigest()


def projector(draw, data, n, text, style, scale, *, filename="PositionProbe-Bold.ttf", coverage=None):
    """Raster once, then intersect shifted ink and model masks without resampling."""
    layout = data.layouts[scale]
    right = layout["title_anchor_after_shadow"][0]
    at = right, ANCHOR * scale // 100
    rec, canvas = draw(style, text, scale, at)
    body, plain = draw(paint.without_shadow(style), text, scale, at)
    require(not rec["missing"] and rec["font"] == filename, "Wrong position probe")
    digest = fingerprint(rec, canvas, body, plain)
    name = profiles.profile(canvas)
    pixels = gap.mask(plain, 128)
    count = sum(map(len, pixels.values()))
    require(count, f"Missing body at {n}")
    bits = {y: sum(1 << x for x in xs if x >= 0) for y, xs in pixels.items()}
    types = profiles.types_for(data, n)
    art = data.get(types, scale)
    w, h = (v-2*layout["shadow"] for v in layout["window_size"])
    left, top, end, bottom = rec["ink"]["bounds"]
    border = layout["border"]
    markers = data.markers[scale]

    def project(offset):
        dy = shift(offset, scale)
        margin = min(left, top+dy, w-end, h-bottom-dy) - border
        model, _, subtitle = profiles.distances(art, name, dy, border)
        marker = min((x-markers[y+dy]-1 for y, x in name.left.items() if y+dy in markers), default=999)

        def intersection(kind):
            rows = data.strong[kind, scale]
            hits = sum((rows.get(y+dy, 0) & mask).bit_count() for y, mask in bits.items())
            if coverage is not None:
                coverage.append((hits, data.areas[kind, scale]))
            return hits

        hits, kind = max((intersection(k), k) for k in types)
        return fit.Result(rec["painted_rect"][2], [left, top+dy, end, bottom+dy], margin, right-end,
                          subtitle, marker, model, hits, count, kind, rec["prefixed_space"], digest)
    return project


def choose(probes, levels, no_marker=False):
    first = None
    for value in levels:
        if first and abs(shift(value, 100)-shift(first[0], 100)) > 3:
            continue
        rows = tuple(project(value) for project in probes)
        checks = tuple(replace(r, marker=999) for r in rows) if no_marker else rows
        if not fit.fits(checks, scales=SCALES):
            continue
        # Retain the closest safe baseline unless a nearby one also clears
        # the existing 10% high-overlap warning for every known model.
        if not first:
            first = value, rows
        if all(r.hits*100 <= 10*r.pixels for r in rows):
            return value, rows
    return first


def select(rt, work, data, control, generated, inactive_markers):
    choices, breaks, early, revisions = designs(data.titles)
    return position(rt, work, data, control, generated, inactive_markers, choices, breaks, early, revisions)


class UnfittedPositions(RuntimeError):
    def __init__(self, failures):
        super().__init__(f"Unfitted positions: {len(failures)} {failures[:25]}")
        self.failures = tuple(failures)


def position(rt, work, data, control, generated, inactive_markers, choices, breaks, early, revisions,
             *, build=font.build, double_levels=DOUBLE, single=None, model_limit=None):
    lines = {data.titles[n]: pair for n, pair in breaks.items()}
    probe, _, _ = build(control, rules(choices, generated, early), lines, {})
    paths, unit = paint.isolated(rt, work, "PositionProbe", probe)
    offsets, chosen, prefixes, failures = {}, {}, set(), []
    aux = copy(data)
    aux.direct = {code: set(kinds) for code, kinds in security.TYPES.items()}
    aux.conditional = {}
    with paint.painter(rt, paths) as draw:
        def measure(context, n, text, levels):
            masks = [] if model_limit is not None and single is not None and n not in breaks else None
            probes = [projector(draw, context, n, text, unit["unit_font"], s, coverage=masks) for s in SCALES]
            pick = (single(probes) if single is not None and n not in breaks else
                    choose(probes, levels, n in inactive_markers))
            if pick is None or masks is not None and any(100*hits > model_limit*area for hits, area in masks):
                failures.append((text, n))
                return None
            offsets[text], rows = pick
            return rows

        for n, (size, half, text) in sorted(choices.items()):
            levels = double_levels if n in breaks else (STOCK+UP if size == 22 else SCALED)
            rows = measure(data, n, text, levels)
            if rows is None:
                continue
            if any(r.prefix for r in rows):
                require(n in early or size == 22 and not half, f"Missing measurement alias at {n}")
                prefixes.add(n)
                offsets[" "+text] = offsets[text]
            chosen[n] = choices[n], rows
        for text in sorted(generated):
            code, = (code for code, country in security.NATIONS.items() if country in text)
            rows = measure(aux, code, text, SCALED)
            require(not rows or not any(r.prefix for r in rows), "Guard gained an unexpected prefix")
    if failures:
        raise UnfittedPositions(failures)
    require(early <= prefixes and chosen.keys() == choices.keys(), "Lost prefix or roster title")
    plans = rules(choices, generated, prefixes)
    require(plans.keys() == offsets.keys(), "Position map is incomplete")
    return chosen, breaks, revisions, plans, lines, offsets
