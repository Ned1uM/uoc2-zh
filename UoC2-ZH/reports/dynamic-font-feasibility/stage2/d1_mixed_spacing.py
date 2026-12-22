"""Finite follow-up to the D1-E contour-based title spacing pilot."""
import json
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_paint as paint
import d1_profiles as profiles
import d1_refine as refine
import d1_replay as replay

ARCHIVE = 'd1-mixed-spacing.json'
SIZES = (22, 33)
RESERVE = 30
CAP = 48
PRIORITY = 13257
QUOTES = '“”‘’「」『』"\''
require = paint.require


def targets():
    old = json.loads((HERE / 'd1-refine.json').read_text('utf8'))
    candidates = {int(n): row['prior'] for n, row in old['titles'].items() if not row['passes']}
    require(len(candidates) == 62 and PRIORITY in candidates
            and not set(candidates).intersection(map(int, old['approved'])), 'Unexpected 62-title cohort')
    return candidates


def eligible_pair(pair):
    """Preserve contiguous Arabic numbers and all quote boundaries."""
    left, right = pair
    han_left, han_right = refine.ideograph(left), refine.ideograph(right)
    digit_left, digit_right = left in '0123456789', right in '0123456789'
    if han_left and digit_right or digit_left and han_right:
        return True
    if left in '（）' and (han_right or digit_right):
        return True
    return right in '（）' and (han_left or digit_left)


def extend_plan(cairo, spaced, base_plan):
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(spaced), lazy=True) as face:
        glyphs = face.getGlyphSet()
        metrics = face['hmtx'].metrics
        em = face['head'].unitsPerEm
        high = 22 * 8

        @lru_cache(maxsize=None)
        def edges(name):
            return refine.mask_edges(cairo, glyphs, name, high, em, antialias=False)

        plans, extra = {}, {}
        for text, (tier, deltas) in base_plan.items():
            names = refine.glyph_sequence(face, text, tier)
            updates = list(deltas)
            edits = extra[text] = []
            for i, (previous, following) in enumerate(zip(names, names[1:])):
                pair = text[i:i+2]
                if not eligible_pair(pair):
                    continue
                require(updates[i] == 0, f'Mixed-spacing pair already changed: {pair}')
                advance = metrics[previous][0] * high / em
                gap = refine.horizontal_gap(edges(previous), edges(following), advance)
                if gap is None:
                    continue
                space = gap * em / high
                cut = min(CAP, max(0, 5 * int((space - RESERVE) // 5)))
                if cut > 0:
                    updates[i] = -cut
                    edits.append(dict(i=i, pair=pair, delta=-cut,
                                      reserve_after=round(space - cut, 3)))
            plans[text] = tier, updates
    return plans, extra


def quote_guard(cairo, face, text, plan, px):
    """Audit unchanged quote adjacencies after shifting earlier advances."""
    from math import floor

    glyphs = face.getGlyphSet()
    em = face['head'].unitsPerEm
    tier, deltas = plan
    names = refine.glyph_sequence(face, text, tier)
    wanted = [i for i in range(len(text) - 1)
              if text[i] in QUOTES or text[i + 1] in QUOTES]
    output = {}
    progress = 0
    for i, (name, delta) in enumerate(zip(names, deltas, strict=True)):
        if i in wanted:
            following = progress + face['hmtx'].metrics[name][0] + delta
            left_x, right_x = progress * px / em, following * px / em
            offset_l, offset_r = floor(left_x), floor(right_x)
            left = refine.mask_edges(cairo, glyphs, name, px, em, left_x - offset_l, threshold=32)
            right = refine.mask_edges(cairo, glyphs, names[i+1], px, em, right_x - offset_r, threshold=32)
            output[i] = refine.horizontal_gap(left, right, offset_r - offset_l)
        progress += face['hmtx'].metrics[name][0] + delta
    return output


def baseline_trial(rt, work, inputs, spaced, targets_by_n, prior):
    mapping = {inputs.titles[n]: tier + 'refined' for n, tier in targets_by_n.items()}
    trial = refine.build_refined(spaced, mapping, prior)
    paths, unit = replay.activate(rt, work, inputs, 'D1MixedEarlier', trial)
    result = {}
    with paint.painter(rt, paths) as draw:
        for n in sorted(targets_by_n):
            data = profiles.measure(draw, inputs, n, unit['unit_font'], unit['unit_h'])
            require(not any(rec['prefixed_space'] for rec, _ in data), f'Unexpected prefix {n}')
            result[n] = dict(
                clearance=profiles.margins_for(inputs, data, profiles.types_for(inputs, n)),
                widths=[record['painted_rect'][2] for record, _ in data],
                signature=profiles.signature(data),
            )
    return result


def choose(rows, extras, base, new, earlier, rt, spaced):
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(spaced), lazy=True) as face:
        for n, row in rows.items():
            text = row['text']
            row['old_refinement'] = earlier[n]
            row['edits'] = extras[text]
            visual = {}
            safety = True
            for px in SIZES:
                initial = quote_guard(rt.cairo, face, text, base[text], px)
                final = quote_guard(rt.cairo, face, text, new[text], px)
                pairs = {i: [initial[i], value] for i, value in final.items()}
                # Existing subpixel overshoot cannot be worsened. Keep T/”
                # visibly separated in both sizes after the first-round fix.
                risk = any(v is not None and (v < 1 if text[i:i+2] == 'T”'
                           else v < 0 and (b is None or v < b)) for i, (b, v) in pairs.items())
                visual[px] = dict(gaps=pairs, risk=risk)
                safety = safety and not risk
            row['quote_neighbors'] = visual
            row['passes'] = (row['passes'] and safety and bool(extras[text])
                             and row['new']['signature'] != earlier[n]['signature']
                             and not profiles.fits(earlier[n]['clearance']))


def load_refinements():
    """Return approved primary n -> tier and text -> (base, per-character deltas)."""
    summary = json.loads((HERE / ARCHIVE).read_text('utf8'))
    selected = {int(n): mode for n, mode in summary['approved'].items()}
    plans = {row['text']: (row['prior'], row['delta']) for n, row in summary['titles'].items()
             if int(n) in selected}
    return selected, plans


def verify_approved(rt, work, inputs, spaced, rows, approved, plans):
    """Repaint the separate candidate map and verify the actual horizontal bounds."""
    mapping = {inputs.titles[n]: mode for n, mode in approved.items()}
    trial = refine.build_refined(spaced, mapping, plans)
    paths, unit = replay.activate(rt, work, inputs, 'D1MixedApproved', trial)
    with paint.painter(rt, paths) as draw:
        for n in sorted(approved):
            data = profiles.measure(draw, inputs, n, unit['unit_font'], unit['unit_h'])
            require(profiles.signature(data) == rows[n]['new']['signature'], f'Mixed raster changed: {n}')
            for (record, _), scale, reserve in zip(data, profiles.gap.SCALES, profiles.pos.MARGIN, strict=True):
                layout = inputs.layouts[scale]
                require(record['ink']['bounds'][0] >= layout['border'] + reserve
                        and not record['prefixed_space'], f'Title boundary changed: {n}')


def outputs(sources):
    import d1_context as ctx

    cohort = targets()
    with paint.runtime() as rt, paint.scratch_space() as work:
        inputs = profiles.load_all(rt, work, sources, build_fonts=False)
        spaced = replay.expanded_base(sources, inputs.titles)
        base = refine.refine_plan(rt.cairo, spaced, {inputs.titles[n]: mode for n, mode in cohort.items()})
        expanded, extra = extend_plan(rt.cairo, spaced, base)
        earlier = baseline_trial(rt, work, inputs, spaced, cohort, base)
        rows, trial_font = refine.collect(rt, work, inputs, spaced, cohort, expanded)
        choose(rows, extra, base, expanded, earlier, rt, spaced)
        approved = {n: row['tier'] for n, row in rows.items() if row['passes']}
        verify_approved(rt, work, inputs, spaced, rows, approved, expanded)
        selected = [PRIORITY, *approved]
        artifacts = {f'd1-mixed-spacing-{px}.png':
                     refine.render_sheet(rt, spaced, rows, trial_font, selected, px)
                     for px in SIZES}
        profiles.check_assets(rt, inputs)
    summary = dict(build=25892462, codepoints=670, live=False, anchor=profiles.ANCHOR,
                   margins=profiles.pos.MARGIN, sizes=SIZES, reserve=RESERVE,
                   first_refinement_sha256=ctx.sha((HERE / 'd1-refine.json').read_bytes()),
                   approved=approved, titles=rows, pictures=selected,
                   png_sha256={name: ctx.sha(data) for name, data in artifacts.items()})
    artifacts[ARCHIVE] = (json.dumps(summary, ensure_ascii=False, indent=2) + '\n').encode()
    return artifacts


if __name__ == '__main__':
    paint.run_cli(outputs)
