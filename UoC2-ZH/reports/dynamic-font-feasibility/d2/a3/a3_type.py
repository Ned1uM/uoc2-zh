"""Six sheet styles, four physical faces. Reuse the original Alpha 2 builder privately."""
from dataclasses import replace
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "a2"))
import a2_type as a2
import a2_suffix
import a3_identity
import a3_mount
import a3_nord
from a3_extremes import LOCKED
from d2_metrics import pixels, budget as original_budget, reserve, side_text, Raster, SCALES


FIELDS = {p: replace(f, family=a3_mount.D2[("score" if p == "score" else "objective") + "." + f.style])
          for p, f in a2.FIELDS.items()}
SHARED = {"turn": "primary", "time": "description"}
EDGE_SCORES = {"克拉斯诺格瓦尔杰伊斯克": 76, "英国皇家空军阿米里亚机场": 70}
# The six longest timed primary titles share four source advances. Fit
# those groups near 7.5 em. Check actual ink and advance at all three sizes.
PRIMARY = {264: (70, 20), 248: (75, 28), 240: (77, 22), 224: (82, 20)}


def budget(panel, scale):
    extra = 0 if panel == "score" else 2*(pixels(12, scale) - pixels(a3_mount.PADDING, scale))
    return original_budget(panel, scale) + extra


def margin(panel, name):
    if panel == "primary" and (panel, name) in LOCKED:
        return 4
    if panel == "score" and name in EDGE_SCORES:
        return 9
    if panel == "score" and name == a3_nord.TITLES[panel]:
        return 10
    return reserve(panel, 150)


def side(raster, row, scale, edition):
    panel = row["panel"]
    if edition == "original":
        return sum(side_text(raster, row, scale))
    if panel not in a2.SLOT:
        return 0
    slot = a2.SLOT[panel]
    style = ("old_" if edition == "a2" else "") + slot
    px = pixels(a2.SIDE[slot].base, scale)
    return sum(raster.width(style, px, row[k]) for k in ("suffix", "value"))


def gap(raster, row, scale, edition):
    panel = row["panel"]
    style = {"original": FIELDS[panel].weight, "a2": "old_"+panel, "a3": panel}[edition]
    room = (budget if edition == "a3" else original_budget)(panel, scale)
    return (room - side(raster, row, scale, edition) - raster.width(
        style, pixels(FIELDS[panel].base, scale), row["name"], row.get("strike", False)))


def select(raster, rows):
    """A2 deadline spacing remains authoritative and is checked again after mounting."""
    chosen = {p: {} for p in FIELDS}
    for r in rows:
        panel, name = r["panel"], r["name"]
        field = FIELDS[panel]
        # Preserve the tested two-line spacing for descriptions and the Latin
        # descenders in the one literal English title. Other titles reclaim room.
        keep = panel == "description" or (panel == "bonus" and name == "Rout Army Group North")
        area = original_budget(panel, 150) if keep else budget(panel, 150)
        limit = area - side(raster, r, 150, "a2") - margin(panel, name)
        original = raster.width(field.weight, pixels(field.base, 150), name, r.get("strike", False))
        if original > limit:
            chosen[panel][name] = min(chosen[panel].get(name, limit), limit)
    return {p: dict(sorted(names.items())) for p, names in chosen.items()}


def _labels(rows, panel):
    return sorted({row["suffix"] for row in rows if row["panel"] == panel
                   and a2_suffix.TURN.fullmatch(row["suffix"])})


def _compiler(panel, rows):
    # Avoid changing the global state of the two reproducible historical builders.
    spec = spec_from_file_location("_alpha3_fit", a2.__file__)
    engine = module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.FIELDS = FIELDS
    deadlines = _labels(rows, "primary") if panel == "primary" else []

    def plan(text, run, size):
        if text == a3_nord.TITLES.get(panel):
            return a3_nord.plan(text, run)
        if panel == "score" and text in EDGE_SCORES:
            size, tracking = EDGE_SCORES[text], 28
        elif panel == "primary" and (panel, text) in LOCKED:
            size, tracking = PRIMARY[LOCKED[panel, text][0]]
            from a3_edges import TRACKS
            if text in TRACKS:
                return ((glyph, size, max(74, size), delta)
                        for glyph, delta in zip(run, TRACKS[text], strict=True))
        else:
            return a2.plan(text, run, size)
        return ((glyph, size, max(74, size), tracking if i + 1 < len(run) else 0)
                for i, glyph in enumerate(run))

    def finish(face, family, weight):
        if deadlines:
            a2_suffix.install(face, deadlines)
        a3_identity.rename(face, family)

    engine.plan, engine.rename = plan, finish
    return engine


def build(rt, files, rows, extra):
    with Raster(rt, files) as raster:
        chosen = select(raster, rows + extra)
        padded = {p: sorted(s for s in chosen[p] if any(
            raster.padded(f.weight, pixels(f.base, k), s) for k in SCALES)) for p, f in FIELDS.items()}
    fonts = {}
    for p, f in FIELDS.items():
        if p == "description":
            # A2 retained the verified regular description face from A1.
            with a2.old.serif._open(files["old_description"].read_bytes()) as face:
                a2_suffix.install(face, _labels(rows, "score"))
                a3_identity.rename(face, f.family)
                blob = a2.old.serif._save(face)
        else:
            compiler = _compiler(p, rows)
            blob = compiler.titles(rt, files[f.weight], p, chosen[p], padded[p])
        fonts[f.family] = blob
        print(f.family, len(blob), "bytes,", len(chosen[p]), "whole inputs")
    return fonts, chosen, padded
