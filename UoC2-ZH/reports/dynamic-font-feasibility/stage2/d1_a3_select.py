"""Select and compile D1 Alpha 3 designs across the panel and the reinforcement tooltip."""
from dataclasses import replace
from types import MappingProxyType

import d1_a3_double as double
import d1_a3_font as a3
import d1_paint as paint
import d1_serif as ab
import d1_serif_fit as fit
import d1_serif_font as font
from d1_paint import require

SCALES = (100, 150, 200)  # 200 represents a 2x offscreen surface, not an extra UI setting.
# Font design units per 1000 em. Lift only reduced single-line aliases, keeping
# the ink inside the original frame with room for its shadow at all three sizes.
LIFT = {14: 136, 15: 135, 16: 91, 17: 90, 18: 45, 19: 45}


def place(face, variants):
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue

    values = {alias: buildValue({"YPlacement": LIFT[size]})
              for (_, size, _), alias in variants.items() if size in LIFT}
    if values:
        table = face["GPOS"].table
        lookup = buildLookup(buildSinglePos(values, face.getReverseGlyphMap()), table="GPOS")
        font._append_lookups(table, "kern", [lookup], [len(table.LookupList.Lookup)])


def uniform(control, text, size, half):
    return fit.uniform(control, text, size, half, postscript=a3.POSTSCRIPT, place=place)


def singles(rt, work, data, control, targets, label):
    """Test complete strings at decreasing sizes. Save the last rejected design as evidence."""
    best, rejected = {}, {}

    def collect(n, plan, rows):
        if fit.fits(rows, scales=SCALES):
            best[n] = plan, rows
        else:
            rejected[n] = plan, rows

    pending = fit.trial(rt, work, data, control, targets, collect, label,
                        scales=SCALES, make_face=uniform)
    return best, {n: rejected[n] for n in sorted(pending)}


def build(control, plans, lines):
    """One contextual substitution per input glyph. Doubles use one CID plus zero advances."""
    normal = {text: p for text, p in plans.items() if text not in lines}
    state = a3.expand(control, [normal])
    with font._open(state.outlines) as face:
        place(face, state.variants)
        outlined = font._save(face)
    aliases = {}
    if lines:
        require(state.blank is not None, "Missing zero-advance pad")
        outlined, aliases = double.append(outlined, lines)
        with font._open(outlined) as face:
            cmap = face.getBestCmap()
            order = tuple(face.getGlyphOrder())
        rules = dict(state.rules)
        for text, alias in aliases.items():
            require(plans[text] == (14, bool(ab.PUNCT.intersection(text)), text)
                    and not text.startswith(" "), "Unexpected two-line plan")
            rules[text, plans[text]] = (tuple(cmap[ord(c)] for c in text),
                                        (alias,) + (state.blank,) * (len(text) - 1))
        state = replace(state, glyph_order=order, rules=MappingProxyType(rules))
    state = replace(state, outlines=outlined)
    return a3.compile_plans(state, plans), state, aliases


def two_plan(text):
    return 14, bool(ab.PUNCT.intersection(text)), text


def inspect_lines(draw, data, title, style, scale):
    at = (data.layouts[scale]["title_anchor_after_shadow"][0], ab.Y * scale // 100)
    record, canvas = draw(style, title, scale, at)
    _, plain = draw(paint.without_shadow(style), title, scale, at)
    require(not record["prefixed_space"], "Unexpected leading space before a two-line name")
    return double.verify_surface(record, canvas, plain)


def paired(rt, work, data, control, generated, breaks, label="Paired"):
    lines = {data.titles[n]: row for n, row in breaks.items()}
    plans = {title: two_plan(title) for title in lines}
    face, _, _ = build(control, {**generated, **plans}, lines)
    paths, unit = paint.isolated(rt, work, label, face)
    best, gaps = {}, {}
    with paint.painter(rt, paths) as draw:
        for n in breaks:
            text = data.titles[n]
            rows = tuple(fit.measure(draw, data, n, text, unit["unit_font"], label+"-Bold.ttf", s)
                         for s in SCALES)
            best[n] = plans[text], rows
            gaps[n] = [inspect_lines(draw, data, text, unit["unit_font"], s) for s in SCALES]
    return best, gaps
