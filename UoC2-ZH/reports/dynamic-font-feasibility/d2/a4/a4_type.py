"""D2 Alpha 4. Two new whole runs, four faces and unchanged character coverage."""
from dataclasses import replace

import a4_identity as identity
import a4_mount
import a4_nord
import a3_type as old
from d2_metrics import Raster, SCALES, pixels
from d1_paint import require

FIELDS = {panel: replace(f, family=a4_mount.D2[("score" if panel == "score" else "objective")+"."+f.style])
          for panel, f in old.FIELDS.items()}
SHARED = dict(old.SHARED, header="score")
TITLE = "普罗斯库罗夫-切尔诺夫策战役"
HEADER_SET = frozenset([TITLE])
SCORE_LIMIT = 284


def header_budget(scale):
    # Physical right edge of the sheet content, relative to title_pos.x.
    return pixels(250, scale)-pixels(1, scale)-pixels(22, scale)


def need_adjustment(raster, titles):
    """A trigger for the stock smaller size is not evidence that the text is clipped."""
    names = {item["name"] for item in titles}
    overflow = set()
    for scale in SCALES:
        for name in names:
            if raster.width("Bold", pixels(18, scale), name) > header_budget(scale):
                overflow.add(name)
    require(overflow == HEADER_SET, f"Recheck overflowing scenario names: {sorted(overflow)}")
    return overflow


def header_plan(text, run):
    """Preserve original cap height and baseline, including the dash."""
    if text != TITLE or len(text) != len(run):
        raise ValueError("Only the full, measured scenario name may use this rule")
    for i, (ch, glyph) in enumerate(zip(text, run, strict=True)):
        # A little tracking reduction plus a horizontal-only change. Preserve the dash.
        track = 0 if i+1 == len(run) or ch == "-" or text[i+1] == "-" else 16
        yield glyph, 100 if ch == "-" else 92, 100, track


def score_font(rt, file, names, padded):
    # The original compiler creates a private module and guarded whole-run substitutions.
    # Retain A3 choices for every other score string. The header is checked at its own
    # actual 25/18 pt styles after loading (this compiler's 22 px check is secondary).
    compiler = old._compiler("score", [])
    fallback = compiler.plan

    def plan(text, run, size):
        if text == TITLE:
            return header_plan(text, run)
        if text == a4_nord.SCORE:
            return a4_nord.plan(text, run, names[text])
        return fallback(text, run, size)

    compiler.FIELDS, compiler.plan, compiler.rename = FIELDS, plan, identity.rename
    require(TITLE not in names and a4_nord.SCORE in names, "Unexpected overlap of score and header rules")
    return compiler.titles(rt, file, "score", {**names, TITLE: 272}, padded)


def build(rt, files, rows, extra, titles):
    with Raster(rt, files) as raster:
        need_adjustment(raster, titles)
        selected = old.select(raster, rows + extra)
        require(selected["score"].get(a4_nord.SCORE) == 272, "Changed A3 value or title")
        selected["score"][a4_nord.SCORE] = SCORE_LIMIT
        padded = {p: sorted(s for s in selected[p] if any(
            raster.padded(f.weight, pixels(f.base, scale), s) for scale in SCALES))
                  for p, f in FIELDS.items()}
        require(not any(raster.padded("Bold", pixels(size, k), TITLE)
                        for k in SCALES for size in (18, 25)), "Recheck header left bearing")
    blobs = {}
    for panel, f in FIELDS.items():
        if panel == "score":
            content = score_font(rt, files["Bold"], selected[panel], padded[panel])
        else:
            with identity.d2_font.serif._open(files["old_"+panel].read_bytes()) as face:
                identity.rename(face, f.family, f.weight)
                content = identity.d2_font.serif._save(face)
        blobs[f.family] = content
        print(f.family, len(content), "bytes")
    return blobs, selected, padded
