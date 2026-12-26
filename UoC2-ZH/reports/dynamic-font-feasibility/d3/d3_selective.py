"""Compare stock and exact-title CFF variants with the game's SDL_ttf."""

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile


FAMILY = "UoC2D3Title1"
POSTSCRIPT = FAMILY + "-Bold"
SOURCE = "_packages/base/assets/fonts/NotoSerifCJKsc-Bold.otf"
SIZES = (20, 30, 40)
BUDGET_150 = 228
SCALES = {
    "波罗的海沿岸第2方面军": 15,
    "南斯拉夫人民解放军第1集团军": 11,
}
CONTROLS = (
    "列宁格勒方面军",
    "VII US",
    "5/5",
    "波罗的海沿岸第1方面军",
    "第2方面军",
    "党卫军第6装甲集团军",
    *(prefix + title + suffix for title in SCALES
      for prefix, suffix in (("X", ""), (" ", ""), ("", "X"), ("", "司令部"))),
)


def _build(source):
    from d1_a3_font import subset
    import d1_serif_font as serif
    from d1_serif_roster_font import _gsub

    control = subset(source, family=FAMILY, version="0.1", alpha=1)
    with serif._open(control) as font:
        cmap = font.getBestCmap()
        glyph_runs = {title: tuple(cmap[ord(char)] for char in title) for title in SCALES}
        specs = {(glyph, SCALES[title], False)
                 for title, glyphs in glyph_runs.items() for glyph in glyphs}
        # Expand directly because D1's public roster plans stop at 14/22.
        _, variants, _ = serif._append_variants(font, specs, {})
        _gsub(font, {glyphs: tuple(variants[glyph, SCALES[title], False] for glyph in glyphs)
                     for title, glyphs in glyph_runs.items()})
        for record in font["name"].names:
            if record.nameID == 10:
                record.string = record.toUnicode().replace(
                    "UoC2 D1 Alpha 1", "UoC2 D3 Alpha 1 HQ title experiment"
                )
        candidate = serif._save(font)
    with serif._open(candidate) as font:
        if font["name"].getDebugName(6) != POSTSCRIPT or font["CFF "].cff.fontNames != [POSTSCRIPT]:
            raise ValueError("D3 font renaming did not survive serialization")
    return candidate


def _measure(game, source, candidate, on_masks):
    import d1_context as native

    sdl, ttf = native.bind_game(game)
    if ttf.TTF_Init() != 0:
        raise RuntimeError("Could not initialize the game's SDL_ttf")
    try:
        draw = native.renderer(sdl, ttf)
        results = {}
        for px in SIZES:
            with (native.font_handle(sdl, ttf, source, px) as original,
                  native.font_handle(sdl, ttf, candidate, px) as selective):
                titles = {}
                for title, tier in SCALES.items():
                    before = native.measured(ttf, draw, original, title)
                    after = native.measured(ttf, draw, selective, title)
                    base, edited = native.metrics(before), native.metrics(after)
                    if edited["width"] >= base["width"]:
                        raise RuntimeError(f"Exact-title substitution did not narrow {title!r} at {px}px")
                    row = {"scale": f"{tier}/22", "original": base, "selective": edited}
                    if px == 30:
                        row["fits_budget_150"] = edited["width"] <= BUDGET_150
                        if on_masks is not None:
                            on_masks(title, (base["width"], base["height"], b"".join(before)),
                                     (edited["width"], edited["height"], b"".join(after)))
                    titles[title] = row
                for title in CONTROLS:
                    if (native.measured(ttf, draw, original, title) !=
                            native.measured(ttf, draw, selective, title)):
                        raise RuntimeError(f"Control raster changed for {title!r} at {px}px")
            results[str(px)] = {"titles": titles, "exact_raster_controls": len(CONTROLS)}
        return results
    finally:
        ttf.TTF_Quit()


def verify(game: Path, wheel: Path, *, on_masks=None) -> dict:
    """Build in memory and measure stock and derivative on the stock renderer.

    If supplied, on_masks(text, original, selective) receives the two title
    rasters at 30px as (width, height, tightly packed gray alpha bytes).
    """
    stage2 = str(Path(__file__).resolve().parents[1] / "stage2")
    if sha256(wheel.read_bytes()).hexdigest() != "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a":
        raise ValueError("Unexpected FontTools wheel")
    if sha256((game / SOURCE).read_bytes()).hexdigest() != "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b":
        raise ValueError("Unexpected original serif font")
    paths = [str(wheel.resolve(strict=True)), stage2]
    sys.path[:0] = paths
    try:
        import fontTools

        if fontTools.__version__ != "4.69.1":
            raise ValueError("Expected the local FontTools 4.69.1 wheel")
        source = (game / SOURCE).read_bytes()
        candidate = _build(source)
        results = _measure(game, source, candidate, on_masks)
    finally:
        del sys.path[:len(paths)]

    member = f"UoC2-ZH-Enhanced/assets/fonts/{POSTSCRIPT}.ttf"
    stream = BytesIO()
    with ZipFile(stream, "w", compression=ZIP_DEFLATED, compresslevel=9) as zipped:
        zipped.writestr(member, candidate)
    return {
        "family": FAMILY,
        "file": member,
        "budget_150_px": BUDGET_150,
        "bytes": len(candidate),
        "sha256": sha256(candidate).hexdigest(),
        "single_member_zip_bytes": stream.tell(),
        "controls": list(CONTROLS),
        "sizes": results,
    }
