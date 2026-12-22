"""Offline geometry for the five D1 samples from Kasserine Axis, Build 25892462.

Canvas coordinates are physical pixels relative to the Sheet origin after its
shadow translation, as in d1_clearance. Right and bottom edges are exclusive.
No assets, masks or screenshots are written or included in check() results.
"""
from dataclasses import dataclass
from pathlib import Path

import d1_clearance as gap
import d1_paint as paint
from d1_paint import require
from d1_position import anchor_for


SAMPLES = {
    15007: (21, "拉姆克旅"),
    15830: (3, "德国非洲军战斗群"),
    11865: (22, "第21“舒特”装甲师"),
    11866: (1, "第21“斯滕霍夫”装甲师"),
    10798: (4, "第131“半人马”装甲师（缺编）"),
}


@dataclass
class Geometry:
    layouts: dict
    cases: dict
    _portraits: dict
    _subtitles: dict
    _markers: dict

    def check(self, n, scale, canvas, body_canvas):
        """Compare title ink at its caller-provided anchor with fixed scene layers.

        A null gap means no common scanlines (or columns for the subtitle).
        fits_without_model covers the frame, right anchor, subtitle and optional
        emblems. The caller checks glyph coverage, styling and readability.
        """
        layout = self.layouts[scale]
        layer = (self.cases[n]["type"], scale)
        art = self._portraits[layer]
        subtitle = self._subtitles[layer]
        title = gap.mask(canvas, 1)
        body = gap.mask(body_canvas, 1)
        strong = gap.mask(body_canvas, 128)
        require(title and body, "Missing visible D1 sample title")

        left = min(map(min, title.values()))
        right = max(map(max, title.values())) + 1
        top, bottom = min(title), max(title) + 1
        width, height = layout["window_size"]
        shadow, border = layout["shadow"], layout["border"]
        left_margin = left - border
        right_margin = width - 2 * shadow - border - right
        top_margin = top - border
        bottom_margin = height - 2 * shadow - border - bottom
        right_anchor_margin = layout["title_anchor_after_shadow"][0] - right

        subtitle_gap = gap.bottom_gap(title, subtitle)
        marker_gaps = (gap.right_gap(marker, title) for marker in self._markers[scale])
        marker_gap = min((value for value in marker_gaps if value is not None), default=None)
        model_gap = gap.right_gap(art[1], title)
        body_hits = gap.overlap(art[1], body)
        body_pixels = sum(map(len, body.values()))
        fits_without_model = all(
            value is None or value >= 0
            for value in (left_margin, right_margin, top_margin, bottom_margin,
                          right_anchor_margin, subtitle_gap, marker_gap)
        )
        return dict(
            ink_bounds=[left, top, right, bottom],
            left_margin=left_margin, right_margin=right_margin,
            top_margin=top_margin, bottom_margin=bottom_margin,
            right_anchor_margin=right_anchor_margin,
            subtitle_gap=subtitle_gap, subtitle_hits=gap.overlap(title, subtitle),
            marker_gap=marker_gap,
            marker_hits=max(gap.overlap(marker, title) for marker in self._markers[scale]),
            model_gap=model_gap, model_intrusion_px=max(0, -(model_gap or 0)),
            model_with_shadow_hits=gap.overlap(art[1], title),
            model_body_hits=body_hits, model_strong_hits=gap.overlap(art[128], strong),
            body_pixels=body_pixels, strong_pixels=sum(map(len, strong.values())),
            model_body_hit_fraction=body_hits / body_pixels,
            fits_without_model=fits_without_model,
        )


def _scene_cases(rt, paths):
    p = rt.p
    scenario = p.BASE / "data/scenarios/kasserine_axis.usc"

    def read(path):
        return p.yaml.load(path.read_bytes(), Loader=p.yaml.CSafeLoader)

    definitions = {row["id"]: row for row in read(scenario / "units.yml")}
    deployed = {row["id"]: row for row in read(scenario / "scenarios/kasserine_axis/units.yml")}
    language = Path(paths.join_abs(*rt.iso.LANGUAGE_FILE.split("/"), package=None))
    translations = read(language)
    cases = {}
    for n, (unit_id, text) in SAMPLES.items():
        definition, initial = definitions[unit_id], deployed[unit_id]
        kind, name_key = definition["type"], definition["name_brief"]
        require(initial.get("type") in (None, kind) and initial.get("name_brief") in (None, name_key)
                and translations[name_key] == text, f"Kasserine sample changed at {n}")
        unit_type = read(p.BASE / "data/entity_types/unit_types" / f"{kind}.yml")
        cases[n] = dict(unit_id=unit_id, type=kind, subtitle=translations[unit_type["name_brief"]],
                        faction=unit_type["faction"], title=text)
    asset_scale = read(p.BASE / "config/constants.yml")["asset"]["scale"]
    require(asset_scale == 2.0, "Base asset scale changed")
    return cases, asset_scale


def _marker_masks(rt, paths, layout, asset_scale):
    """Measure all three optional campaign emblems as a conservative comparison."""
    cairo = rt.cairo
    draw = rt.p.native("tools/draw.pyc", "paint_surface", {}, (1.0, False, None))
    origin = -layout["shadow"]
    factor = layout["effective_scale_percent"] / 100 / asset_scale
    masks = []
    for index in (1, 2, 3):
        name = f"sheet/future_cmp_games_{index}.png"
        path = Path(paths.join_abs("assets", "surfaces", name, package=None))
        require(path == rt.p.BASE / "assets/surfaces" / name, "Unexpected campaign emblem path")
        source = cairo.ImageSurface.create_from_png(str(path))
        target = cairo.ImageSurface(cairo.FORMAT_ARGB32, *layout["window_size"])
        draw(cairo.Context(target), source, (0, 0), factor)
        masks.append(gap.mask((target, origin, origin), 1))
    return masks


def collect(rt, paths, unit):
    """Read scene definitions and cache model, subtitle and emblem masks."""
    geometry = gap.dimensions()
    layouts = {scale: geometry[scale, 0] for scale in gap.SCALES}
    cases, asset_scale = _scene_cases(rt, paths)
    portraits, subtitles, markers = {}, {}, {}
    by_type = {case["type"]: case for case in cases.values()}
    with paint.painter(rt, paths) as render:
        for scale, layout in layouts.items():
            markers[scale] = _marker_masks(rt, paths, layout, asset_scale)
            anchor = (layout["title_anchor_after_shadow"][0], anchor_for(unit["unit_type_h"], scale))
            for kind, case in by_type.items():
                portraits[kind, scale] = gap.portrait_masks(rt, kind, layout, asset_scale, paths)
                color = unit["unit_type_colors"][case["faction"]]
                data, canvas = render(unit["unit_type_font"], case["subtitle"], scale, anchor, color)
                require(not data["missing"], f"Missing subtitle glyph at {kind}")
                subtitles[kind, scale] = gap.mask(canvas, 1)
    return Geometry(layouts, cases, portraits, subtitles, markers)
