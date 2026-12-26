"""Build Alpha 2 from the pinned Alpha 1 controls, without editing the old fonts."""
from dataclasses import replace
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import d2_font as old
from d2_metrics import FIELDS as A1, Field, budget, pixels, reserve, side_text
from a2_identity import MODIFICATIONS
import a2_suffix

FIELDS = {
    "primary": replace(A1["primary"], family="UoC2D2Obj2"),
    "score": replace(A1["score"], family="UoC2D2Score2"),
    "bonus": replace(A1["bonus"], family="UoC2D2Bonus2"),
    "description": A1["description"],
}
SIDE = {"turn": Field("UoC2D2Turn2", "subtitle_font", 12),
        "time": Field("UoC2D2Time2", "objective_font_turns", 15, "Regular")}
ALL = FIELDS | SIDE
SLOT = {"primary": "turn", "score": "time"}


def rename(face, family, weight):
    # The source is a renamed control, never a font containing earlier GSUB rules.
    ps = family + "-" + weight
    full = family + " " + weight
    ids = {1: family, 3: ps+"-Alpha2", 4: full, 5: "Version 0.2", 6: ps,
           16: family, 18: full, 20: ps, 21: family, 25: ps}
    for rec in face["name"].names:
        if rec.nameID in ids:
            rec.string = ids[rec.nameID]
        elif rec.nameID == 10:
            value = rec.toUnicode()
            if not value.endswith(old.MODIFICATIONS):
                raise ValueError("Unexpected derivative notice")
            rec.string = value.removesuffix(old.MODIFICATIONS) + MODIFICATIONS
    cff = face["CFF "].cff
    top = cff.topDictIndex[0]
    previous = cff.fontNames[0]
    cff.fontNames[0] = ps
    top.FullName, top.FamilyName, top.version = full, family, "0.2"
    for fd in top.FDArray:
        fd.FontName = fd.FontName.replace(previous, ps, 1)
    face["head"].fontRevision = 0.2


def deadlines(originals, rows):
    result = {}
    for panel, slot in SLOT.items():
        field = SIDE[slot]
        source = originals[field.weight].read_bytes()
        control = old._control(source, A1["primary" if panel == "primary" else "description"].family)
        with old.serif._open(control) as face:
            labels = {r["suffix"] for r in rows if r["panel"] == panel and a2_suffix.TURN.fullmatch(r["suffix"])}
            a2_suffix.install(face, labels)
            rename(face, field.family, field.weight)
            result[field.family] = old.serif._save(face)
    return result


def other(raster, row, scale):
    panel = row["panel"]
    if panel not in SLOT:
        return 0
    slot = SLOT[panel]
    px = pixels(SIDE[slot].base, scale)
    return sum(raster.width(slot, px, row[k]) for k in ("suffix", "value"))


def gap(raster, row, scale, edition):
    p = row["panel"]
    style = {"original": FIELDS[p].weight, "a1": "old_"+p, "a2": p}[edition]
    side = other(raster, row, scale) if edition == "a2" else sum(side_text(raster, row, scale))
    return (budget(p, scale) - side
            - raster.width(style, pixels(FIELDS[p].base, scale), row["name"], row.get("strike", False)))


def select(raster, rows):
    chosen = {p: {} for p in FIELDS}
    for row in rows:
        panel, name = row["panel"], row["name"]
        side = other(raster, row, 150)
        room = budget(panel, 150) - side - reserve(panel, 150)
        field = FIELDS[panel]
        width = raster.width(field.weight, pixels(field.base, 150), name, row.get("strike", False))
        if width > room:
            group = chosen[panel]
            group[name] = min(group.get(name, room), room)
    return {p: dict(sorted(values.items())) for p, values in chosen.items()}


def plan(text, run, size):
    # Compress the outer whitespace of Chinese quotes before squeezing their
    # neighbours. Keep the Latin prefix of the longest mixed line at A1 size.
    nord = text.endswith("肃清党卫军第11“北欧”志愿装甲掷弹兵师")
    for i, (ch, glyph) in enumerate(zip(text, run, strict=True)):
        track = 25 if i+1 < len(run) else 0
        if text[i+1:i+2] == "“" or ch == "”":
            track = round(4.0 * size)
        x = size
        if nord:
            score = text.startswith("Destroy ")
            x = (54 if ch.isascii() else 58) if score else 68
            if text[i+1:i+2] == "“" or ch == "”":
                track = 270 if score else 310
        yield glyph, x, max(x, 74), track


def compile_titles(control, panel, sequences, sizes, padded):
    with old.serif._open(control) as face:
        if sizes:
            plans = {run: tuple(plan(text, run, sizes[text])) for text, run in sequences.items()}
            variants = old._append_outlines(face, {key for keys in plans.values() for key in keys})
            rules = {run: tuple(variants[k] for k in keys) for run, keys in plans.items()}
            space = (face.getBestCmap()[32],)
            for text in padded:
                run = sequences[text]
                rules[space + run] = space + rules[run]
            table = face["GSUB"].table
            count = len(table.LookupList.Lookup)
            liga = min(old.serif._feature_indexes(table, "liga"))
            old.roster._gsub(face, rules)
            order = [*range(liga), *range(count, len(table.LookupList.Lookup)), *range(liga, count)]
            table.LookupList.subset_lookups(order)
            table.FeatureList.subset_lookups(order)
        rename(face, FIELDS[panel].family, "Bold")
        return old.serif._save(face)


def titles(rt, source, panel, goals, padded):
    # The file-only paint API does not declare the SDL_RWops pointer bindings.
    sdl, ttf = old.native.bind_game(rt.p.GAME)
    control = old._control(source.read_bytes(), A1[panel].family)
    runs, nominal = old._inputs(control, goals)
    px = pixels(FIELDS[panel].base, 150)
    sizes = {}
    for text, limit in goals.items():
        width = nominal[text] - 400 * (text.count("“")+text.count("”"))
        space = 1000*limit/px + (len(text)-1)*25
        sizes[text] = min(100, int(100*space/width))
    for _ in range(8):
        blob = compile_titles(control, panel, runs, sizes, padded)
        actual = old._widths(sdl, ttf, blob, px, goals)
        bad = [name for name in goals if actual[name] > goals[name]]
        if not bad:
            return blob
        for name in bad:
            sizes[name] = min(sizes[name]-1, sizes[name]*goals[name]//actual[name])
            if sizes[name] < old.MIN_WIDTH:
                raise ValueError(f"Unacceptable compression for {name}")
    raise ValueError(f"Native width fit did not converge: {bad}")
