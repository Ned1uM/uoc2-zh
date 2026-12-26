"""Compare the enhancement candidate's bold faces as possible D3 carriers."""

import ctypes as ct
from hashlib import file_digest, sha256
from pathlib import Path
import sys
from zipfile import ZipFile
from zlib import compressobj

from d3_selective import BUDGET_150, CONTROLS, SCALES, SIZES, SOURCE


ROOT = "UoC2-ZH-Enhanced/assets/fonts/"
ARCHIVE_SHA256 = "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90"
SOURCE_SHA256 = "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b"
WHEEL_SHA256 = "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a"
MEMBERS = {
    "UoC2D1Serif7-Bold.ttf": "82f740f4b3454628cc54e2e3fb7275f80611155a1979a08c0a5bd27ab72d92e1",
    "UoC2D2Bonus4-Bold.ttf": "b8c9c7a7c8b320b2201dd361139077f92598ed0ebee2638e7d4df98e847bb314",
    "UoC2D2Obj4-Bold.ttf": "430da74f0c944b13e0e07043e706502509ea1a2588bacb4fa440ce39460c8268",
    "UoC2D2Score4-Bold.ttf": "d8590024d4c16c95c01feb3311d404ac14ea989c28fc99d8d896473861f54e68",
}
BONUS = "UoC2D2Bonus4-Bold.ttf"
PLACEHOLDER = "VII US"
BONUS_COMPRESSED = (
    "Rout Army Group North",
    "肃清党卫军第11“北欧”志愿装甲掷弹兵师",
)
BONUS_NORMAL = ("占领目标", "20", "加来")
BONUS_SIZES = (14, 21, 28)


def _checked(data: bytes, expected: str, label: str) -> bytes:
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Fingerprint mismatch: {label}")
    return data


def _members(candidate_zip: Path):
    with candidate_zip.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise ValueError("Expected the pinned v1.1.0-rc.1 enhancement archive")
        stream.seek(0)
        with ZipFile(stream) as zipped:
            blobs = {name: _checked(zipped.read(ROOT + name), digest, name)
                     for name, digest in MEMBERS.items()}
            packed = {name: zipped.getinfo(ROOT + name).compress_size for name in MEMBERS}
    return blobs, packed


def _corpus(names: list[str]):
    if (len(names) != 288 or len(set(names)) != 288 or PLACEHOLDER in names
            or any(not name.strip() or any(ch in name for ch in "\0\r\n") for name in names)):
        raise ValueError("Expected 288 distinct roster titles without the VII US placeholder")
    return sorted([*names, PLACEHOLDER])


def _ink(rows):
    """Keep the original top-left origin; strip only transparent trailing area."""
    trimmed = [row.rstrip(b"\0") for row in rows]
    while trimmed and not trimmed[-1]:
        trimmed.pop()
    return trimmed


def _compare(native, sdl, ttf, draw, stock, blobs, corpus):
    rows = {name: {} for name in blobs}
    for px in SIZES:
        with native.font_handle(sdl, ttf, stock, px) as original:
            baseline = {name: native.measured(ttf, draw, original, name) for name in corpus}
        for filename, blob in blobs.items():
            changed, ink_changed, height_changed = [], [], []
            with native.font_handle(sdl, ttf, blob, px) as carrier:
                for name, original in baseline.items():
                    candidate = native.measured(ttf, draw, carrier, name)
                    if candidate != original:
                        changed.append(name)
                        if _ink(candidate) != _ink(original):
                            ink_changed.append(name)
                        if len(candidate) != len(original):
                            height_changed.append(name)
            rows[filename][str(px)] = {
                "count": len(changed), "names": changed, "ink_count": len(ink_changed),
                "ink_names": ink_changed, "line_height_changed_count": len(height_changed),
            }
    result = {}
    for filename, sizes in rows.items():
        changed = sorted({name for row in sizes.values() for name in row["names"]})
        ink_changed = sorted({name for row in sizes.values() for name in row["ink_names"]})
        result[filename] = {
            "sha256": MEMBERS[filename], "sizes": sizes,
            "changed_count": len(changed), "changed_names": changed,
            "ink_changed_count": len(ink_changed), "ink_changed_names": ink_changed,
        }
    return result


def _add_rules(source):
    import d1_serif_font as serif
    from d1_serif_roster_font import _gsub

    with serif._open(source) as font:
        cmap = font.getBestCmap()
        runs = {title: tuple(cmap[ord(char)] for char in title) for title in SCALES}
        specs = {(glyph, SCALES[title], False) for title, run in runs.items() for glyph in run}
        # Keep the stock and D2 lookups in order. This appends the two D3 rules.
        _, variants, _ = serif._append_variants(font, specs, {})
        _gsub(font, {run: tuple(variants[glyph, SCALES[title], False] for glyph in run)
                     for title, run in runs.items()})
        return serif._save(font)


def _deflate9_size(blob):
    encoder = compressobj(level=9, wbits=-15)
    return len(encoder.compress(blob)) + len(encoder.flush())


def _bonus_replay(native, sdl, ttf, draw, source, candidate, labels):
    """Compare the original and modified Bonus4 in all recorded name/strike pairs."""
    if len(labels) != 1710 or len({s for s, _ in labels}) != 855:
        raise ValueError("Unexpected bonus name inventory")
    ttf.TTF_SetFontStyle.argtypes = (ct.c_void_p, ct.c_int)
    ttf.TTF_SetFontStyle.restype = None
    ttf.TTF_GlyphMetrics.argtypes = (ct.c_void_p, ct.c_uint16, *([ct.POINTER(ct.c_int)]*5))
    ttf.TTF_GlyphMetrics.restype = ct.c_int
    counts = {}
    for px in BONUS_SIZES:
        digest = sha256()
        padded = 0
        with (native.font_handle(sdl, ttf, source, px) as before,
              native.font_handle(sdl, ttf, candidate, px) as after):
            for strike in (False, True):
                for handle in (before, after):
                    ttf.TTF_SetFontStyle(handle, 8 if strike else 0)
                for text in sorted(t for t, flag in labels if flag == strike):
                    left = ct.c_int()
                    if ttf.TTF_GlyphMetrics(before, ord(text[0]), ct.byref(left), None, None, None, None):
                        raise ValueError("Missing D2 title bearing")
                    padded += left.value < 0
                    for sample in ([text, " "+text] if left.value < 0 else [text]):
                        a = native.measured(ttf, draw, before, sample)
                        if a != native.measured(ttf, draw, after, sample):
                            raise ValueError(f"Changed D2 title {sample!r}, {px}px, strike {strike}")
                        digest.update(sha256(b"".join(a)).digest())
        counts[str(px)] = dict(name_states=len(labels), extra_padded=padded, identical=True,
                               ordered_mask_sha256=digest.hexdigest())
    return counts


def _experiment(native, sdl, ttf, draw, stock, source, packed, corpus, bonus_cases):
    def raster(handle, text):
        return native.measured(ttf, draw, handle, text)

    candidate = _add_rules(source)
    d3_controls = sorted((set(corpus) | set(CONTROLS)) - set(SCALES))
    result = {"tested": True, "carrier": BONUS, "sizes": {}, "bonus_controls": {},
              "bonus_target_controls": list(BONUS_COMPRESSED), "bonus_normal_controls": list(BONUS_NORMAL)}
    for px in SIZES:
        with (native.font_handle(sdl, ttf, source, px) as before,
              native.font_handle(sdl, ttf, candidate, px) as after):
            targets = {}
            for title, scale in SCALES.items():
                a, b = (native.metrics(raster(handle, title)) for handle in (before, after))
                if b["width"] >= a["width"] or b["height"] != a["height"]:
                    raise ValueError(f"Invalid replacement raster for {title!r} at {px}px")
                row = {"scale": f"{scale}/22", "original": a, "selective": b}
                if px == 30:
                    row["fits_budget_150"] = b["width"] <= BUDGET_150
                targets[title] = row
            changed = [name for name in d3_controls if raster(before, name) != raster(after, name)]
            if changed:
                raise ValueError(f"D3 control rasters changed at {px}px: {changed!r}")
            result["sizes"][str(px)] = {"titles": targets, "d3_identical_controls": len(d3_controls)}
    for px in BONUS_SIZES:
        with (native.font_handle(sdl, ttf, stock, px) as original,
              native.font_handle(sdl, ttf, source, px) as before,
              native.font_handle(sdl, ttf, candidate, px) as after):
            controls = {}
            for name in (*BONUS_COMPRESSED, *BONUS_NORMAL):
                a, b, c = (raster(handle, name) for handle in (original, before, after))
                if b != c or (a != b) != (name in BONUS_COMPRESSED):
                    raise ValueError(f"Unexpected D2 control raster for {name!r} at {px}px")
                controls[name] = {"stock_width": len(a[0]), "d2_width": len(b[0]),
                                  "replacement_width": len(c[0]), "replacement_raster_identical": True}
            result["bonus_controls"][str(px)] = controls
    if bonus_cases is not None:
        result["bonus_replay"] = _bonus_replay(native, sdl, ttf, draw, source, candidate, bonus_cases)
    source_size, candidate_size = map(_deflate9_size, (source, candidate))
    result["bytes"] = {"source": len(source), "replacement": len(candidate),
                       "archive_member_deflate": packed, "source_deflate9": source_size,
                       "replacement_deflate9": candidate_size, "deflate9_delta": candidate_size - source_size}
    result["replacement_sha256"] = sha256(candidate).hexdigest()
    return result


def verify(game: Path, candidate_zip: Path, wheel: Path, names: list[str], *, bonus_cases=None) -> dict:
    """Verify four archived faces and test two D3 rules in a Bonus4 working copy."""
    corpus = _corpus(names)
    blobs, packed = _members(candidate_zip)
    stock = _checked((game / SOURCE).read_bytes(), SOURCE_SHA256, "stock bold serif")
    with wheel.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != WHEEL_SHA256:
            raise ValueError("Expected the project FontTools wheel")

    stage2 = str(Path(__file__).resolve().parents[1] / "stage2")
    path_before = sys.path[:]
    sys.path[:0] = [str(wheel.resolve()), stage2]
    try:
        import d1_context as native
        import fontTools

        if fontTools.__version__ != "4.69.1":
            raise ValueError("Expected FontTools 4.69.1")
        sdl, ttf = native.bind_game(game)
        if ttf.TTF_Init() != 0:
            raise RuntimeError("Could not initialize the game's SDL_ttf")
        try:
            draw = native.renderer(sdl, ttf)
            compared = _compare(native, sdl, ttf, draw, stock, blobs, corpus)
            if compared[BONUS]["changed_count"] == 0:
                trial = _experiment(native, sdl, ttf, draw, stock, blobs[BONUS], packed[BONUS], corpus, bonus_cases)
            else:
                trial = {"tested": False, "reason": "Bonus4 differs from the stock HQ roster"}
        finally:
            ttf.TTF_Quit()
    finally:
        sys.path[:] = path_before

    return {
        "candidate_zip_sha256": ARCHIVE_SHA256, "stock_sha256": SOURCE_SHA256,
        "roster_titles": len(names), "placeholder": PLACEHOLDER, "runs_per_size": len(corpus),
        "comparison": compared, "replacement_experiment": trial,
    }
