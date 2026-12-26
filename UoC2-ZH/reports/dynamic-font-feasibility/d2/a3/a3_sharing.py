"""Test six mounted fields and measure what sharing another Bold face would change."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys

D2 = str(Path(__file__).resolve().parents[1])
if D2 not in sys.path:
    sys.path.insert(0, D2)

from d2_metrics import FIELDS, SCALES, pixels
from a2.a2_suffix import TURN


BOLD = ("primary", "bonus", "score")
# (deadline field, source of suffix text, face sharing the file, base point size)
SIDES = (("turn", "primary", "primary", 12), ("time", "score", "description", 15))


def _body(raster, panel, uses, rules):
    """Compare stock runs, including their actual strike states, not the count grid."""
    field = FIELDS[panel]
    result = {}
    for scale in SCALES:
        px = pixels(field.base, scale)
        matched = restored = 0
        for name, strike in sorted(uses):
            current = raster.bitmap(panel, px, name, strike)
            if name not in rules:
                if current != raster.bitmap(field.weight, px, name, strike):
                    raise ValueError(f"Changed unselected {panel} at {scale}%: {name!r}")
                restored += 1
            else:
                matched += 1
                if scale == 150 and len(current[0]) > rules[name]:
                    raise ValueError(f"Over budget in shared face: {panel}, {name!r}")
            if panel == "description" and current != raster.bitmap("old_description", px, name, strike):
                raise ValueError(f"Shared Regular changed a stock description: {name!r}")
        result[str(scale)] = dict(px=px, stock_unchanged=restored, selected_variants=matched)
    return result


def _side(raster, rows, slot, source, body, base, body_names, body_rules):
    subset = [r for r in rows if r["panel"] == source]
    suffixes = {r["suffix"] for r in subset if r["suffix"]}
    deadlines = {s for s in suffixes if TURN.fullmatch(s)}
    values = {r["value"] for r in subset if r["value"]}
    labels = suffixes | values
    if not deadlines or any(t in body_names or t in body_rules for t in labels):
        raise ValueError(f"Missing deadline or body/side run collision in {slot}")
    # Real labels are separate paint calls. Concatenate them deliberately to
    # reject accidental substring activation, even alongside another trigger.
    attached = {r["name"] + r["suffix"] for r in subset if r["suffix"]}
    adjacent = {text for tag in deadlines for text in
                (tag[1:], " " + tag, tag + " ", "甲" + tag, tag + "乙", tag + "-/50")}
    controls = attached | adjacent
    if controls & labels or any(t in body_rules for t in controls):
        raise ValueError(f"Adjacent control is itself an active rule in {slot}")
    field = FIELDS[body]
    scales = {}
    for scale in SCALES:
        px = pixels(base, scale)
        for text in sorted(labels):
            after = raster.bitmap(slot, px, text)
            if after != raster.bitmap("old_" + slot, px, text):
                raise ValueError(f"A2 side changed: {slot} at {scale}% {text!r}")
            before = raster.bitmap(field.weight, px, text)
            if text in deadlines:
                if len(after[0]) >= len(before[0]):
                    raise ValueError(f"Deadline rule missed: {slot} at {scale}% {text!r}")
            elif after != before:
                raise ValueError(f"Expiry or score value changed: {slot} at {scale}% {text!r}")
        for text in sorted(controls):
            if raster.bitmap(slot, px, text) != raster.bitmap(field.weight, px, text):
                raise ValueError(f"Partial rule hit: {slot} at {scale}% {text!r}")
        scales[str(scale)] = dict(px=px, a2_matches=len(labels), adjacent_unchanged=len(controls))
    return dict(body=body, deadlines=len(deadlines), expiry=len(suffixes-deadlines), values=len(values),
                concatenated=len(attached), synthetic_neighbors=len(adjacent), scales=scales)


def _borrow(raster, donor, receiver, names, rules, counts):
    """Render the donor's selected runs at the receiving field's actual size."""
    changes, reduced, missed = set(), set(), set()
    losses = []
    for scale in SCALES:
        px = pixels(FIELDS[receiver].base, scale)
        for name in sorted(names):
            expected = raster.bitmap(receiver, px, name)
            other = raster.bitmap(donor, px, name)
            if expected != other:
                changes.add(name)
            if scale == 150:
                before, after = len(expected[0]), len(other[0])
                if after < before:
                    reduced.add(name)
                    losses.append((before-after, name, before, after))
                if name in rules and after > rules[name]:
                    missed.add(name)
    summary = dict(changed_any_scale=len(changes), narrower_at_150=len(reduced),
                   narrower_rows_at_150=sum(counts[n] for n in reduced),
                   exceeds_receiver_target_at_150=len(missed))
    if losses:
        delta, name, before, after = max(losses)
        summary["largest_loss_at_150"] = dict(name=name, expected=before, borrowed=after, lost_px=delta)
    return changes, summary


def verify(raster, rows, selected) -> dict:
    """Measure conflicts under one fixed whole-name substitution per Bold face."""
    uses = {p: set() for p in FIELDS}
    counts = {p: Counter() for p in FIELDS}
    for row in rows:
        panel, name = row["panel"], row["name"]
        uses[panel].add((name, bool(row.get("strike"))))
        counts[panel][name] += 1
    if any(not group for group in uses.values()):
        raise ValueError("The four body fields must be populated")
    bodies = {p: _body(raster, p, uses[p], selected[p]) for p in FIELDS}
    sides = {slot: _side(raster, rows, slot, source, body, base, counts[body], selected[body])
             for slot, source, body, base in SIDES}
    pairs = {}
    for a, b in combinations(BOLD, 2):
        shared = counts[a].keys() & counts[b].keys()
        active_a, active_b = shared & selected[a].keys(), shared & selected[b].keys()
        ab, to_b = _borrow(raster, a, b, active_a, selected[b], counts[b])
        ba, to_a = _borrow(raster, b, a, active_b, selected[a], counts[a])
        collisions = ab | ba
        pairs[f"{a}_{b}"] = dict(common_names=len(shared), only_first=len(active_a-active_b),
                                only_second=len(active_b-active_a), both_selected=len(active_a & active_b),
                                differing_both=len(collisions & active_a & active_b),
                                conflicts=len(collisions), conflict_names=sorted(collisions),
                                first_rules_in_second=to_b, second_rules_in_first=to_a)
    return dict(stock_body=bodies, shared_side=sides, bold_pairs=pairs,
                conflict_free_pairs=[key for key, value in pairs.items() if not value["conflicts"]])
