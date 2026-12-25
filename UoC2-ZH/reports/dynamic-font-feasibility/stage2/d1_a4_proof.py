"""Audit serialized Alpha 4 rules against unconditional, direct-mapped witnesses."""

from collections import defaultdict
from contextlib import ExitStack
import ctypes as ct
from hashlib import sha256

import d1_a4_font as a4
import d1_context as ctx
import d1_serif_font as serif


_require = serif._require


def _with_metrics(blob):
    with serif._open(blob) as face:
        a4.set_metrics(face)
        return serif._save(face)


def _direct_base(state, plans):
    """Encode expected output glyphs in a font whose GSUB is entirely disabled."""
    with serif._open(state.outlines) as face:
        face.setGlyphOrder(list(state.glyph_order))
        cmap = face.getBestCmap()
        encoded = {}
        for cp, glyph in sorted(cmap.items()):
            encoded.setdefault(glyph, chr(cp))
        unencoded = {}
        words, outlines = {}, {}
        for text, plan in plans.items():
            before, after = state.rules[text, plan]
            display = plan[2]
            _require(before == tuple(cmap[ord(ch)] for ch in text), f"Wrong source glyph order for {text!r}")
            chars = []
            for i, glyph in enumerate(after):
                if glyph in encoded:
                    ch = display[i] if i < len(display) and cmap[ord(display[i])] == glyph else encoded[glyph]
                else:
                    ch = unencoded.setdefault(glyph, chr(0xE000 + len(unencoded)))
                    _require(ord(ch) not in cmap and ord(ch) <= 0xF8FF, "Private-use reference mapping exhausted")
                chars.append(ch)
            words[text], outlines[text] = "".join(chars), after
        del face["GSUB"]
        mapping = {ord(ch): glyph for glyph, ch in unencoded.items()}
        for table in face["cmap"].tables:
            if table.isUnicode() and table.format in (4, 12):
                table.cmap.update(mapping)
        if state.positioning:
            serif._install_gpos(face, state.positioning)
        a4.set_metrics(face)
        return serif._save(face), words, outlines


def _placed_reference(direct, order, spacing, offset, tight=(), amount=0):
    """Apply one offset to every listed glyph without any contextual rules."""
    if not offset and not amount:
        return direct
    from fontTools.otlLib.builder import buildLookup, buildSinglePos, buildValue

    with serif._open(direct) as face:
        face.setGlyphOrder(list(order))
        value = buildValue({"YPlacement": offset})
        subtables = buildSinglePos({glyph: value for glyph in spacing}, face.getReverseGlyphMap())
        table = face["GPOS"].table
        lookup = buildLookup(subtables, table="GPOS")
        serif._append_lookups(table, "kern", [lookup], [len(table.LookupList.Lookup)])
        if tight:
            serif._install_gpos(face, {g: (0, -amount) for g in tight})
        return serif._save(face)


def _stress_cases(state, plans, auxiliary):
    """Separate actual negatives from nested names and unavoidable cmap aliases."""
    with serif._open(state.control) as face:
        cmap = face.getBestCmap()
    registered = {state.rules[text, plan][0]: text for text, plan in plans.items()}
    stress = set(auxiliary)
    for title in plans:
        for other in ("A", "第", "军", " ", "  ", "\u00a0", "\u0378", "j"):
            stress.update((other + title, title + other))
        at = len(title) // 2
        stress.update((title + title, title[:-1], title[1:], title[:at], title[at:]))
        for raw, alias in (("人", "\u2f08"), ("马", "\u2ee2")):
            if raw in title and cmap[ord(raw)] == cmap[ord(alias)]:
                stress.add(title.replace(raw, alias))
    for title in sorted(plans)[:12]:
        stress.update(("\u200d" + title, title + "\u200b", title + "\ufe0f", "\u05d0" + title,
                       title + "\u0627", "\U0001F600" + title))
    stress.discard("")
    nested = stress.intersection(plans)
    stress.difference_update(nested)
    equivalent = {}
    negatives = set()
    for text in stress:
        seq = tuple(cmap.get(ord(ch), ".notdef") for ch in text)
        if seq in registered:
            equivalent[text] = registered[seq]
        else:
            negatives.add(text)
    return negatives, nested, equivalent


def check_pixels(rt, source, control, target, titles, plans, state, offsets, *, sizes=(22, 33, 44), generated=(),
                 tracking=None, extra_boundary=()):
    """Verify exact positioning, outlines and boundary behavior through native SDL_ttf."""
    import d1_alpha_coverage as auxiliary
    from d1_replay import fallback_words

    extras = set(auxiliary.SECURITY_TITLES + auxiliary.TACTICAL_TITLES) | set(fallback_words()[0])
    extras.update(extra_boundary)
    extras.update(("第21装甲师 A-17", "第9联队（临时）", "北非 3/4", "第10挪威警卫队", "A军级集群",
                   "玩家自定义部队", "第27步兵旅 j", " ".join(map(chr, range(32, 127)))))
    if generated:
        extras.update(("第100意大利社会共和国警卫队", "第100捷克斯洛伐克警卫队"))
    _require(set(generated) <= plans.keys(), "Generated titles are missing from the audited plan set")
    guards, nested, equivalents = _stress_cases(state, plans, extras)
    direct, words, outlines = _direct_base(state, plans)
    groups = defaultdict(list)
    for text in plans:
        groups[offsets.get(text, 0), (tracking or {}).get(text.removeprefix(" "), 0)].append(text)
    sdl, ttf = ctx.bind_game(rt.p.GAME)
    version = [ct.c_int() for _ in range(3)]
    ttf.TTF_GetHarfBuzzVersion(*(ct.byref(v) for v in version))
    _require([v.value for v in version] == [8, 1, 1], "Changed shaping library")
    draw = ctx.renderer(sdl, ttf)
    _require(ttf.TTF_Init() == 0, "SDL_ttf initialization failed")
    try:
        return _verify(sdl, ttf, draw, source, control, target, titles, plans, state, sizes,
                       direct, words, outlines, groups, guards, nested, equivalents, extras)
    finally:
        ttf.TTF_Quit()


def _verify(sdl, ttf, draw, source, control, target, titles, plans, state, sizes,
            direct, words, outlines, groups, guards, nested, equivalents, extras):
    report = {}
    source, control = _with_metrics(source), _with_metrics(control)
    with ExitStack() as active:
        candidates = {px: active.enter_context(ctx.font_handle(sdl, ttf, target, px)) for px in sizes}
        for px, mixed in candidates.items():
            with ExitStack() as stack:
                stock, plain = [stack.enter_context(ctx.font_handle(sdl, ttf, blob, px))
                                for blob in (source, control)]
                digest = sha256()
                unlisted = 0
                for n, text in sorted(titles.items()):
                    baseline = draw(stock, text)
                    _require(baseline == draw(plain, text), f"Control drift for {n}/{px}")
                    digest.update(f"{n} {len(baseline[0])} {len(baseline)}\n".encode())
                    digest.update(b"".join(baseline))
                    if text not in plans:
                        _require(baseline == draw(mixed, text), f"Changed unlisted title {n}/{px}")
                        unlisted += 1
                for text in sorted(guards):
                    _require(draw(stock, text) == draw(plain, text) == draw(mixed, text),
                             f"Unexpected boundary or auxiliary change: {text!r}/{px}")
                for text, canonical in sorted(equivalents.items()):
                    _require(draw(plain, text) == draw(plain, canonical) and
                             draw(mixed, text) == draw(mixed, canonical), f"Changed cmap alias: {text!r}/{px}")
                short = "拉姆克旅"
                first = draw(mixed, short)
                for text in sorted(plans)[:5]:
                    ctx.measured(ttf, draw, mixed, text)
                    _require(draw(mixed, short) == first, f"Stale cached title after {text!r}/{px}")
                report[str(px)] = dict(subset_equal=len(titles), original_pixels_sha256=digest.hexdigest(),
                                       untouched=unlisted, targeted=len(plans), boundary_variants=len(guards - extras),
                                       auxiliary=len(guards & extras), nested=len(nested),
                                       equivalent_runs=len(equivalents), direct_reference_equal=0,
                                       switches=min(5, len(plans)), y_groups=len({y for y, _ in groups}),
                                       positioned=sum(len(group) for (value, _), group in groups.items() if value))
        for (offset, amount), texts in sorted(groups.items()):
            spacing = {glyph for text in texts for glyph in outlines[text] if glyph != state.blank}
            tight = set()
            if amount:
                # The witness has no contextual lookups. Never adjust an end glyph
                # merely because it also occurs inside one of these titles.
                skip = set()
                for text in texts:
                    run = outlines[text]
                    start = int(text.startswith(" "))
                    tight.update(run[start:-1])
                    skip.update(run[:start] + run[-1:])
                _require(not tight.intersection(skip), "Tracking witness needs an independent end glyph")
            reference = _placed_reference(direct, state.glyph_order, spacing, offset, tight, amount)
            for px, mixed in candidates.items():
                with ctx.font_handle(sdl, ttf, reference, px) as witness:
                    for text in texts:
                        actual = ctx.measured(ttf, draw, mixed, text)
                        intended = ctx.measured(ttf, draw, witness, words[text])
                        _require(actual == intended, f"Wrong glyph sequence or YPlacement at {px}px: {text!r}")
                        report[str(px)]["direct_reference_equal"] += 1
    return report
