"""Reproduce the mixed fixed/variable geometry of the five shared Sheet views."""
import argparse
from contextlib import ExitStack
import json
from math import ceil
import os
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_context as ctx
import d1_isolation as iso
from d1_real import init_font_metrics

p = iso.probe
ARCHIVE = HERE / "d1-shared.json"


def png_dimensions(path):
    with path.open("rb") as file:
        header = file.read(24)
    iso.require(header[:16] == b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR", f"Unexpected PNG: {path.name}")
    return struct.unpack(">II", header[16:24])


def intersect(a, b):
    return round(max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
                 * max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1])), 2)


def mask_at(rows, x, y):
    # Keep only opaque-ish raster samples, excluding antialias fringes.
    return {(x + i, y + j) for j, row in enumerate(rows) for i, alpha in enumerate(row) if alpha >= 128}


def evidence(font, sdl, ttf):
    config_root = p.BASE / "config"
    surfaces = p.BASE / "assets/surfaces"
    configuration_paths = {name: config_root / f"ui/sheets/{name}.yml"
                           for name in ("common", "unit", "combat", "objective", "score")}
    configuration_paths["constants"] = config_root / "constants.yml"
    configuration_paths["windowlike"] = config_root / "ui/custom/windowlike_bg/sheet.yml"
    cfg = {name: p.yaml.safe_load(path.read_text("utf8")) for name, path in configuration_paths.items()}
    common, unit, combat = (cfg[name] for name in ("common", "unit", "combat"))
    objective, score = (cfg[name] for name in ("objective", "score"))
    asset_scale = cfg["constants"]["asset"]["scale"]
    iso.require(asset_scale == 2.0, "Unexpected source-asset scale")
    resources = {"unit_left": "unit/ger_inf_42/sheet_L", "combat_right": "unit/ger_inf_42/sheet_R",
                 "suppression_badge": "sheet/titlebar_sup_circle", "objective_primary": "sheet/obj_primary_campaign",
                 "future_campaign_marker": "sheet/future_cmp_games_1", "window_metal": cfg["windowlike"]["titlebar"]["background"],
                 "window_metal_line": cfg["windowlike"]["titlebar"]["separator"]}
    sizes = {name: {"relative_asset": resource + ".png", "source_pixels": png_dimensions(surfaces / (resource + ".png"))}
             for name, resource in resources.items()}
    scale_globals = {"ceil": ceil}
    scale_int = p.native("tools/draw.pyc", "scale_int", scale_globals)
    scale_tuple = p.native("tools/draw.pyc", "scale_tuple_int", scale_globals)
    align = p.native("tools/draw.pyc", "align_with_font", {"R": p.Rect})
    legend = iso.instructions("uoc2/common/sheets/legend_sheet.pyc", "_render_legend_sheet")
    legend_row_start = next(i for i, op in enumerate(legend)
                            if op.opname == "STORE_FAST" and op.argval == "sc_row_pos_top")
    legend_row_op = legend[legend_row_start - 3]
    iso.require(legend_row_op.opname == "LOAD_SMALL_INT", "Legend y now uses a different origin")
    get_properties, _provided = init_font_metrics(ttf)
    draw = ctx.renderer(sdl, ttf)
    cases = json.loads((HERE / "d1-layout.json").read_text("utf8"))["cases"]
    chosen = [case for case in cases if case["language"] == "chi" and case["native_sheet_scaling_enabled"]]
    iso.require(len(chosen) == 6, "Expected six width/scale cells")

    def position(handles, asset, text, anchor):
        handle = handles[asset]
        image = ctx.measured(ttf, draw, handle, text)
        size = (len(image[0]), len(image))
        rect = align(anchor, size, get_properties(handle), "midcenter")
        return mask_at(image, rect.x, rect.y), [rect.x, rect.y, rect.w, rect.h]

    rows = []
    for case in chosen:
        factor = case["effective_scale_percent"] / 100
        resize = factor / asset_scale

        def geom(value):
            return scale_int(value, factor)

        shadow, border = case["shadow"], case["border"]
        width, height = case["window_size"]
        inner = width - 2 * shadow - 2 * border
        origin = shadow + border
        waist = geom(unit["waist"])
        iso.require(inner == case["inner_width"] and inner - waist == case["title_anchor_after_shadow"][0], "Sheet anchor drift")

        left, top = shadow + waist, shadow + geom(unit["pos_steps"])
        divider_right = left + geom(common["width"]) - 2 * waist
        steps_row_right = left + inner - 2 * waist
        spec_w = geom(unit["spec_column_total_w"])
        child_origin = shadow + geom(unit["pos_specs"])
        first_value_w = geom(unit["value_w"][0])
        u_value_h = geom(unit["value_h"])
        u_value_y = geom(common["titlebar"]) + (geom(unit["pos_steps"]) - geom(common["titlebar"]) - u_value_h) // 2

        att_width, def_width = inner // 6, inner // 6
        titlebar_h = geom(common["titlebar"]) - border
        loss_h = titlebar_h - geom(combat["explosion_clip"])
        split_x = origin + inner // 2
        losses = (split_x, origin + loss_h // 2)
        x_sup, y_sup = scale_tuple(combat["losses_sup_pos"], factor)
        sup = (origin + x_sup, origin + y_sup)
        badge_box_size = scale_tuple((23, 23), factor)
        badge_hit = [origin + int(x_sup - badge_box_size[0] / 2),
                     origin + int(y_sup - badge_box_size[1] / 2), *badge_box_size]
        att_hit, def_hit = [split_x - att_width, origin, att_width, loss_h], [split_x, origin, def_width, loss_h]
        ex, ey = scale_tuple(combat["explosion_pos"], factor)
        badge_image_w, badge_image_h = (value * resize for value in sizes["suppression_badge"]["source_pixels"])
        badge_image = [sup[0] - badge_image_w / 2, sup[1] - badge_image_h / 2, badge_image_w, badge_image_h]
        collision = {}
        with ExitStack() as stack:
            handles = {asset: stack.enter_context(ctx.font_handle(sdl, ttf, font, geom(combat[asset]["font_size"])))
                       for asset in ("titlebar_font", "titlebar_sup_font")}
            for main, badge in (("0:1", "1"), ("1:1", "1"), ("2:2", "3"), ("2:3", "4"), ("2:10", "2")):
                left_ink, loss_box = position(handles, "titlebar_font", main, losses)
                right_ink, sup_box = position(handles, "titlebar_sup_font", badge, sup)
                bx, by, bw, bh = badge_image
                overlap_bounds = sum(bx <= x < bx + bw and by <= y < by + bh for x, y in left_ink)
                collision[f"{main} + {badge}"] = {"ratio_rect": loss_box, "suppressed_rect": sup_box,
                                                  "ratio_ink_pixels_in_badge_asset_bounds": overlap_bounds,
                                                  "shared_ink_pixels_alpha_ge_128": len(left_ink & right_ink)}

        objective_pad = geom(objective["side_padding"])
        objective_step = geom(objective["row_spacing_primary"])
        objective_y = geom(objective["row_pos_top"])
        objective_h = geom(objective["row_h"])
        score_pad = geom(score["side_padding"])
        score_w = inner - 2 * score_pad
        legend_half = int((score_w - 4 * factor) // 2)
        legend_y = geom(legend_row_op.arg)
        legend_spacing, legend_h = geom(score["row_spacing"]), geom(score["row_h"])
        legend_hit_y = shadow + legend_y + (legend_spacing - legend_h) // 2 * -1
        rows.append({"scale_percent": case["effective_scale_percent"], "extra_css_width": case["extra_width_css_px"],
                     "window": [width, height], "content_origin": origin, "inner_width": inner,
                     "unit": {"title_right": case["title_anchor_on_surface"][0],
                              "portrait_left": [0, 0], "portrait_draw_width": sizes["unit_left"]["source_pixels"][0] * resize,
                              "steps_divider_x1_y": [left, top], "steps_divider_x2": divider_right,
                              "steps_row_x2": steps_row_right, "row_end_minus_divider_end": steps_row_right - divider_right,
                              "first_values_draw_and_hit_rect": [left, shadow + u_value_y, first_value_w, u_value_h],
                              "first_single_specialist_draw_and_hit_rect": [left, child_origin + geom(17), spec_w, geom(unit["spec_column_h"])]},
                     "combat": {"portrait_left_x": 0,
                                "portrait_right_origin": width - sizes["combat_right"]["source_pixels"][0] * resize,
                                "fixed_explosion_center": [origin + ex, origin + ey], "ratio_anchor": list(losses),
                                "suppressed_anchor": list(sup), "ratio_to_suppressed_dx": sup[0] - losses[0],
                                "attack_loss_hit": att_hit, "defence_loss_hit": def_hit,
                                "suppression_hit": badge_hit, "suppression_asset_bounds": badge_image,
                                "suppression_center_in_attack_hit": att_hit[0] <= sup[0] < split_x,
                                "suppression_hit_overlaps_attack_area": intersect(badge_hit, att_hit),
                                "suppression_hit_overlaps_defence_area": intersect(badge_hit, def_hit),
                                "opaque_number_overlap": collision},
                     "objective": {"row_left": shadow + objective_pad, "row_width": inner - 2 * objective_pad,
                                   "primary_campaign_icon_draw_width": scale_int(sizes["objective_primary"]["source_pixels"][0], resize),
                                   "primary_highlight_and_hit_rect": [origin, shadow + objective_y - (objective_step - objective_h) // 2,
                                                                     inner, objective_step]},
                     "score": {"row_left": shadow + score_pad, "row_width": score_w,
                               "row_right": shadow + score_pad + score_w, "dummy_rect": [10, 10, 1, 1]},
                     "legend": {"row_width": score_w, "terrain_half_width": legend_half,
                                "terrain_draw_x": [shadow + score_pad, shadow + score_pad + legend_half],
                                "terrain_first_highlight_and_hit_rect": [origin + score_pad, legend_hit_y, legend_half, legend_spacing],
                                "terrain_second_highlight_and_hit_rect": [origin + score_pad + legend_half, legend_hit_y,
                                                                            legend_half, legend_spacing]},
                     "window_background": {"metal_clip_width": width - 2 * shadow,
                                           "metal_source_paint_width": sizes["window_metal"]["source_pixels"][0] * factor,
                                           "stripe_source_paint_width": sizes["window_metal_line"]["source_pixels"][0] * factor}})
    return {"build": 25892462, "layout_sha256": p.sha(HERE / "d1-layout.json"), "live_game": False,
            "geometry_source_sha256": {path.relative_to(p.GAME).as_posix(): p.sha(path)
                                       for path in configuration_paths.values()}, "assets": sizes, "cases": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    baseline, _manifest = iso.check_baseline()
    font = (p.FONT_DIR / "NotoSerifCJKsc-Bold.otf").read_bytes()
    with os.add_dll_directory(str(p.BIN)):
        sdl, ttf = ctx.bind_game(p.GAME)
        iso.require(ttf.TTF_Init() == 0, "SDL_ttf initialization failed")
        try:
            report = evidence(font, sdl, ttf)
        finally:
            ttf.TTF_Quit()
    iso.require(iso.check_baseline()[0] == baseline and not ARCHIVE.is_symlink(), "Baseline/output changed")
    raw = (json.dumps(report, indent=2) + "\n").encode("utf8")
    if args.record:
        ARCHIVE.write_bytes(raw)
    else:
        iso.require(raw == ARCHIVE.read_bytes(), "Shared Sheet evidence differs")
    print(ARCHIVE.name, p.sha(ARCHIVE))


if __name__ == "__main__":
    main()
