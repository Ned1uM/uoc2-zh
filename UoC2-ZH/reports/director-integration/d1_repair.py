"""在内存试验五条部队整名规则，复用正式 D1 的变体和位置编译。"""

import argparse
from contextlib import ExitStack
from io import BytesIO
import json
from pathlib import Path
import sys

import d1_replay as replay


NUMBERS = (11299, 11369, 11841, 11916, 11983)
CHOICES = {11299: 21, 11369: 21, 11841: 19, 11916: 19, 11983: 21}
OFFSET = -319
WHEEL_SHA = "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a"


def derived_font(original, texts):
    import d1_a4_font as offsets
    import d1_serif_font as outlines
    import d1_serif_roster_font as roster
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(original), lazy=True, recalcBBoxes=False, recalcTimestamp=False) as face:
        cmap = face.getBestCmap()
        runs = {tuple(cmap[ord(ch)] for ch in text): size for text, size in texts.items()}
        specs = {(glyph, size, False) for run, size in runs.items() for glyph in run}
        _, aliases, _ = outlines._append_variants(face, specs, {})
        rules = {run: tuple(aliases[g, size, False] for g in run) for run, size in runs.items()}
        roster._gsub(face, rules)
        offsets._gpos(face, {target: OFFSET for target in rules.values()}, None)
        output = BytesIO()
        face.save(output)
        return output.getvalue(), len(specs)


def comparison(sources, unit, drawings):
    """按 150% 的实际像素尺寸合成标题区。仅最后两行添加假设徽章。"""
    original, patched = sources
    cell_w, body_h, label_h, gutter = 480, 155, 30, 9
    images = []
    names = ("正式译文和字体", "新译文与正式字体", "新译文与整名副本")
    for index, font in enumerate((original, original, patched)):
        with replay.runtime(font) as (rt, paths):
            cairo = rt.cairo
            panel = cairo.ImageSurface(cairo.FORMAT_ARGB32, cell_w, (body_h+label_h)*4 + label_h)
            context = cairo.Context(panel)
            context.set_source_rgb(.16, .18, .20)
            context.paint()
            layout = replay.menu.layouts(rt, active=unit)[150]
            label = replay.paint.without_shadow(unit["unit_type_font"]) | {"font_size": 13}
            draw = rt.p.native("tools/draw.pyc", "paint_surface", {}, (1., False, None))
            model = cairo.ImageSurface.create_from_png(str(rt.p.BASE / "assets/surfaces/unit/pol_mtn_39/sheet_L.png"))
            badge = cairo.ImageSurface.create_from_png(str(rt.p.BASE / "assets/surfaces/sheet/future_cmp_games_3.png"))
            with replay.paint.painter(rt, paths) as render:
                def overlay(data, x, y):
                    image, left, top = data
                    context.set_source_surface(image, x + left, y + top)
                    context.paint()

                _, surface = render(label, names[index], 100, (cell_w-7, 12), (.93, .95, .96))
                overlay(surface, 0, 0)
                for i, (number, text, subtitle) in enumerate(drawings[index]):
                    with_badge = i >= 2
                    y = label_h + i * (body_h + label_h)
                    prefix = f"#{number} " + ("假设叠加第3档徽章" if with_badge else "原版部队模型")
                    _, surface = render(label, prefix, 100, (cell_w-7, 12), (.85, .88, .91))
                    overlay(surface, 0, y)
                    top = y + label_h
                    context.save()
                    context.rectangle(0, top, cell_w, body_h)
                    context.clip()
                    context.set_source_rgb(.27, .29, .30)
                    context.paint()
                    context.translate(0, top)
                    draw(context, model, (0, 0), .75)
                    if with_badge:
                        draw(context, badge, (0, 0), .75)
                    context.restore()
                    offset = layout["shadow"]
                    anchor = tuple(layout["title_anchor_after_shadow"])
                    _, title = render(unit["unit_font"], text, 150, anchor)
                    overlay(title, offset, top + offset)
                    _, blue = render(unit["unit_type_font"], subtitle, 150,
                                     (anchor[0], unit["unit_type_h"]*150//100), unit["unit_type_colors"]["allies"])
                    overlay(blue, offset, top + offset)
            images.append(panel)
    image = cairo.ImageSurface(cairo.FORMAT_ARGB32, 3*cell_w + 2*gutter, images[0].get_height())
    context = cairo.Context(image)
    context.set_source_rgb(.1, .11, .13)
    context.paint()
    for index, panel in enumerate(images):
        context.set_source_surface(panel, (cell_w + gutter) * index, 0)
        context.paint()
    return image


def unchanged_titles(original, patched, texts, targets, game):
    from d1_context import bind_game, font_handle, renderer

    extra = {case for text in targets for case in ("X" + text, text + "X", " " + text)}
    control = sorted(texts | extra)
    sdl, ttf = bind_game(game)
    replay.paint.require(ttf.TTF_Init() == 0, "SDL_ttf 初始化失败")
    draw = renderer(sdl, ttf)
    try:
        for px in (22, 33, 44):
            with ExitStack() as stack:
                stable, trial = [stack.enter_context(font_handle(sdl, ttf, blob, px)) for blob in (original, patched)]
                for text in control:
                    same = draw(stable, text) == draw(trial, text)
                    replay.paint.require(same == (text not in targets), f"整名保护出现差异 {text!r} @ {px}px")
    finally:
        ttf.TTF_Quit()
    return dict(per_scale_titles=len(texts), per_scale_negative_variants=len(extra), changed_per_scale=len(targets))


def run(raw, wheel):
    replay.pinned(wheel, WHEEL_SHA)
    sys.path.insert(0, str(wheel.resolve()))
    old, new, font, unit, _, frozen, _, _ = replay.inputs(raw)
    numbers = {row["n"]: row["key"] for row in frozen.values()}
    targets = {new[numbers[n]]: CHOICES[n] for n in NUMBERS}
    patch, variants = derived_font(font, targets)

    with replay.runtime(patch) as (rt, paths):
        pairs, actual, _ = replay.pair_inventory(frozen, rt.p.GAME)
        cases, _ = replay.candidates(old, new, pairs, actual)
        candidates = [row for row in cases if row[4] in targets]
        # detect() 对同一个字体绘制旧词和新词，旧词仍由正式规则绘制。
        layouts = replay.menu.layouts(rt, active=unit)
        observed = replay.detect(rt, paths, unit, layouts, candidates, set(), 2)
        game = rt.p.GAME

    def row(dictionary):
        subtitle = dictionary[actual.definitions["pol_mtn_39"][1]["name_brief"]]
        names = [(n, dictionary[numbers[n]], subtitle) for n in (11841, 11916)]
        return names + names

    proof = {"dictionary_sha256": replay.digest(raw), "formal_font_sha256": replay.digest(font),
             "trial_font_sha256": replay.digest(patch), "title_sizes_over_22": targets, "y_placement": OFFSET,
             "private_glyphs_added": variants, "results": observed}
    texts = {version[key] for version in (old, new) for key in frozen}
    proof["title_raster_comparison"] = unchanged_titles(font, patch, texts, targets, game)
    image = comparison((font, patch), unit, (row(old), row(new), row(new)))
    output = BytesIO()
    image.write_to_png(output)
    png = output.getvalue()
    proof["comparison_png_sha256"] = replay.digest(png)
    return proof, png


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dictionary", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    result, png = run(args.dictionary.read_bytes(), args.wheel)
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    outputs = {"d1-repair.json": data, "d1-comparison.png": png}
    for name, expected in outputs.items():
        path = replay.HERE / name
        if args.record:
            path.write_bytes(expected)
        replay.paint.require(path.read_bytes() == expected, f"整名试验与已存证据有字节差异 {name}")
    for scale, details in result["results"].items():
        remaining = sum(bool(row["working"]["issues"]) for row in details["changed_and_findings"])
        print(f"{scale}% 内部画布：{details['measured_pairs']} 个配对，阈值失败 {remaining} 个")
