"""Same-source D2 fonts with bounded, whole-string OpenType layout rules."""
import ctypes
from functools import lru_cache
from hashlib import sha256
import math
from pathlib import Path
import sys
from unicodedata import category


STAGE2 = Path(__file__).resolve().parents[1] / "stage2"
if str(STAGE2) not in sys.path:
    sys.path.insert(0, str(STAGE2))

import d1_a3_font as subset
import d1_context as native
import d1_serif_font as serif
import d1_serif_roster_font as roster


FAMILIES = frozenset({"UoC2D2Obj1", "UoC2D2Score1", "UoC2D2Bonus1", "UoC2D2Desc1"})
SIZES = frozenset({21, 22, 24})
DESCRIPTION = "UoC2D2Desc1"
REGULAR_SHA256 = "efa5e49879a789c1ecad8f07e1813c7f9aa6c4b951fdbb5791d85d67345632d7"
MODIFICATIONS = (" Modified for UoC2 D2 Alpha 1 from the 1.001 source."
                 " Removed 887 unencoded Japanese and Korean localized Han alternates."
                 " Added contextual whole-title glyph variants for the objective and score sheets.")
MIN_WIDTH = 40
MIN_HEIGHT = 74
TRACKING = 25


def _fonttools(wheel):
    path = str(wheel.resolve(strict=True))
    if path not in sys.path:
        sys.path.insert(0, path)
    import fontTools

    if fontTools.__version__ != "4.69.1":
        raise ValueError("Use the verified FontTools 4.69.1 wheel")


@lru_cache(maxsize=1)
def _bold_subset(raw):
    return subset.subset(raw, family="UoC2D2Obj1", version="0.1", alpha=1)


@lru_cache(maxsize=len(FAMILIES))
def _control(raw, family):
    if family == DESCRIPTION:
        return _regular_control(raw, family)
    control = _bold_subset(raw)
    with serif._open(control) as face, serif._open(raw) as source:
        if family != "UoC2D2Obj1":
            subset._rename(face, family=family, version="0.1", alpha=1)
        for record in face["name"].names:
            if record.nameID == 10:
                original = source["name"].getName(10, record.platformID, record.platEncID, record.langID)
                record.string = original.toUnicode() + MODIFICATIONS
        return serif._save(face)


def _regular_control(raw, family):
    from fontTools import subset as font_subset

    if sha256(raw).hexdigest() != REGULAR_SHA256:
        raise ValueError("Use the pinned Noto Serif CJK SC Regular 1.001 for UoC2D2Desc1")
    postscript = family + "-Regular"
    fullname = family + " Regular"
    with serif._open(raw) as face:
        signature = serif._cmap_signature(face)
        regional = subset._unmapped_regionals(face)
        for index, removed in regional.items():
            for extension in face["GSUB"].table.LookupList.Lookup[index].SubTable:
                form = extension.ExtSubTable
                form.mapping = {source: target for source, target in form.mapping.items() if target not in removed}
        unicodes, empty = set(), []
        for table in face["cmap"].tables:
            if table.format == 14:
                unicodes.update(table.uvsDict)
                unicodes.update(cp for rows in table.uvsDict.values() for cp, _ in rows)
            elif table.cmap:
                unicodes.update(table.cmap)
            else:
                empty.append(table)
        options = font_subset.Options(layout_features=["*"], name_IDs=["*"], name_languages=["*"],
                                      name_legacy=True, legacy_cmap=True, symbol_cmap=True,
                                      notdef_outline=True, prune_unicode_ranges=False,
                                      prune_codepage_ranges=False)
        keep = font_subset.Subsetter(options=options)
        keep.populate(unicodes=unicodes)
        keep.subset(face)
        face["cmap"].tables.extend(table for table in empty if table not in face["cmap"].tables)
        values = {1: family, 3: postscript + "-Alpha1", 4: fullname, 5: "Version 0.1", 6: postscript,
                  16: family, 18: fullname, 20: postscript, 21: family, 25: postscript}
        for record in face["name"].names:
            if record.nameID in values:
                record.string = values[record.nameID]
            elif record.nameID == 10:
                record.string = record.toUnicode() + MODIFICATIONS
        cff = face["CFF "].cff
        top = cff.topDictIndex[0]
        original = cff.fontNames[0]
        cff.fontNames[0] = postscript
        top.FamilyName, top.FullName, top.version = family, fullname, "0.1"
        for fd in top.FDArray:
            fd.FontName = fd.FontName.replace(original, postscript, 1)
        face["head"].fontRevision = 0.1
        control = serif._save(face)
    with serif._open(control) as face:
        glyphs = set(face.getGlyphOrder())
        if (serif._cmap_signature(face) != signature or serif.MAX_GLYPHS-len(glyphs) != subset.CAPACITY
                or any(glyphs & removed for removed in regional.values())):
            raise RuntimeError("Regular source subset changed coverage or glyph capacity")
    return control


def _widths(sdl, ttf, blob, px, texts):
    values = {}
    with native.font_handle(sdl, ttf, blob, px) as font:
        for text in texts:
            width, height = ctypes.c_int(), ctypes.c_int()
            result = ttf.TTF_SizeUTF8(font, text.encode("utf8"), ctypes.byref(width), ctypes.byref(height))
            if result != 0 or width.value <= 0:
                raise ValueError(f"Unable to measure {text!r} at {px} px")
            values[text] = width.value
    return values


def _inputs(control, targets):
    with serif._open(control) as face:
        cmap = face.getBestCmap()
        sequences = {}
        for text in targets:
            try:
                glyphs = tuple(cmap[ord(ch)] for ch in text)
            except KeyError as error:
                raise ValueError(f"D2 font source lacks U+{error.args[0]:04X} in {text!r}") from error
            if ".notdef" in glyphs:
                raise ValueError(f"D2 font source lacks a glyph in {text!r}")
            sequences[text] = glyphs
        advance = face["hmtx"].metrics
        return sequences, {text: sum(advance[g][0] for g in run) for text, run in sequences.items()}


def _append_outlines(face, specs):
    from fontTools.misc.roundTools import otRound
    from fontTools.misc.transform import Transform
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.t2CharStringPen import T2CharStringPen
    from fontTools.pens.transformPen import TransformPen

    order = face.getGlyphOrder().copy()
    top = face["CFF "].cff.topDictIndex[0]
    strings = top.CharStrings
    hmtx, vmtx, vorg = face["hmtx"].metrics, face["vmtx"].metrics, face["VORG"]
    source_ids = face.getReverseGlyphMap()
    glyphs = face.getGlyphSet()
    occupied = set(order)
    free = (name for i in range(1, min(top.CIDCount, 65536))
            if (name := f"cid{i:05d}") not in occupied)
    if len(order) + len(specs) > serif.MAX_GLYPHS:
        raise ValueError(f"D2 requires {len(specs)} glyph variants but only {serif.MAX_GLYPHS-len(order)} fit")
    pivot = vorg.defaultVertOriginY - face["head"].unitsPerEm / 2
    # The bonus title and its description share a close two-line slot.
    # Keep replacement descenders away from the following line. Source
    # glyphs, line metrics, the unit sheet and all shared label styles stay put.
    family = face["name"].getDebugName(1)
    rise = {"UoC2D2Bonus1": 130, DESCRIPTION: -40}.get(family, 0)
    variants = {}
    for glyph, horizontal, vertical, tracking in sorted(specs):
        alias = next(free)
        x, y = horizontal / 100, vertical / 100
        if family == "UoC2D2Bonus1":
            y = min(.80, y)
        fd = top.FDSelect[source_ids[glyph]]
        private = top.FDArray[fd].Private
        advance, bearing = hmtx[glyph]
        advance = max(0, otRound(advance*x) - tracking)
        width = None if advance == private.defaultWidthX else advance-private.nominalWidthX
        pen = T2CharStringPen(width, glyphs)
        glyphs[glyph].draw(TransformPen(pen, Transform(xx=x, yy=y, dy=pivot*(1-y)+rise)))
        outline = pen.getCharString(private=private, globalSubrs=top.GlobalSubrs)
        bounds = BoundsPen(glyphs)
        outline.draw(bounds)
        lsb = otRound(bounds.bounds[0] if bounds.bounds else bearing*x)
        top_bearing = otRound(vorg[glyph]-bounds.bounds[3]) if bounds.bounds else vmtx[glyph][1]
        hmtx[alias], vmtx[alias], vorg[alias] = (advance, lsb), (vmtx[glyph][0], top_bearing), vorg[glyph]
        strings.charStrings[alias] = len(strings.charStringsIndex)
        strings.charStringsIndex.append(outline)
        top.FDSelect.append(fd)
        order.append(alias)
        variants[glyph, horizontal, vertical, tracking] = alias
    face.setGlyphOrder(order)
    top.charset = order
    top.numGlyphs = face["maxp"].numGlyphs = len(order)
    return variants


def _compile(control, sizes, padded=()):
    with serif._open(control) as face:
        if not sizes:
            return control
        capacity = serif.MAX_GLYPHS - face["maxp"].numGlyphs
        for step in (2, 4, 6, 8, 12):
            specs = {}
            for run, size in sizes.items():
                width = MIN_WIDTH + step * ((size-MIN_WIDTH)//step)
                specs[run] = tuple((glyph, width, max(width, MIN_HEIGHT), TRACKING if i+1 < len(run) else 0)
                                   for i, glyph in enumerate(run))
            needed = set().union(*specs.values())
            if len(needed) <= capacity:
                break
        else:
            raise ValueError(f"D2 requires {len(needed)} glyph variants but only {capacity} fit")
        variants = _append_outlines(face, needed)
        table = face["GSUB"].table
        original = len(table.LookupList.Lookup)
        first_liga = min(serif._feature_indexes(table, "liga"))
        rules = {run: tuple(variants[key] for key in keys) for run, keys in specs.items()}
        # Scratch adds a leading space before rasterizing a negative first
        # bearing. Preserve its original advance and reuse the exact title.
        space = (face.getBestCmap()[32],)
        for run in padded:
            rules[space + run] = space + rules[run]
        if face["name"].getDebugName(1) == DESCRIPTION:
            from d2_compact import compact
            compact(face, rules)
        else:
            roster._gsub(face, rules)
        # OpenType must see both f glyphs before the source 'ff' ligature.
        # The remapping retains all existing lookups and their relative order.
        order = [*range(first_liga), *range(original, len(table.LookupList.Lookup)), *range(first_liga, original)]
        table.LookupList.subset_lookups(order)
        table.FeatureList.subset_lookups(order)
        return serif._save(face)


def build_font(source: Path, family: str, targets: dict[str, int], px: int, wheel: Path, *, padded=()) -> bytes:
    """Build a loadable CFF font and enforce each target's SDL_ttf width budget."""
    if family not in FAMILIES or type(px) is not int or px not in SIZES:
        raise ValueError("Use a D2 objective, score, bonus or description family and 21, 22 or 24 px")
    if family == DESCRIPTION and px != 21:
        raise ValueError("Use 21 px for the D2 description face")
    for text, limit in targets.items():
        if (not isinstance(text, str) or not text.strip()
                or any(category(ch) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for ch in text)
                or type(limit) is not int or limit <= 0):
            raise ValueError(f"Invalid exact title and width budget: {text!r}, {limit!r}")
    _fonttools(wheel)
    control = _control(source.read_bytes(), family)
    sequences, nominal = _inputs(control, targets)
    sdl, ttf = native.bind_game(native.p.GAME)
    if ttf.TTF_Init() != 0:
        raise RuntimeError("SDL_ttf initialization failed")
    try:
        before = _widths(sdl, ttf, control, px, targets)
        sizes = {}
        for text, limit in targets.items():
            if before[text] <= limit:
                continue
            run = sequences[text]
            narrower = limit + (len(run)-1) * TRACKING * px/1000
            reference = max(before[text], nominal[text] * px/1000)
            size = max(MIN_WIDTH, min(100, 2 * math.floor(50*narrower/reference)))
            sizes[run] = min(size, sizes.get(run, 100))

        while True:
            font = _compile(control, sizes, [sequences[text] for text in sorted(padded)])
            observed = _widths(sdl, ttf, font, px, targets)
            failures = {text: (observed[text], limit) for text, limit in targets.items() if observed[text] > limit}
            if not failures:
                return font
            unexpected = set(failures) - {text for text, run in sequences.items() if run in sizes}
            if unexpected:
                raise RuntimeError(f"Whole-string rules changed untargeted widths: {sorted(unexpected)!r}")
            stuck = {text: width for text, width in failures.items() if sizes[sequences[text]] == MIN_WIDTH}
            if stuck:
                raise ValueError(f"D2 needs a wider row or split layout below {MIN_WIDTH}% width at {px} px: {stuck}")
            revised = {}
            for text, (width, limit) in failures.items():
                run = sequences[text]
                size = sizes[run]
                narrower = max(MIN_WIDTH, min(size-2, 2 * math.floor(50*size*limit/width)))
                revised[run] = min(narrower, revised.get(run, size))
            sizes.update(revised)
    finally:
        ttf.TTF_Quit()
