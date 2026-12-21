"""Pixel-level overlap of locally read unit artwork and independently painted type.

Only counts, coordinates and fingerprints are recorded. No unit artwork is saved.
"""
from collections import Counter
import csv
from io import StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_paint as paint
from d1_paint import require

ROOTS = {"winter": "dlc4/data/campaigns/stalingrad.usc",
         "tunis": "base/data/campaigns/west.usc",
         "kasserine": "base/data/scenarios/kasserine_axis.usc"}
EXAMPLES = {
    13211: ("winter", 683), 12409: ("winter", 684), 14018: ("winter", 685),
    10798: ("kasserine", 4), 10379: ("tunis", 90), 10848: ("tunis", 86), 14796: ("tunis", 83),
}
STEPS = (0, 48, 80)
SCALES = (100, 150)
TIERS = ("control", "narrow", "extra")


def rows(data, width, height, stride, left, top, threshold):
    require(0 < threshold < 256 and 0 < width * 4 <= stride and height * stride == len(data),
            "Invalid alpha mask")
    out = {}
    for y in range(height):
        start = y * stride
        alpha = bytes(data[start+3:start+width*4:4])
        if any(alpha):
            pixels = {left+x for x, a in enumerate(alpha) if a >= threshold}
            if pixels:
                out[top+y] = pixels
    return out


def mask(canvas, threshold):
    surface, left, top = canvas
    surface.flush()
    return rows(surface.get_data(), surface.get_width(), surface.get_height(),
                surface.get_stride(), left, top, threshold)


def overlap(a, b):
    return sum(len(a[y].intersection(b[y])) for y in a.keys() & b.keys())


def right_gap(art, text):
    """Blank columns per scanline. Negative implies encroachment, not always contact."""
    return min((min(text[y])-max(art[y])-1 for y in art.keys() & text.keys()), default=None)


def bottom_gap(heading, subtitle):
    def transpose(lines):
        columns = {}
        for y, pixels in lines.items():
            for x in pixels:
                columns.setdefault(x, set()).add(y)
        return columns
    return right_gap(transpose(heading), transpose(subtitle))


def choose(gaps, required):
    """Return the first tier leaving the requested clearance at both scales."""
    return next((tier for tier, gap in gaps.items()
                 if all(x >= y for x, y in zip(gap, required, strict=True))), None)


def shift(lines, delta):
    return {y: {x+delta for x in pixels} for y, pixels in lines.items()}


def dimensions():
    records = json.loads((HERE / "d1-layout.json").read_text("utf8"))["cases"]
    selected = {(row["effective_scale_percent"], row["extra_width_css_px"]): row
                for row in records if row["language"] == "chi" and row["native_sheet_scaling_enabled"]}
    require(set(selected) == {(scale, extra) for scale in SCALES for extra in STEPS}, "Missing layout probe")
    return selected


def read_assets(rt, inputs, catalog):
    root, p = rt.p.GAME / "_packages", rt.p

    def read(f):
        catalog[f.relative_to(rt.p.GAME).as_posix()] = p.sha(f)
        return p.yaml.load(f.read_bytes(), Loader=p.yaml.CSafeLoader)

    defs = {k: {int(unit["id"]): unit for unit in read(root / ref / "units.yml")}
            for k, ref in ROOTS.items()}
    translations = p.yaml.load((p.INSTALLED / rt.iso.LANGUAGE_FILE).read_bytes(), Loader=p.yaml.CSafeLoader)
    asset_scale = read(p.BASE / "config/constants.yml")["asset"]["scale"]
    require(asset_scale == 2.0, "Base asset scale changed")
    records = {}
    for n, (key, uid) in EXAMPLES.items():
        unit = defs[key][uid]
        require(translations[unit["name_brief"]] == inputs.samples[n], f"Title does not match {n}")
        kind = unit["type"]
        descriptor = read(p.BASE / "data/entity_types/unit_types" / (kind + ".yml"))
        subtitle = translations[descriptor["name_brief"]]
        portrait = p.BASE / "assets/surfaces/unit" / kind / "sheet_L.png"
        catalog[portrait.relative_to(p.GAME).as_posix()] = p.sha(portrait)
        records[n] = dict(group=key, uid=uid, kind=kind, faction=descriptor["faction"], subtitle=subtitle)
    return records, asset_scale


def portrait_masks(rt, kind, layout, asset_scale, paths):
    """Reproduce paint_surface before the title's translation. Never export art."""
    cairo = rt.cairo
    path = rt.p.BASE / "assets/surfaces/unit" / kind / "sheet_L.png"
    from types import SimpleNamespace
    import logging
    import os

    app = SimpleNamespace(paths=paths)
    key = f"unit/{kind}/sheet_L"
    require(Path(paths.join_abs("assets", "surfaces", key+".png", package=None)) == path,
            "A different package supplies this portrait")
    # Restore _Paths.join_abs's keyword default lost when extracting a code object.
    paths.join_abs.__func__.__kwdefaults__ = {"package": None}
    paths.isfile = rt.p.native("uoc2/paths.pyc", "_Paths.isfile", {"os": os})
    surface = rt.p.native("engine/gl/scratch.pyc", "Scratch.surface",
                          {"app": app, "cairo": cairo, "logger": logging.getLogger(__name__)})
    # A new cache prevents aliasing another unit or an earlier test package.
    original = surface(SimpleNamespace(_surfaces={}), key, None)
    require(original is not None, "Missing unit surface")
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, *layout["window_size"])
    draw = rt.p.native("tools/draw.pyc", "paint_surface", {}, (1.0, False, None))
    draw(cairo.Context(image), original, (0, 0), layout["effective_scale_percent"]/100/asset_scale)
    origin = -layout["shadow"]
    return {threshold: mask((image, origin, origin), threshold) for threshold in (1, 128)}


def painted(render, unit, layout, text, record):
    scale = layout["effective_scale_percent"]
    anchor = layout["title_anchor_after_shadow"]
    tag = unit["unit_font"]
    title, painted_heading = render(tag, text, scale, anchor)
    plain, body = render(paint.without_shadow(tag), text, scale, anchor)
    require(title["rect"] == plain["rect"] and not title["missing"], "Invalid headline")
    subtitle_at = (anchor[0], int(unit["unit_type_h"] * scale / 100))
    color = unit["unit_type_colors"][record["faction"]]
    info, sub = render(unit["unit_type_font"], record["subtitle"], scale, subtitle_at, color)
    require(not info["missing"], "Missing subtitle glyph")
    _, sub_body = render(paint.without_shadow(unit["unit_type_font"]), record["subtitle"], scale,
                         subtitle_at, color)
    return dict(rect_width=title["rect"]["w"], drawn_width=title["painted_rect"][2],
                heading=mask(painted_heading, 1), body=mask(body, 1), strong=mask(body, 128),
                sub=mask(sub, 1), sub_body=mask(sub_body, 1), sub_strong=mask(sub_body, 128),
                prefixed=title["prefixed_space"])


def compare(art, layers, delta, left_bound):
    moved = {k: shift(layers[k], delta) for k in
             ("heading", "body", "strong", "sub", "sub_body", "sub_strong")}
    title = moved["heading"]
    gap = right_gap(art[1], title)
    require(gap is not None, "Artwork does not span any title lines")
    return dict(rect_width=layers["rect_width"], drawn_width=layers["drawn_width"],
                panel_left_margin=min(map(min, title.values())) - left_bound,
                right_gap=gap, strong_gap=right_gap(art[128], moved["strong"]),
                body_hits=overlap(art[1], moved["body"]), with_shadow_hits=overlap(art[1], title),
                strong_hits=overlap(art[128], moved["strong"]),
                subtitle_hits=overlap(title, moved["sub"]), subtitle_gap=bottom_gap(title, moved["sub"]),
                subtitle_body_hits=overlap(moved["body"], moved["sub_body"]),
                subtitle_core_hits=overlap(moved["strong"], moved["sub_strong"]),
                subtitle_art_hits=overlap(art[1], moved["sub"]))


def layout_evidence(rt, test, work):
    import d1_exact
    geometry = dimensions()
    catalog = {}
    records, asset_scale = read_assets(rt, test, catalog)
    baseline_paths, _ = paint.isolated(rt, work)
    masks = {(kind, scale): portrait_masks(rt, kind, geometry[scale, 0], asset_scale, baseline_paths)
             for kind in sorted({r["kind"] for r in records.values()}) for scale in SCALES}
    trials = [("noto", "base", None)]
    for family, faces in test.faces.items():
        mapping, _ = d1_exact.choose_from_csv(test.titles, family, "base")
        trials.extend((family, tier, faces[tier]) for tier in (*TIERS, "contextual"))
        trials.append((family, "panel", d1_exact.build_exact(faces["control"], mapping)))
    rows_out, observed = [], {}
    for family, tier, blob in trials:
        alias = "D1Gap"+family+tier if blob else None
        paths, unit = paint.isolated(rt, work, alias, blob)
        with paint.painter(rt, paths) as render:
            for scale in SCALES:
                initial = geometry[scale, 0]
                right = initial["title_anchor_after_shadow"][0]
                left_bound = right - test.archive[f"unit_{scale}"]["synthetic_safe_width"]
                for n, record in records.items():
                    art = masks[record["kind"], scale]
                    layers = painted(render, unit, initial, test.samples[n], record)
                    require(not layers["prefixed"], "Unexpected title prefix in seven examples")
                    for extra in STEPS:
                        layout = geometry[scale, extra]
                        delta = layout["title_anchor_after_shadow"][0] - right
                        metric = compare(art, layers, delta, left_bound)
                        observed[family, tier, n, scale, extra] = metric
                        rows_out.append(dict(n=n, family=family, tier=tier, scale=scale, plus=extra, **metric))
                        if extra and tier in ("base", "panel"):
                            check = painted(render, unit, layout, test.samples[n], record)
                            require(compare(art, check, 0, left_bound) == metric, "Translation mismatch")
    for relative, digest in catalog.items():
        require(rt.p.sha(rt.p.GAME / relative) == digest, "Asset changed during run")
    return records, catalog, observed, rows_out


def summarize(observed):
    counts = []
    assignments = []
    for extra in STEPS:
        for family, tiers in (("noto", ["base"]), ("upright", [*TIERS, "contextual", "panel"]),
                              ("smiley", [*TIERS, "contextual", "panel"])):
            for tier in tiers:
                summary = Counter()
                for n in EXAMPLES:
                    pair = [observed[family, tier, n, scale, extra] for scale in SCALES]
                    for metric in ("strong_hits", "body_hits", "with_shadow_hits", "subtitle_hits",
                                   "subtitle_body_hits", "subtitle_core_hits", "subtitle_art_hits"):
                        summary[metric] += any(item[metric] > 0 for item in pair)
                    for metric in ("right_gap", "panel_left_margin", "strong_gap"):
                        summary[metric+"_negative"] += any(item[metric] < 0 for item in pair)
                counts.append(dict(plus=extra, family=family, tier=tier, **summary))
            if family != "noto":
                for n in EXAMPLES:
                    gaps = {tier: tuple(observed[family, tier, n, scale, extra]["right_gap"]
                                        for scale in SCALES) for tier in TIERS}
                    assignments.append(dict(n=n, family=family, plus=extra, choices=gaps,
                                            first_clear=choose(gaps, (0, 0)), first_buffered=choose(gaps, (2, 3))))
    return counts, assignments


def outputs(sources):
    """Measure title, subtitle and artwork overlap, without writing any game files."""
    inputs = paint.install_context(sources)
    with paint.runtime() as rt, paint.scratch_space() as work:
        records, catalog, observed, results = layout_evidence(rt, inputs, work)
        counts, choices = summarize(observed)
        table = StringIO(newline="")
        csv_out = csv.DictWriter(table, fieldnames=list(results[0]), lineterminator="\n")
        csv_out.writeheader()
        csv_out.writerows(results)
        encoded = table.getvalue().encode()
        report = dict(build=25892462, live=False, coordinates="sheet inner origin after shadow",
                      thresholds=[1, 128], sources=catalog, cases=records, counts=counts, choices=choices,
                      layout_sha256=rt.p.sha(HERE / "d1-layout.json"),
                      csv_sha256=rt.native.sha(encoded), cairo_sha256=paint.CAIRO_SHA)
    return {"d1-clearance.csv": encoded,
            "d1-clearance.json": (json.dumps(report, ensure_ascii=False, indent=2)+"\n").encode()}


if __name__ == "__main__":
    paint.run_cli(outputs)
