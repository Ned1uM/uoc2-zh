"""Offline Sheet geometry probe. Native row origins and hit boxes, no mouse or game."""
from copy import deepcopy
from hashlib import sha256
import json
from math import ceil
from pathlib import Path
import sys
from types import SimpleNamespace as NS

D2 = Path(__file__).resolve().parents[1]
STAGE = D2.parent / "stage2"
sys.path[:0] = [str(p) for p in (D2, STAGE) if str(p) not in sys.path]

import d1_layout as layout
from d1_paint import require
from d1_shared import png_dimensions
from d2_cases import CODE_HASHES, GAME_CONFIG_SHA256, pinned
from d2_metrics import Raster


EVIDENCE = (
    ("d1-layout.json", "source_sha256", "4481aa28bc42a184021993f6f07b6a1f75fa2995c1f2de805841184cbc2b71b5"),
    ("d1-shared.json", "geometry_source_sha256", "af2c5a5ef85b4329ce48c3c7a7705fef0b5194ff09367459c812fe8454ad6847"),
)
PRESENTER = "uoc2/common/sheets/objective_sheet.pyc"
DRAW_SHA = "1bd5d4587f4a778d77d8f359ffa2c38ba1db4a4b9c5d5b69e0a38a66e4f8ecfe"


def _inputs(rt, paths):
    p = rt.p
    hashes = {"lib/tools/draw.pyc": DRAW_SHA, "lib/" + PRESENTER: CODE_HASHES["common/sheets/objective_sheet"],
              "_packages/base/config/game.yml": GAME_CONFIG_SHA256}
    for filename, field, fingerprint in EVIDENCE:
        hashes.update(json.loads(pinned(STAGE / filename, fingerprint))[field])
    for name, digest in hashes.items():
        require(p.sha(p.GAME / name) == digest, f"Geometry input changed: {name}")
        if name.startswith("_packages/base/"):
            key = name.removeprefix("_packages/base/")
            require(Path(paths.join_abs(*key.split("/"), package=None)) == p.BASE / key,
                    f"Unexpected resource override: {key}")
    require(not paths.join_abs("config", "ui", "css", "sheet_chi.css", package=None),
            "A language CSS override changes the shared Sheet")
    stock, mounted = {}, {}
    for name in ("common", "objective", "score"):
        files, mounted[name] = rt.iso.load_style(paths, name + ".yml")
        stock[name] = p.yaml.safe_load(files[0].read_bytes())
        expected = deepcopy(stock[name])
        if name == "objective":
            expected["side_padding"] = 8
        for key, value in mounted[name].items():
            if isinstance(value, dict) and "font_family" in value:
                expected[key]["font_family"] = value["font_family"]
        require(mounted[name] == expected, f"Unexpected geometry or typography in {name}")
    require(stock["objective"]["side_padding"] == stock["score"]["side_padding"] == 12,
            "Unexpected baseline padding")
    return hashes, stock, mounted


def _layout(p):
    css = (p.BASE / "config/ui/css/sheet.css").read_text("utf8")
    shared = (p.BASE / "config/ui/css/shared.css").read_text("utf8")
    sides = ["padding-" + s for s in ("top", "right", "bottom", "left")]
    window = dict.fromkeys(sides, layout.pixels(layout.rule(css, "window")["padding"]))
    window["flex-direction"] = layout.rule(shared, "window.titled")["flex-direction"]
    child = {k: layout.pixels(v) for k, v in layout.rule(css, "#content").items()}
    inner = layout.rule(shared, "window.titled > #content")["padding"].split()
    child.update(zip(sides, map(layout.pixels, inner), strict=True))
    return [[window], [child]]


def _presenter(rt, scale, common, objective):
    """Trace the pinned presenter's coordinates. Stub artwork, text and game state."""
    p = rt.p
    app = NS(settings=NS(ui=NS(scale=scale)), constants=NS(asset=NS(scale=2)),
             scratch=NS(surface=lambda key: key), locale=NS(get=lambda key, *args: key))
    common = NS(**common)
    common.separator_colors = NS(**common.separator_colors)
    events = []

    def log(ctx, key, xy=(0, 0), width=0):
        x, y = ctx.user_to_device(*xy)
        events.append((key, int(x), int(y), width))

    class Row:
        def __init__(self, ctx, size, factor, justify="left", **kw):
            self.ctx, self.x = ctx, size[0] if justify == "right" else 0
            log(ctx, "row", width=size[0])

        def add_spacing(self, dx):
            self.x += dx

        def add_surface(self, image, **kw):
            log(self.ctx, "image", (self.x, 0))

        def add_mask(self, mask, color, **kw):
            self.add_surface(mask)

        def add_text(self, font, text, **kw):
            log(self.ctx, text if not text.isdigit() else "award", (self.x, 0))

        def render(self):
            pass

    def text(ctx, font, string, pos, *args, **kw):
        log(ctx, string, pos)

    # Record the insertion position for a left-aligned run or the right edge
    # for a right-justified deadline. SDL width and raster checks run separately.
    scale_env = {"ceil": ceil}
    scale_env["scale_int"] = p.native("tools/draw.pyc", "scale_int", scale_env)
    g = dict(app=app, cairo=rt.cairo, SHEET=common, UNIT_SHEET=NS(bevel=1), OBJECTIVE=NS(**objective),
             get_ui_scaling_conf=lambda: NS(enabled={"sheet"}), scale_int=scale_env["scale_int"],
             scale_tuple_int=p.native("tools/draw.pyc", "scale_tuple_int", scale_env),
             painted_text_rect=lambda *a, **kw: NS(right=1), paint_text=text, Row=Row,
             separator_h=lambda ctx, width, *args: log(ctx, "separator", width=width),
             rounded_rect=lambda ctx, width, *args: log(ctx, "reward_rect", width=width),
             bonus_objective_text=lambda obj: "bonus", bonus_objective_sub_text=lambda obj: "description",
             SheetItemInfo=lambda rect, highlight: (rect, highlight), R=lambda *args: args)
    render = p.native(PRESENTER, "_render_objective_sheet", g)
    items = [NS(id=k, captured=k % 3 == 1, failed=k % 3 == 2, name_brief="primary",
                earned_prestige=lambda: 50, prestige_value_now=lambda: 50, take_by_turn=lambda: 5,
                reward=NS(type="token", token="A")) for k in range(8)]

    def trace(size, primary, bonus):
        events.clear()
        game = NS(locale=NS(scenario_name="title"), turn=1, get_primary_objectives=lambda _: items[:primary],
                  get_bonus_objectives=lambda _: items[primary:primary + bonus])
        render(size, game)
        return list(events), app.sheet_items

    return trace


def _rows(rt, scale, size, stock, mounted, shadow, border, pad, old_pad, rail, width):
    compare = [_presenter(rt, scale, styles["common"], styles["objective"]) for styles in (stock, mounted)]
    displacement = old_pad - pad
    hits = []
    for primary in range(9):
        for bonus in range(9 - primary):
            (before, old), (after, now) = [get(size, primary, bonus) for get in compare]
            require(old == now and len(now) == primary + bonus, "A row highlight or click box changed")
            boxes = sorted((rect for rect, highlighted in now.values() if highlighted), key=lambda r: r[1])
            require(len(boxes) == len(now), "Missing row highlight")
            for x, y, w, h in boxes:
                require(x == shadow + border and w == width and shadow <= y < y+h <= size[1]-shadow,
                        "Hit area outside the frame")
            require(all(a[1]+a[3] <= b[1] for a, b in zip(boxes, boxes[1:])), "Overlapping hit areas")
            hits.append(boxes)
            for (key, x, y, w), (key2, x2, y2, w2) in zip(before, after, strict=True):
                dx = 0 if key in ("title", "id_sheet_objectives") else (
                    displacement if key == "id_sheet_turn" else -displacement)
                dw = 2 * displacement if key in ("row", "separator") else 0
                require((key2, x2, y2, w2) == (key, x + dx, y, w + dw), f"Unexpected movement of {key}")
                left, right = shadow + pad, shadow + width - pad
                if key in ("primary", "bonus", "description"):
                    require(x2 == left + rail, "Wrong objective text anchor")
                if key in ("row", "separator"):
                    require((x2, x2 + w2) == (left, right), "Unexpected row edges")
                if key in ("image", "reward_rect", "id_sheet_bonus_objectives"):
                    require(x2 == left, "Wrong reward image or bonus label origin")
                if key == "award":
                    require(x2 == left + mounted["objective"]["prestige_align_primary"] * scale // 100,
                            "Wrong reward number origin")
                if key == "id_sheet_turn":
                    require(x2 == right, "Deadline edge differs")
    return dict(layouts=len(hits), unchanged_hit_rectangles=sum(map(len, hits)),
                hit_rectangles_sha256=sha256(json.dumps(hits).encode()).hexdigest())


def _icons(p):
    # Check the actual stock icon bounds, including the wider completion mask.
    images = {}
    for path in sorted((p.GAME / "_packages").glob("*/assets/surfaces/sheet/obj_*.png")):
        if "standalone" not in path.name:
            require(path.name not in images, "Duplicate stock reward graphic")
            images[path.name] = png_dimensions(path)
    require(len(images) == 41 and max(i[0] for i in images.values()) == 108, "Unexpected icon dimensions")
    return images


def verify(rt, paths):
    hashes, stock, mounted = _inputs(rt, paths)
    common, obj, score = [mounted[key] for key in ("common", "objective", "score")]
    make_layout, styles = layout.layout_functions(), _layout(rt.p)
    scale_int = rt.p.native("tools/draw.pyc", "scale_int", {"ceil": ceil})
    icons = _icons(rt.p)
    cfg = rt.p.yaml.safe_load((rt.p.BASE / "config/game.yml").read_bytes())
    awards = {0, *cfg["primary_prestige_table"], cfg["bonus_objective_prestige"],
              cfg["bonus_objective_prestige"] + cfg["prestige_objective_value"]}
    face = obj["objective_font"]["font_family"] + "-Bold.ttf"
    files = {"stock": rt.p.FONT_DIR / "NotoSerifCJKsc-Bold.otf", "active": Path(paths.font_dir_abs(face))}
    report = {}
    with Raster(rt, files) as raster:
        for scale in (100, 150, 200):
            def px(value):
                return scale_int(value, scale / 100)
            size, content, _ = layout.layout_case(make_layout, styles, scale)
            shadow, border = px(common["shadow"]), px(common["border"])
            width = size[0] - 2*(shadow + border)
            pad, old_pad = px(obj["side_padding"]), px(stock["objective"]["side_padding"])
            rail = px(obj["text_align_campaign"])
            require(width == content["width"] - 2*border, "Shared window geometry changed")
            rows = _rows(rt, scale, size, stock, mounted, shadow, border, pad, old_pad, rail, width)
            award_x = px(obj["prestige_align_primary"])
            require(award_x == px(obj["prestige_align_bonus"]), "Different reward number origins")
            font_px = px(obj["objective_font"]["font_size"])
            widths = []
            for value in sorted(awards):
                original = raster.stats("stock", font_px, str(value))
                require(original == raster.stats("active", font_px, str(value)), "Reward numeral changed")
                widths.append(original[0])
            image_right = ceil(max(w for w, _ in icons.values()) * scale / 200)
            require(award_x + max(widths) <= px(obj["bonus_rect_campaign_w"]) < rail
                    and image_right < rail and pad > border, "Reward rail or frame clearance lost")
            report[str(scale)] = dict(
                window=size, body_width=content["width"], old_pad=old_pad, pad=pad,
                row_x=[pad, width-pad], text_x=[pad+rail, width-pad],
                score_x=[px(score["side_padding"]), width-px(score["side_padding"])],
                old_budget=width-2*old_pad-rail, budget=width-2*pad-rail,
                clear_inside_frame=[pad-border, pad+border], min_icon_gap=rail-image_right,
                reward_number_x=pad+award_x, max_reward_width=max(widths), **rows)
    return dict(live_game_tested=False, source_sha256=hashes, stock_icon_count=len(icons),
                stock_icon_sizes_sha256=sha256(json.dumps(icons, sort_keys=True).encode()).hexdigest(),
                reward_samples=sorted(awards), x_origin="left edge of content, right exclusive",
                scales=report)
