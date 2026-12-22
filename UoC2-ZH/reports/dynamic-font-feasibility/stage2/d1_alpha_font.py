"""Build the Alpha 1 title face without modifying the source title strings."""

import json
from io import BytesIO
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAMILY = "UoC2D1Alpha"
STYLE = "Bold"
POSTSCRIPT = FAMILY + "-" + STYLE


def accepted_rules(titles):
    """Load the complete rules accepted by the D1-E rendering regression."""
    import d1_combined as combined
    import d1_initial as initial
    import d1_mixed_spacing as mixed
    from d1_paint import require

    older, prefixes, first, repairs, plans = combined.choices()
    initials = initial.load_selection()
    second, additional = mixed.load_refinements()
    require(not set(plans) & set(additional), "Repeated D1-E refinement targets")
    accepted = json.loads((HERE / "d1-acceptance.json").read_text("utf8"))
    mapping = older | prefixes | first | repairs | initials | second
    require(set(mapping) <= titles.keys() and accepted["registered"] == len(mapping)
            and accepted["aliases"] == len(prefixes | initials), "D1-E selection changed")
    return mapping, prefixes, plans | additional, initials


def source_prefixes(selected):
    """Resolve negative-bearing titles using both captured FreeType sizes."""
    prior = json.loads((HERE / "d1-bearing.json").read_text("utf8"))
    negative = set().union(*map(set, prior["families"]["smiley"]["real"]["negative_at_size"].values()))
    return set(selected) & negative


def validate(base_font, titles, shorts, tiers, plans):
    from d1_paint import require
    import d1_refine as refine
    import d1_spacing as spacing

    cmap = base_font.getBestCmap()
    require(len(cmap) >= 670 and 32 in cmap and "GSUB" not in base_font,
            "Use the no-GSUB replay master with at least 670 codepoints")
    require(shorts.keys() <= titles.keys() and tiers.keys() <= shorts.keys(), "Unknown short-title ID")
    require(plans.keys() <= set(shorts.values()), "Short-title plan without a target")
    for n, version in shorts.items():
        original = titles[n]
        same_text_adjustment = (version == original and version in plans and any(plans[version][1]))
        require(original and original == original.strip() and version and version == version.strip()
                and (len(version) < len(original) or same_text_adjustment),
                f"Expected shorter whole-title text or nonzero same-text plan at {n}")
        require(all(ord(ch) in cmap and cmap[ord(ch)] != ".notdef" for ch in original + version)
                and not any(ord(ch) < 32 for ch in original + version),
                f"Cannot shape unmapped or control character in title {n}")
        if n in tiers:
            require(tiers[n] in spacing.ALL_MODES or tiers[n] in refine.BASE,
                    f"Unsupported short-title tier at {n}")


def choose_plan(n, short, tiers, plans, original, previous, spaced_font):
    """Use the supplied display text and its measured advance plan."""
    import d1_refine as refine
    from d1_paint import require

    if short in plans:
        base, deltas = plans[short]
        requested = tiers.get(n, base)
        require(base in refine.BASE.values() and refine.BASE.get(requested, requested) == base,
                f"Conflicting short-title plan at {n}")
        require(len(deltas) == len(short) and deltas[-1] == 0 and all(type(n) is int for n in deltas),
                f"Invalid per-character short-title plan at {n}")
        return refine.glyph_sequence(spaced_font, short, base), deltas
    if n in tiers:
        base = refine.BASE.get(tiers[n], tiers[n])
    else:
        base = previous.get("prior", refine.BASE.get(original, original))
    # Reuse a checked adjustment only if the same pair survives the shortening.
    inherited = {}
    if n not in tiers and base == previous.get("prior"):
        word = previous["text"]
        for i, value in enumerate(previous["delta"][:-1]):
            pair = word[i:i + 2]
            inherited.setdefault(pair, set()).add(value)
    deltas = [0] * len(short)
    for i in range(len(short) - 1):
        options = inherited.get(short[i:i + 2], set())
        if len(options) == 1:
            deltas[i] = next(iter(options))
    return refine.glyph_sequence(spaced_font, short, base), deltas


def rename(font):
    """Rename the family while retaining source rights and license records."""
    names = font["name"]
    values = {1: FAMILY, 2: STYLE, 3: POSTSCRIPT + "-Alpha1", 4: FAMILY + " " + STYLE,
              5: "Version 0.1", 6: POSTSCRIPT, 16: FAMILY, 17: STYLE,
              18: FAMILY + " " + STYLE, 20: POSTSCRIPT, 21: FAMILY, 22: STYLE, 25: POSTSCRIPT}
    for rec in names.names:
        if rec.nameID in values:
            rec.string = values[rec.nameID]
    locations = {(r.platformID, r.platEncID, r.langID) for r in names.names if r.nameID == 1}
    for location in locations:
        for key in (1, 2, 4, 6, 16, 17):
            names.setName(values[key], key, *location)
    font["OS/2"].usWeightClass = 700
    font["OS/2"].fsSelection = (font["OS/2"].fsSelection & ~(1 | 64)) | 32
    font["head"].macStyle = (font["head"].macStyle & ~2) | 1


def append_exact(font, rules):
    """Apply full-title per-glyph aliases after the established D1-E lookups."""
    from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
    import d1_refine as refine
    import d1_upright as upright
    from fontTools.ttLib import TTFont

    shell = TTFont(BytesIO(upright.save_font(font)), recalcTimestamp=False, recalcBBoxes=False)
    order = font.getGlyphOrder()
    names = {}
    groups = {}
    # A single substitution lookup can serve unrelated source glyphs. Group
    # disjoint pairs to avoid hundreds of 16-bit offsets and repacking passes.
    moves = []
    for before, after in rules:
        groups.setdefault(len(before), []).append((before, after))
        for pair in zip(before, after, strict=True):
            if pair[0] == pair[1] or pair in names:
                continue
            index = next((i for i, table in enumerate(moves) if pair[0] not in table), len(moves))
            if index == len(moves):
                moves.append({})
            moves[index][pair[0]] = pair[1]
            names[pair] = f"AlphaMove{index}"
    lines = ["languagesystem DFLT dflt;", "languagesystem hani dflt;", "languagesystem latn dflt;",
             f"@All = [{' '.join(order)}];"]
    for i, table in enumerate(moves):
        lines.append(f"lookup AlphaMove{i} useExtension {{")
        lines.extend(f"  sub {before} by {after};" for before, after in table.items())
        lines.append(f"}} AlphaMove{i};")
    lines.append("feature calt {")
    for size, group in sorted(groups.items(), reverse=True):
        lines.append(f"lookup AlphaTitle{size} useExtension {{")
        for before, _ in group:
            full = " ".join(name + "'" for name in before)
            lines.append(f"  ignore sub @All {full}, {full} @All;")
        for before, after in group:
            tokens = [left + "'" + (f" lookup {names[left, right]}" if left != right else "")
                      for left, right in zip(before, after, strict=True)]
            lines.append(f"  sub {' '.join(tokens)};")
        lines.append(f"}} AlphaTitle{size};")
    lines.append("} calt;")
    addOpenTypeFeaturesFromString(shell, "\n".join(lines), tables=["GSUB"])
    old, added = font["GSUB"].table, shell["GSUB"].table
    shift = len(old.LookupList.Lookup)
    for lookup in added.LookupList.Lookup:
        refine.offset_lookup_records(lookup, shift)
    old.LookupList.Lookup.extend(added.LookupList.Lookup)
    old.LookupList.LookupCount = len(old.LookupList.Lookup)
    roots = sorted({shift + index for entry in added.FeatureList.FeatureRecord if entry.FeatureTag == "calt"
                    for index in entry.Feature.LookupListIndex})
    for entry in old.FeatureList.FeatureRecord:
        if entry.FeatureTag == "calt":
            entry.Feature.LookupListIndex.extend(roots)
            entry.Feature.LookupCount = len(entry.Feature.LookupListIndex)


def build(base: bytes, titles: dict[int, str], shorts: dict[int, str], *,
          tiers=None, plans=None, narrow=()) -> bytes:
    """Build Alpha 1. Explicit tiers use plain spacing unless supplied a text-keyed plan."""
    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont
    from d1_paint import require
    import d1_combined as combined
    import d1_upright as upright

    tiers = {} if tiers is None else tiers
    plans = {} if plans is None else plans
    with TTFont(BytesIO(base), lazy=True) as source:
        validate(source, titles, shorts, tiers, plans)
    normal, aliases, refinements, initials = accepted_rules(titles)
    old = {n: tier for n, tier in normal.items() if n not in shorts}
    require(set(narrow) <= titles.keys() - normal.keys() - shorts.keys() and
            not source_prefixes(narrow), "Recheck full-coverage narrow-tier repair")
    old.update({n: "narrow" for n in narrow})
    old_aliases = {n: tier for n, tier in aliases.items() if n not in shorts}
    old_initials = {n: tier for n, tier in initials.items() if n not in shorts}
    retired = {titles[n] for n in shorts}
    ordinary_plans = {text: plan for text, plan in refinements.items() if text not in retired}
    rendered = combined.build(base, titles, old, old_aliases, ordinary_plans, initials=old_initials)
    font = TTFont(BytesIO(rendered), recalcTimestamp=False, recalcBBoxes=False)
    rename(font)
    if not shorts:
        return upright.save_font(font)

    by_number = json.loads((HERE / "d1-mixed-spacing.json").read_text("utf8"))["titles"]
    glyph_set = font.getGlyphSet()
    order = font.getGlyphOrder().copy()
    cmap = font.getBestCmap()
    glyf, hmtx = font["glyf"], font["hmtx"].metrics
    blank = "alphaTitleBlank"
    require(blank not in hmtx, "Duplicate Alpha zero-advance glyph")
    glyf[blank] = TTGlyphPen(None).glyph()
    hmtx[blank] = 0, 0
    vertical = font["vmtx"].metrics if "vmtx" in font else None
    if vertical is not None:
        vertical[blank] = 0, 0
    order.append(blank)

    def adjusted(glyph, change):
        if not change:
            return glyph
        name = f'{glyph}.ref{"m" if change < 0 else "p"}{abs(change)}'
        advance, bearing = hmtx[glyph]
        require(advance + change > 0, f"Invalid Alpha advance for {glyph}")
        if name in hmtx:
            require(hmtx[name] == (advance + change, bearing), f"Refinement alias collision at {name}")
            return name
        pen = TTGlyphPen(glyph_set)
        pen.addComponent(glyph, (1, 0, 0, 1, 0, 0))
        component = pen.glyph()
        glyf[name] = component
        component.recalcBounds(glyf)
        hmtx[name] = advance + change, bearing
        if vertical is not None:
            vertical[name] = vertical[glyph]
        order.append(name)
        return name

    with_prefix = source_prefixes(shorts)
    require(not ({" " + titles[n] for n in with_prefix} & set(titles.values())),
            "Leading-space alias also names an ordinary title")
    rules = []
    for n, short in sorted(shorts.items()):
        original = tuple(cmap[ord(ch)] for ch in titles[n])
        glyphs, deltas = choose_plan(n, short, tiers, plans, normal.get(n, "control"),
                                     by_number.get(str(n), {}), font)
        output = tuple(adjusted(glyph, move) for glyph, move in zip(glyphs, deltas, strict=True))
        if n in initials and short.startswith("A"):
            require(deltas[0] == 0, f"Alpha plan changed an initial-preserving A at {n}")
            output = (cmap[ord("A")], *output[1:])
        output += (blank,) * (len(original) - len(output))
        rules.append((original, output))
        if n in with_prefix:
            rules.append(((cmap[32], *original), (cmap[32], *output)))
    require(len({source for source, _ in rules}) == len(rules), "Alpha whole-title glyph collision")
    font.setGlyphOrder(order)
    append_exact(font, rules)
    return upright.save_font(font)
