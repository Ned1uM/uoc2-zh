"""Score.side_padding also affects map legends. Replay stock rows and highlights.

The native presenter, groups, scaling, row positioning and text extents run
offline. Icon surfaces supply their PNG dimensions. No pointer events, GPU
drawing or game state are involved.
"""
from hashlib import sha256
from itertools import combinations, product
import json
from math import ceil
from pathlib import Path
import sys
from types import SimpleNamespace as NS

D2 = Path(__file__).resolve().parents[1]
for folder in (D2 / "a2", D2.parent / "stage2"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import a2_legend
from d1_paint import require
from d1_shared import png_dimensions
from d2_cases import locale_get
from d2_metrics import pixels


LEGEND = "uoc2/common/sheets/legend_sheet.pyc"
DRAW = "tools/draw.pyc"


def resources(p, paths):
    views = a2_legend._views(p.GAME)  # also pins the legend, score and terrain sources
    raw = p.yaml.safe_load((p.BASE / "config/terrain/terrain.yml").read_bytes())
    terrain = NS(terrain_types=raw["types"], special=NS(**raw["special"]))
    root = p.BASE / "assets/surfaces"
    icons = {}
    for pattern in ("icon/*legend*.png", "faction/*/legend*.png"):
        for image in root.glob(pattern):
            absolute = paths.join_abs(*image.relative_to(p.BASE).parts, package=None)
            require(Path(absolute) == image, f"Legend image override: {image.name}")
            icons[image.relative_to(root).with_suffix("").as_posix()] = png_dimensions(image)
    require(len(icons) == 68, "Unexpected number of stock legend images")
    return views, terrain, icons


def _presenter(rt, scratch, words, styles, scale, size, terrain, icons):
    p, rows, separators, images = rt.p, [], [], []
    common = NS(**styles["common"])
    common.separator_colors = NS(**common.separator_colors)
    shadow = pixels(common.shadow, scale)

    def surface(key):
        if key == "icon/legend_CLR":
            require(key not in icons, "Clear terrain now has a legend icon")
            return None  # Native fallback reserves a blank 20-unit slot.
        w, h = icons[key]
        return NS(name=key, get_width=lambda: w, get_height=lambda: h)

    def image(ctx, s, pos, factor, **kw):
        images.append((s.name, *ctx.user_to_device(*pos), s.get_width()*factor, s.get_height()*factor))

    def text(ctx, font, label, pos, *args, **kw):
        rows.append((label, *ctx.user_to_device(*pos), tuple(images)))
        images.clear()

    def terrain_import(name, *args):
        require(name == "tools.map.terrain_types", "Unexpected legend import")
        return NS(get_terrain_types=lambda: terrain)

    app = NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=2)),
             scratch=NS(surface=surface, text_extents_no_css=scratch.text_extents_no_css),
             locale=NS(get=lambda key, *args: locale_get(words, key, *args)))
    draw = dict(app=app, ceil=ceil, SimpleNamespace=NS, paint_surface=image, paint_text=text)
    draw["scale_int"] = p.native(DRAW, "scale_int", draw)
    render_row = p.native(DRAW, "Row.render", draw)

    class Row:
        __init__ = p.native(DRAW, "Row.__init__", draw, (1.0, "left", "center", False))
        add_text = p.native(DRAW, "Row.add_text", draw, (None, True, None))
        add_surface = p.native(DRAW, "Row.add_surface", draw, (None, True, None))
        add_spacing = p.native(DRAW, "Row.add_spacing", draw)

        def render(self):
            count = len(rows)
            render_row(self)
            require(len(rows) == count+1 and not images and self.ops[-1].op == "paint_text",
                    "Unexpected legend row structure")
            x, y = self.ctx.user_to_device(0, 0)
            label, tx, ty, art = rows.pop()
            relative = tuple((name, ix-x, iy-y, w, h) for name, ix, iy, w, h in art)
            rows.append((x-shadow, y-shadow, self.size[0], label, tx-x, ty-y, self.ops[-1].w, relative))

    def separator(ctx, width, *args):
        separators.append((*ctx.user_to_device(0, 0), width))

    env = dict(__builtins__=dict(__import__=terrain_import, dict=dict, zip=zip),
               app=app, cairo=rt.cairo, SHEET=common, SCORE=NS(**styles["score"]),
               UNIT_SHEET=NS(bevel=1), get_ui_scaling_conf=lambda: NS(enabled={"sheet"}),
               scale_int=draw["scale_int"], scale_tuple_int=p.native(DRAW, "scale_tuple_int", draw),
               painted_text_rect=lambda *a, **kw: NS(right=1), paint_text=lambda *a, **kw: None,
               separator_h=separator, Row=Row, R=lambda x, y, w, h: (x-shadow, y-shadow, w, h),
               SheetItemInfo=lambda rect, highlight: rect if highlight else None)
    defaults = (20, 8, True, "icon/legend", "id_hexside", "hexside")
    env["_group"] = p.native(LEGEND, "_group", env, defaults)
    render = p.native(LEGEND, "_render_legend_sheet", env)

    def trace(view, faction):
        rows.clear()
        separators.clear()
        render(size, view, NS(view_faction=faction, nonview_faction=faction))
        return list(rows), app.sheet_items, list(separators)

    return trace


def _check(trace, names, scale, pad, width, height):
    rows, hits, _ = trace
    border = pixels(1, scale)
    row_h, spacing = pixels(10, scale), pixels(20, scale)
    require(len(hits) == len(names) == len(rows), "Legend labels and highlights differ")
    for row, hit, name in zip(rows, hits.values(), names, strict=True):
        x, y, w, label, tx, ty, tw, art = row
        require(hit == (x+border, y-(spacing-row_h)//2, w, spacing),
                "Legend icon and highlight anchors diverged")
        require(name == label and tw > 0 and ty == row_h/2, "Unexpected legend text or center")
        require(pad <= x and x+w <= width-2*border-pad and tx+tw <= w,
                f"Legend text outside its row: {label}")
        require(border <= hit[1] and hit[1]+spacing <= height-border,
                "Legend highlight outside the frame")
        end = 0
        for _, ix, iy, iw, ih in art:
            require(end <= ix and ix+iw <= tx and border <= y+iy and y+iy+ih <= height-border,
                    f"Legend image outside its slot: {label}")
            end = ix+iw
    for (x, y, w, h), (u, v, a, b) in combinations(hits.values(), 2):
        require(x+w <= u or u+a <= x or y+h <= v or v+b <= y, "Overlapping legend highlights")
    return min((row[2]-row[4]-row[6], row[3]) for row in rows)


def verify_scale(rt, scratch, words, styles, scale, info, resources):
    views, terrain, icons = resources
    factions = tuple(styles["common"]["colors"])
    require(set(factions) == {"allies", "axis", "soviet", "neutral"}, "Unexpected legend factions")
    old = styles | {"score": styles["score"] | {"side_padding": 12}}
    replays = [_presenter(rt, scratch, words, config, scale, info["window"], terrain, icons)
               for config in (old, styles)]
    old_pad, pad = info["old_pad"], info["pad"]
    dx = pad-old_pad
    height = info["window"][1] - 2*pixels(styles["common"]["shadow"], scale)
    minima = [[], []]
    count, right_column = 0, 0
    for view, faction in product(views, factions):
        names = [words[k] for k in views[view]]
        pair = [replay(view, faction) for replay in replays]
        for trace, margin, gaps in zip(pair, (old_pad, pad), minima, strict=True):
            gaps.append(_check(trace, names, scale, margin, info["body_width"], height))
        (before, old_hits, old_lines), (after, hits, lines) = pair
        require(old_hits.keys() == hits.keys(), "Legend highlight targets changed")
        for i, (prev, now, key) in enumerate(zip(before, after, old_hits, strict=True)):
            twin = view == "terrain" and i < 12
            move = 0 if twin and i%2 else dx
            grow = -dx if twin else -2*dx
            x, y, width, *content = prev
            require(now == (x+move, y, width+grow, *content), f"Legend icon or label drift: {key}")
            x, y, width, h = old_hits[key]
            require(hits[key] == (x+move, y, width+grow, h), f"Legend hit area drift: {key}")
            count += 1
            right_column += int(move == 0)
        require(lines == [(x+dx, y, w-2*dx) for x, y, w in old_lines], "Legend separator drift")
    (old_free, _), (free, tight) = map(min, minima)
    return dict(views=len(views), factions=len(factions), layouts=len(views)*len(factions),
                checked_highlights=count, shifted_highlights=count-right_column,
                stationary_right_column=right_column, left_dx=dx, full_width_gain=-2*dx,
                half_width_gain=-dx, old_min_right_gap=old_free, min_right_gap=free, tightest=tight,
                stock_image_count=len(icons), icon_dimensions_sha256=sha256(
                    json.dumps(icons, sort_keys=True).encode()).hexdigest())
