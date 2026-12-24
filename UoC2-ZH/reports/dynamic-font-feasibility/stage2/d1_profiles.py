"""Measure real title clearances across the explicit and conditional D1 rosters.

Profiles contain only scanline limits and remain in memory. No game art is saved.
"""
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_clearance as gap
import d1_paint as paint
import d1_position as pos
from d1_paint import require


@dataclass
class Heading:
    left: dict[int, int]
    bottom: dict[int, int]


@dataclass
class Obstacle:
    right: dict[int, int]
    top: dict[int, int]


def combine(obstacles):
    """Merge all appearances of a title. Governing types may differ by axis."""
    right, top = {}, {}
    for item in obstacles:
        for y, x in item.right.items():
            right[y] = max(right.get(y, x), x)
        for x, y in item.top.items():
            top[x] = min(top.get(x, y), y)
    return Obstacle(right, top)


def distances(art, name, dy, border):
    """Same-row art gap, top gap and same-column subtitle gap, all in pixels."""
    right = min((x-art.right[y+dy]-1 for y, x in name.left.items() if y+dy in art.right), default=999)
    top = min(name.left)+dy-border
    bottom = min((art.top[x]-y-dy-1 for x, y in name.bottom.items() if x in art.top), default=999)
    return right, top, bottom


def profile(canvas, subtitle=False):
    """Extract nonzero row-left and column-bottom (or subtitle top) coordinates."""
    target, left, top = canvas
    target.flush()
    w, h = target.get_width(), target.get_height()
    stride = target.get_stride() // 4
    alpha = bytes(target.get_data())[3::4]
    require(len(alpha) == h*stride and stride >= w, "Unexpected ARGB32 buffer")
    columns, lines = {}, {}
    active = [y for y in range(h) if alpha[y*stride:y*stride+w].count(0) < w]
    require(active, "Empty title surface")
    start, stop = min(active), max(active)+1
    for y in active:
        line = alpha[y*stride:y*stride+w]
        lines[top+y] = left+w-len(line.lstrip(b"\0"))
    for x in range(min(lines.values())-left, w):
        column = alpha[start*stride+x:stop*stride:stride]
        if column.count(0) == len(column):
            continue
        edge = stop-len(column.lstrip(b"\0")) if subtitle else start+len(column.rstrip(b"\0"))-1
        columns[x+left] = top+edge
    return columns if subtitle else Heading(lines, columns)


def marker_edges(rt, paths, layout, asset_scale, catalog):
    """Conservative envelope for the three optional future-campaign emblems."""
    cairo = rt.cairo
    draw = rt.p.native("tools/draw.pyc", "paint_surface", {}, (1., False, None))
    scale = layout["effective_scale_percent"]/100
    shift = -layout["shadow"]
    right = {}
    for idx in (1, 2, 3):
        name = f"sheet/future_cmp_games_{idx}.png"
        path = Path(paths.join_abs("assets", "surfaces", name, package=None))
        catalog[path.relative_to(rt.p.GAME).as_posix()] = rt.p.sha(path)
        source = cairo.ImageSurface.create_from_png(str(path))
        target = cairo.ImageSurface(cairo.FORMAT_ARGB32, *layout["window_size"])
        draw(cairo.Context(target), source, (0, 0), scale/asset_scale)
        for y, xs in gap.mask((target, shift, shift), 1).items():
            right[y] = max(max(xs), right.get(y, -1000))
    return right


def read_roster():
    import d1_roster as roster
    direct, conditional = roster.load_pairs(), roster.load_segment_pairs()
    require(not (set(conditional) - set(direct)), "Unknown conditional title")
    require(all(not direct[k].intersection(v) for k, v in conditional.items()), "Duplicate upgrade pair")
    return direct, conditional, roster.load_type_resources()


def load_all(rt, work, sources, build_fonts=True, strong_masks=None, layouts=None):
    """Derive per-type profiles, with an independent path resolution check."""
    import d1_population as pop
    pairs, conditional, resources = read_roster()
    titles, stats = pop.population()
    title_by_id = {t.n: t.text for t in titles}
    require(set(pairs) == set(title_by_id), "Title roster mismatch")
    aliases = {n: t.n for t in titles for n in t.ids}
    paths, unit = paint.isolated(rt, work)
    if layouts is None:
        layouts = {scale: gap.dimensions()[scale, 0] for scale in gap.SCALES}
    catalog = {}
    conf = rt.p.BASE / "config/constants.yml"
    catalog[conf.relative_to(rt.p.GAME).as_posix()] = rt.p.sha(conf)
    asset_scale = rt.p.yaml.safe_load(conf.read_bytes())["asset"]["scale"]
    translations = rt.p.yaml.load((rt.p.INSTALLED / rt.iso.LANGUAGE_FILE).read_bytes(),
                                  Loader=rt.p.yaml.CSafeLoader)
    portraits, cache, markers, areas = {}, {}, {}, {}
    with paint.painter(rt, paths) as render:
        for kind, files in sorted(resources.items()):
            require(len(files["portraits"]["L"]) == len(files["definitions"]) == 1, "Ambiguous asset")
            image, definition = files["portraits"]["L"][0], files["definitions"][0]
            require(image == f"base/assets/surfaces/unit/{kind}/sheet_L.png", "Non-base artwork")
            digest = None
            for filename in (image, definition["source"]):
                path = rt.p.GAME / "_packages" / filename
                catalog[path.relative_to(rt.p.GAME).as_posix()] = rt.p.sha(path)
                if filename == image:
                    digest = rt.p.sha(path)
            desc = rt.p.yaml.load(path.read_bytes(), Loader=rt.p.yaml.CSafeLoader)
            subtitle = translations[desc["name_brief"]]
            require(subtitle == definition["zh_subtitle"], "Stale subtitle")
            color = unit["unit_type_colors"][desc["faction"]]
            for scale, layout in layouts.items():
                if (digest, scale) not in cache:
                    masks = gap.portrait_masks(rt, kind, layout, asset_scale, paths)
                    # The denominator includes the part of a model left of the panel edge.
                    areas[digest, scale] = sum(map(len, masks[128].values()))
                    cache[digest, scale] = {y: max(xs) for y, xs in masks[1].items()}
                    if strong_masks is not None:
                        strong_masks[digest, scale] = {
                            y: sum(1 << x for x in xs if x >= 0) for y, xs in masks[128].items()
                        }
                if strong_masks is not None:
                    strong_masks[kind, scale] = strong_masks[digest, scale]
                areas[kind, scale] = areas[digest, scale]
                at = (layout["title_anchor_after_shadow"][0], pos.anchor_for(unit["unit_type_h"], scale))
                data, sub = render(unit["unit_type_font"], subtitle, scale, at, color)
                require(not data["missing"], "Missing subtitle glyph")
                portraits[kind, scale] = Obstacle(cache[digest, scale], profile(sub, True))
        for scale, layout in layouts.items():
            markers[scale] = marker_edges(rt, paths, layout, asset_scale, catalog)

    @lru_cache(maxsize=None)
    def by_types(types, scale, marker=False):
        profiles = [portraits[t, scale] for t in types]
        if marker:
            profiles.append(Obstacle(markers[scale], {}))
        return combine(profiles)

    chars = set("".join(title_by_id.values()))
    faces = pop.build_population_faces(sources, chars) if build_fonts else None
    from types import SimpleNamespace
    return SimpleNamespace(direct=pairs, conditional=conditional, resources=resources, titles=title_by_id,
                           aliases=aliases, unit=unit, portraits=portraits, markers=markers, faces=faces,
                           layouts=layouts, get=by_types, catalog=catalog, stats=stats,
                           distinct_images=len(cache)//len(layouts), areas=areas)


def check_assets(rt, inputs):
    require(all(rt.p.sha(rt.p.GAME / f) == sig for f, sig in inputs.catalog.items()), "Asset changed")


# A single physical font per run. Try a full-size outline before scaling it.
ORDER = ("control", "narrow", "extra", "extratight", "extra20", "extra20tight",
         "extra18", "extra18tight")
ANCHOR = 18


def fits(pair):
    return pos.acceptable(pair)


def worst(pairs):
    """Per-axis minima preserve the conjunction of all pairwise checks."""
    if not pairs:
        raise ValueError("No title/type combinations")
    return tuple(tuple(min(row[i][k] for row in pairs) for k in range(3)) for i in range(2))


def types_for(inputs, n):
    return tuple(sorted(inputs.direct[n] | inputs.conditional.get(n, set())))


def measure(render, inputs, n, style, y=ANCHOR):
    data = []
    for scale in gap.SCALES:
        layout = inputs.layouts[scale]
        right = layout["title_anchor_after_shadow"][0]
        at = (right, pos.anchor_for(y, scale))
        rec, canvas = render(style, inputs.titles[n], scale, at)
        require(not rec["missing"] and rec["px"] == layout["title_font_size_px"],
                f"Unexpected title font at {n}")
        require(rec["ink"]["bounds"][2] <= right, f"Right-edge overflow at {n}")
        data.append((rec, profile(canvas)))
    return data


def margins_for(inputs, data, types, marker=True):
    return tuple(distances(inputs.get(types, scale, marker), shape, 0, inputs.layouts[scale]["border"])
                 for scale, (_, shape) in zip(gap.SCALES, data, strict=True))


def signature(data):
    return tuple((rec["painted_rect"][2], rec["ink"]["sha256"]) for rec, _ in data)


def select(rt, work, inputs, base):
    """Stop per title on its first feasible tier. Never count a fallback as a fit."""
    import d1_spacing as sp
    trials, pending = {}, set(inputs.titles)
    for i, tier in enumerate(ORDER):
        targets = sorted(n for n in pending if not tier.endswith("tight") or
                         set(inputs.titles[n]).intersection(sp.PUNCTUATION))
        if not targets:
            continue
        mapping = {inputs.titles[n]: tier for n in targets} if i else {}
        blob = sp.build_from_spaced(base, mapping)
        paths, unit = paint.isolated(rt, work, "D1Probe"+str(i), blob)
        with paint.painter(rt, paths) as render:
            for n in targets:
                data = measure(render, inputs, n, unit["unit_font"])
                limits = margins_for(inputs, data, types_for(inputs, n))
                prefix = any(rec["prefixed_space"] for rec, _ in data)
                if i and prefix:
                    raise RuntimeError("Unexpected automatic leading space on a selected title")
                # For overflow diagnostics keep the tier with the greatest worst
                # clearance relative to the requested 2/3 px margin.
                score = min(min(row)-bound for row, bound in zip(limits, pos.MARGIN))
                if n not in trials or score > trials[n][0]:
                    trials[n] = score, tier, limits, signature(data)
                if fits(limits) or prefix:
                    pending.remove(n)
        print(tier, len(targets), "remaining", len(pending), flush=True)
    return trials


def verify(rt, work, inputs, base, trials):
    """Repaint the mixed font through the installed-code path on a temporary package tree."""
    import d1_spacing as sp
    mapping = {inputs.titles[n]: trial[1] for n, trial in trials.items() if trial[1] != "control"}
    blob = sp.build_from_spaced(base, mapping)
    alias = "D1ProfileFinal"
    paths, reference = paint.isolated(rt, work, alias, blob)
    patch = work / "mods" / alias / rt.iso.PATCH
    require(patch.resolve() == patch and patch.is_file(), "Unexpected trial patch")
    patch.write_text(f"unit_font:\n  font_family: {alias}\nunit_h: {ANCHOR}\n", encoding="utf8")
    _, unit = rt.iso.load_style(paths, "unit.yml")
    require(unit == {**reference, "unit_h": ANCHOR}, "Non-title controls changed")
    counts, tiers = Counter(), Counter()
    failures, choices, checkpoints = [], [], []
    checksum = hashlib.sha256()
    key_ids = {inputs.aliases[n]: n for n in gap.EXAMPLES}
    with paint.painter(rt, paths) as render:
        for n in sorted(inputs.titles):
            _, tier, predicted, reference_pixels = trials[n]
            data = measure(render, inputs, n, unit["unit_font"], unit["unit_h"])
            sig = signature(data)
            checksum.update(f"{n} {sig}\n".encode())
            require(sig == reference_pixels, f"Mixed rules changed the selected raster at {n}")
            prefix = any(rec["prefixed_space"] for rec, _ in data)
            require(not prefix or tier == "control", "Automatic prefix changed a title")
            counts["automatic_prefix"] += prefix
            tiers[tier] += 1
            individual = []
            for kind in types_for(inputs, n):
                group = "direct" if kind in inputs.direct[n] else "segment"
                pair = margins_for(inputs, data, (kind,))
                individual.append(pair)
                counts[group+"_pairs"] += 1
                counts[group+"_pass"] += fits(pair)
                counts[group+"_clear"] += all(min(row) >= 0 for row in pair)
                row = [n, kind, group, tier, *pair[0], *pair[1]]
                if not fits(pair):
                    failures.append(row)
                if n in key_ids:
                    checkpoints.append([key_ids[n], *row])
            result = worst(individual)
            require(result == predicted, f"Union mismatch at {n}")
            direct = margins_for(inputs, data, tuple(sorted(inputs.direct[n])))
            unmarked = margins_for(inputs, data, types_for(inputs, n), False)
            counts["titles_direct_pass"] += fits(direct)
            counts["titles_pass"] += fits(result)
            counts["titles_without_marker_pass"] += fits(unmarked)
            counts["titles_multitype"] += len(types_for(inputs, n)) > 1
            counts["titles_changed"] += tier != "control"
            counts["titles_tight"] += tier.endswith("tight")
            counts["titles_clear"] += all(min(row) >= 0 for row in result)
            counts["titles_prefix_fail"] += prefix and not fits(result)
            if tier != "control" or not fits(result) or n in key_ids:
                choices.append([n, tier, sig[0][0], sig[1][0], *result[0], *result[1]])
    _, restored = paint.isolated(rt, work)
    require(restored == inputs.unit, "Trial withdrawal did not restore baseline")
    summary = dict(build=25892462, live=False, font="smiley", anchor=ANCHOR, order=ORDER,
                   scales=gap.SCALES, margins=pos.MARGIN, titles=len(inputs.titles),
                   portrait_files=len(inputs.resources), distinct_images=inputs.distinct_images,
                   counts=dict(counts), tiers=dict(tiers), mixed_font_sha256=rt.native.sha(blob),
                   mixed_raster_sha256=checksum.hexdigest(), restored=True,
                   assets_sha256=rt.iso.digest(inputs.catalog), roster_sha256=rt.p.sha(HERE/"d1-roster.json"))
    print(dict(counts), flush=True)
    return summary, choices, failures, checkpoints


def outputs(sources):
    """Evaluate all known unit-name and unit-type pairs at both target scales."""
    import csv
    from io import StringIO
    import d1_spacing as sp

    def table(header, body):
        buffer = StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(body)
        return buffer.getvalue().encode()

    with paint.runtime() as rt, paint.scratch_space() as work:
        inputs = load_all(rt, work, sources)
        base = sp.add_spacing_glyphs(sp.optical.add_optical_glyphs(inputs.faces["smiley"]["control"]))
        trials = select(rt, work, inputs, base)
        report, choices, failures, key = verify(rt, work, inputs, base, trials)
        check_assets(rt, inputs)
    distances_header = [f"{key}_{scale}" for scale in gap.SCALES for key in ("portrait", "top", "subtitle")]
    detailed = ["n", "type", "group", "tier", *distances_header]
    files = {
        "d1-profiles-selected.csv": table(["n", "tier", "width_22", "width_33", *distances_header], choices),
        "d1-profiles-failed.csv": table(detailed, failures),
        "d1-profiles-seven.csv": table(["historical_n", *detailed], key),
    }
    report["csv_sha256"] = {key: hashlib.sha256(data).hexdigest() for key, data in files.items()}
    files["d1-profiles.json"] = (json.dumps(report, indent=2)+"\n").encode()
    return files


if __name__ == "__main__":
    paint.run_cli(outputs)
