"""Exercise the title text paint path in an isolated, opt-in Chinese context.

The transparent canvas is an offline test surface, not the game's layout.
Coordinates are physical pixels with half-open right/bottom edges.
"""
import argparse
from contextlib import contextmanager
import ctypes as ct
from dataclasses import asdict
import hashlib
import importlib.util
from io import BytesIO
import json
import logging
import os
from pathlib import Path
import shutil
import sys
from types import SimpleNamespace
from unittest.mock import patch
import uuid

HERE = Path(__file__).resolve().parent
CAIRO_SHA = "3674d242044891315d6c52d00e77cebf993bb5929793c301adbbe43508039c57"


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def ink_metrics(data, width, height, stride, origin):
    """Scan premultiplied BGRA, counting every nontransparent pixel."""
    require(width > 0 and height > 0 and stride >= width * 4 and len(data) == height * stride,
            "Invalid image geometry")
    x0, y0 = origin
    left, top, right, bottom = width, height, -1, -1
    count = alpha = 0
    digest = hashlib.sha256()
    for y in range(height):
        row = data[y*stride:y*stride+4*width]
        digest.update(row)
        mask = bytes(row[3::4])
        if not any(mask):
            continue
        left = min(left, width - len(mask.lstrip(b"\0")))
        right = max(right, len(mask.rstrip(b"\0")))
        top, bottom = min(top, y), y + 1
        count += width - mask.count(0)
        alpha += sum(mask)
    require(count, "No painted pixels")
    return dict(bounds=[x0+left, y0+top, x0+right, y0+bottom],
                pixels=count, alpha=alpha, sha256=digest.hexdigest())


def margins(bounds, anchor, width, y_limits):
    x1, y1, x2, y2 = bounds
    return [x1-(anchor-width), y1-y_limits[0], anchor-x2, y_limits[1]-y2]


@contextmanager
def runtime():
    """Only import the verified drawing extension. No video or application init."""
    sys.path.insert(0, str(HERE))
    import d1_candidates as native
    iso, p = native.iso, native.p
    hashes, _ = iso.check_baseline()
    ext = p.LIB / "cairo/_cairo.cp314-win_amd64.pyd"
    require(p.sha(ext) == CAIRO_SHA and sys.byteorder == "little", "Unsupported rendering stack")
    with os.add_dll_directory(str(p.BIN)):
        spec = importlib.util.spec_from_file_location("_cairo", ext)
        cairo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cairo)
        sdl, ttf = p.bind_ttf()
        native.renderer(sdl, ttf)  # bind shaded text and surface release signatures
        ttf.TTF_GlyphIsProvided32.argtypes = [ct.c_void_p, ct.c_uint32]
        ttf.TTF_GlyphIsProvided32.restype = ct.c_int
        require(ttf.TTF_Init() == 0, "SDL_ttf init failed")
        try:
            yield SimpleNamespace(cairo=cairo, sdl=sdl, ttf=ttf, iso=iso, p=p, native=native)
        finally:
            ttf.TTF_Quit()
            require(iso.check_baseline()[0] == hashes and p.sha(ext) == CAIRO_SHA,
                    "Game or localization baseline changed")


@contextmanager
def scratch_space():
    root = HERE / ("d1-paint-" + uuid.uuid4().hex)
    root.mkdir()
    try:
        yield root
    finally:
        require(root.resolve().parent == HERE and not root.is_symlink(), "Unexpected scratch directory")
        shutil.rmtree(root)


def isolated(runtime, work, family=None, blob=None):
    """One explicitly Chinese, cold lookup. Never mount a trial on a user's tree."""
    iso, p = runtime.iso, runtime.p
    mods, user = work / "mods", work / "user"
    mods.mkdir(exist_ok=True)
    user.mkdir(exist_ok=True)
    language = user / "UoC2_ZH_Proofread" / iso.LANGUAGE_FILE
    if not language.exists():
        language.parent.mkdir(parents=True)
        shutil.copyfile(p.INSTALLED / iso.LANGUAGE_FILE, language)
    paths = iso.isolated_paths(mods, user)
    if family:
        pkg = mods / family
        style = pkg / iso.PATCH
        filename = "assets/fonts/" + family + "-Bold.ttf"
        require(family.isalnum() and blob and iso.policy_check((iso.PATCH, filename)),
                "Invalid test family or disallowed lookup")
        style.parent.mkdir(parents=True)
        style.write_text(f"unit_font:\n  font_family: {family}\n", encoding="utf8")
        font = pkg / filename
        font.parent.mkdir(parents=True)
        font.write_bytes(blob)
    paths._disabled_packages = {str(d) for d in mods.iterdir() if d.name != family}
    paths._build_package_list(False)
    active = [Path(d).name for d in paths._packages if Path(d).parent == mods]
    require(active == ([family] if family else []), "Incorrect isolation")
    selected = paths.join_abs(*iso.LANGUAGE_FILE.split("/"), package=None)
    require(Path(selected) == language and p.sha(language) == p.sha(p.INSTALLED / iso.LANGUAGE_FILE),
            "Unexpected base language")
    files, unit = iso.load_style(paths, "unit.yml")
    if family:
        require(files[-1] == style and unit["unit_font"]["font_family"] == family and
                Path(paths.font_dir_abs(font.name)) == font, "Unexpected title override")
    return paths, unit


@contextmanager
def painter(runtime, paths):
    """Bind original text drawing methods to a transparent, CPU-only canvas."""
    p, iso, cairo = runtime.p, runtime.iso, runtime.cairo
    surfaces = []

    class Tracker(iso.TrackingTTF):
        def TTF_RenderUTF8_Shaded(self, handle, text, white, black):
            image = self.ttf.TTF_RenderUTF8_Shaded(handle, text, white, black)
            require(image, "SDL_ttf surface allocation failed")
            surfaces.append((image, handle, text.decode("utf8")))
            return image

    def a8_buffer(ptr, shape):
        # The native method requests a flat byte view of pitch * height.
        # Copy into an owned bytearray so Cairo cannot retain an SDL pointer.
        surface = surfaces[-1][0].contents
        require(shape == (surface.pitch * surface.h,) and surface.pitch >= surface.w > 0
                and surface.h > 0 and ct.addressof(ptr.contents) == surface.pixels,
                "Unexpected mask format")
        return bytearray(ct.string_at(ptr, shape[0]))

    def release():
        while surfaces:
            runtime.sdl.SDL_FreeSurface(surfaces.pop()[0])

    tracker = Tracker(runtime.ttf)
    scratch, draw = runtime.native.setup_scratch(paths, tracker)
    env = scratch._ttf_font.__globals__
    env.update(cairo=cairo, WHITE=0xffffffff, BLACK=0xff000000, logger=logging.getLogger(__name__),
               numpy=SimpleNamespace(ctypeslib=SimpleNamespace(as_array=a8_buffer)))
    for name in ("text_surface", "_render_text"):
        setattr(type(scratch), name, p.native("engine/gl/scratch.pyc", "Scratch."+name, env))
    paint_text = p.native("tools/draw.pyc", "paint_text", draw)

    def render(style, text, scale, anchor, color=None):
        factor = scale / 100
        scaled, props = draw["adjust_font"](style, factor, color)
        handle = scratch._ttf_font(scratch._fake_css_node(**scaled), None)
        path, size = tracker.opens[handle]
        rect = draw["painted_text_rect"](None, style, text, anchor, factor, color, "midright")
        bearing = ct.c_int()
        ttf = runtime.ttf
        metric_ok = ttf.TTF_GlyphMetrics(handle, ord(text[0]), ct.byref(bearing), None, None, None, None)
        require(metric_ok == 0, "Cannot read initial bearing")
        # Keep a guard around the full measurement, even when it overflows the panel.
        border = 64
        left, top = rect.x-border, rect.y-border
        width, height = rect.w+2*border, rect.h+2*border
        target = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
        ctx = cairo.Context(target)
        ctx.translate(-left, -top)
        placed = []

        def source(surface, x, y):
            placed.append([x, y, surface.get_width(), surface.get_height()])
            ctx.set_source_surface(surface, x, y)

        context = SimpleNamespace(save=ctx.save, restore=ctx.restore, paint=ctx.paint, set_source_surface=source)
        try:
            paint_text(context, style, text, anchor, factor, color, "midright")
            require(len(surfaces) == 1 and surfaces[0][1] == handle,
                    "Expected one draw in the selected face")
            image, _, actual = surfaces[0]
            raw_size = [image.contents.w, image.contents.h]
        finally:
            release()
        target.flush()
        ink = ink_metrics(target.get_data(), width, height, target.get_stride(), (left, top))
        a, b, c, d = ink["bounds"]
        require(left < a < c < left+width and top < b < d < top+height,
                "Guarded canvas clipped ink")
        require(len(placed) == 1, "Expected a single title surface")
        result = dict(font=path.name, px=size, rect=asdict(rect), painted_rect=placed[0],
                      baseline=placed[0][1]+props.ascent,
                      height_a=props.height_a, bearing=bearing.value, raw_size=raw_size,
                      prefixed_space=(actual == " "+text), ink=ink)
        require(actual in (text, " "+text), "Unexpected text alteration")
        result["missing"] = "".join(sorted(
            ch for ch in set(text+"A") if not ttf.TTF_GlyphIsProvided32(handle, ord(ch))))
        return result, (target, left, top)

    try:
        yield render
    finally:
        release()
        for handle in tracker.opens:
            runtime.ttf.TTF_CloseFont(handle)


def without_shadow(style):
    return {**style, "text_shadow": [0, 0, 0, [0, 0, 0, 1]]}


def delete_mapping(blob, ch):
    """Remove one Unicode binding, preserving all glyphs and the existing GSUB."""
    from fontTools.ttLib import TTFont
    with TTFont(BytesIO(blob), recalcTimestamp=False) as font:
        require(ord(ch) in font.getBestCmap(), "Negative control already missing")
        for table in font["cmap"].tables:
            if table.isUnicode():
                table.cmap.pop(ord(ch), None)
        out = BytesIO()
        font.save(out)
        return out.getvalue()


def install_context(sources):
    """Read the title inventory and build trials in memory only."""
    import d1_context as ctx
    import d1_population as pop
    titles, stats = pop.population()
    chars = set("".join(t.text for t in titles))
    require(len(chars) == 662 and {"A", " "} <= chars, "Unexpected title coverage")
    trials = pop.build_population_faces(sources, chars)
    samples, historical, archive = ctx.experiment_samples()
    require(all(any(n in t.ids and t.text == text for t in titles) for n, text in samples.items()),
            "Historical titles do not match population")
    return SimpleNamespace(titles=titles, stats=stats, chars=chars, faces=trials,
                           samples=samples, historical=historical, archive=archive)


def measure_one(render, unit, text, scale, case):
    anchor = (case["optimistic_anchor_px"], unit["unit_h"] * scale // 100)
    style = unit["unit_font"]
    result, canvas = render(style, text, scale, anchor)
    plain, _ = render(without_shadow(style), text, scale, anchor)
    require({k: v for k, v in result.items() if k != "ink"} ==
            {k: v for k, v in plain.items() if k != "ink"}, "Shadow changed measurement")
    result["without_shadow"] = plain["ink"]
    result["ink_margins"] = margins(result["ink"]["bounds"], anchor[0], case["synthetic_safe_width"],
                                    case["synthetic_vertical_bounds"])
    return result, canvas


def controls(render, unit, scale, right, text):
    axis = unit["unit_type_colors"]["axis"]
    at = lambda name: (right, unit[name] * scale // 100)
    data = {name: render(unit["unit_type_font"], name, scale, at("unit_type_h"), axis)[0]
            for name in ("意大利步兵", "意大利装甲部队", "德国摩托化部队")}
    for sample in ("999", text):
        data[sample] = render(unit["value_font"], sample, scale, at("unit_h"))[0]
    return data


def collect(runtime, work, inputs, sources):
    import d1_context as ctx
    iso = runtime.iso
    report = dict(build=25892462, live=False, language="chi", population=len(inputs.titles),
                  codepoints=len(inputs.chars), cairo_extension_sha256=CAIRO_SHA,
                  cairo_version=runtime.cairo.cairo_version_string(), font_hashes={}, sizes={})
    canvases = {}
    trials = {k: v["contextual"] for k, v in inputs.faces.items()}
    raw = trials["smiley"]
    # A smaller inventory tests sensitivity of the native 'A' alignment probe.
    with patch.dict(ctx.TIERS, extra=(17, 0.72)):
        tiny = ctx.build_faces(sources["smiley"], inputs.historical | set("A "))["contextual"]
    negative = {10798: "装", 10379: "雅"}
    faces = {"base": None, **trials, "tiny": tiny,
             **{f"missing{n}": delete_mapping(raw, char) for n, char in negative.items()},
             "restored": None}
    expected_style = None
    for tag, blob in faces.items():
        family = "D1Paint" + tag if blob else None
        paths, unit = isolated(runtime, work, family, blob)
        if tag == "base":
            expected_style = unit
        base_font = expected_style["unit_font"]
        wanted = {**base_font, "font_family": family} if family else base_font
        require(unit == {**expected_style, "unit_font": wanted}, "Unexpected style change")
        name = family + "-Bold.ttf" if family else "NotoSerifCJKsc-Bold.otf"
        path = Path(paths.font_dir_abs(name))
        fingerprint = runtime.p.sha(path)
        if blob:
            require(fingerprint == ctx.sha(blob) and path.is_relative_to(work), "Trial file mismatch")
        else:
            require(path == runtime.p.FONT_DIR / name, "Baseline file mismatch")
        report["font_hashes"][tag] = fingerprint
        with painter(runtime, paths) as render:
            for scale, px in ((100, 22), (150, 33)):
                case = inputs.archive[f"unit_{scale}"]
                right = case["optimistic_anchor_px"]
                anchor = (right, unit["unit_h"] * scale // 100)
                state = report["sizes"].setdefault(str(px), dict(titles={}, negative={}, anchor=anchor))
                unchanged = controls(render, unit, scale, right, inputs.samples[10379])
                require(state.setdefault("controls", unchanged) == unchanged,
                        "An unrelated value or subtitle changed")
                if tag in ("base", "restored", *trials):
                    results = {}
                    for n, text in inputs.samples.items():
                        rec, canvas = measure_one(render, unit, text, scale, case)
                        require(rec["font"] == name and rec["px"] == px and not rec["missing"],
                                "Wrong title font, size, or incomplete coverage")
                        if not family:
                            known = next(x for x in case["extra_samples"] if x["n"] == n)
                            require(rec["rect"] == known["attempts"][0]["rect"], "Baseline differs")
                        results[str(n)] = rec
                        if tag != "restored":
                            canvases[tag, n, px] = canvas
                    if tag == "restored":
                        state["restored_sha256"] = iso.digest(results)
                        require(state["titles"]["base"] == results, "Withdrawal failed")
                    else:
                        state["titles"][tag] = results
                        if tag == "base":
                            state["baseline_sha256"] = iso.digest(results)
                    continue
                if tag == "tiny":
                    state["small_inventory"], _ = measure_one(render, unit, inputs.samples[10379], scale, case)
                    continue
                n = int(tag.removeprefix("missing"))
                ch, text = negative[n], inputs.samples[n]
                rec, canvas = render(unit["unit_font"], text, scale, anchor)
                witness, _ = render(unit["unit_font"], text.replace(ch, "\u0378"), scale, anchor)
                require(rec["missing"] == ch and witness["missing"] == "\u0378",
                        "Negative control missing unexpected glyphs")
                rec["same_as_unmapped"] = rec["ink"] == witness["ink"]
                state["negative"][str(n)] = rec
                canvases["missing", n, px] = canvas
    return report, canvases


def sheet(rt, report, canvases):
    """Show native paint at 1:1. Lines mark the panel-only width, not the portrait."""
    cairo = rt.cairo
    rows = [(10379, True), (10798, True), (14796, False)]
    width, height = 1110, 54 + sum((4 if missing else 3)*73+35 for _, missing in rows)
    frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    ctx = cairo.Context(frame)
    tone = (0.40, 0.84, 0.74)
    soft = (0.86, 0.90, 0.91)
    amber = (0.99, 0.67, 0.36)
    label_path = rt.p.FONT_DIR / "LiberationSans-Bold.ttf"
    report["label_sha256"] = rt.p.sha(label_path)
    label = rt.native.open_font(rt.ttf, label_path, 15)
    raster = rt.native.renderer(rt.sdl, rt.ttf)

    def text(msg, x, y, color=soft):
        mask = raster(label, msg)
        w, h = len(mask[0]), len(mask)
        stride = cairo.ImageSurface.format_stride_for_width(cairo.FORMAT_A8, w)
        data = bytearray(b"".join(row.ljust(stride, b"\0") for row in mask))
        alpha = cairo.ImageSurface.create_for_data(data, cairo.FORMAT_A8, w, h, stride)
        ctx.set_source_rgb(*color)
        ctx.mask_surface(alpha, x, y)

    def color_rect(x, y, w, h, color):
        ctx.set_source_rgb(*color)
        ctx.rectangle(x, y, w, h)
        ctx.fill()

    try:
        color_rect(0, 0, width, height, (0.06, 0.10, 0.14))
        text("D1  /  Offline title paint", 20, 16, tone)
        text("100%    22 px    /    232 px guide", 229, 16)
        text("150%    33 px    /    349 px guide", 705, 16)
        y = 51
        modes = (("base", "Noto"), ("upright", "Upright"), ("smiley", "Smiley"),
                 ("missing", "Missing glyph"))
        for n, negative in rows:
            color_rect(0, y, width, 30, (0.10, 0.17, 0.21))
            text(f"Unit  {n}", 20, y+5, tone)
            if negative:
                text("Negative control on final row", 853, y+5, amber)
            y += 35
            for row, (tag, caption) in enumerate(modes if negative else modes[:-1]):
                if row % 2:
                    color_rect(0, y, width, 73, (0.08, 0.13, 0.18))
                text(caption, 20, y+26, amber if tag == "missing" else soft)
                for px, x, budget in ((22, 490, 232), (33, 1084, 349)):
                    state = report["sizes"][str(px)]
                    dx, dy = x-state["anchor"][0], y+36-state["anchor"][1]
                    for j in range(y+7, y+64, 5):
                        color_rect(x-budget, j, 1, 3, (0.18, 0.46, 0.43))
                    color_rect(x+2, y+7, 1, 57, (0.14, 0.25, 0.29))
                    surface, left, top = canvases[tag, n, px]
                    require(dx+left+64 > (120 if px == 22 else 500), "Sheet needs more room")
                    ctx.set_source_surface(surface, dx+left, dy+top)
                    ctx.paint()
                y += 73
        out = BytesIO()
        frame.write_to_png(out)
        return out.getvalue()
    finally:
        rt.ttf.TTF_CloseFont(label)


def outputs(sources):
    inputs = install_context(sources)
    with runtime() as rt, scratch_space() as work:
        report, images = collect(rt, work, inputs, sources)
        png = sheet(rt, report, images)
        report["png_sha256"] = hashlib.sha256(png).hexdigest()
    return {"d1-paint.png": png,
            "d1-paint.json": (json.dumps(report, indent=2, ensure_ascii=False)+"\n").encode()}


def run_cli(build):
    parser = argparse.ArgumentParser(description=build.__doc__)
    parser.add_argument("--wheel", type=Path)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--archives", type=Path)
    src.add_argument("--fetch", action="store_true")
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    sys.path.insert(0, str(HERE))
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    import d1_upright
    for name, blob in build(d1_upright.load_sources(args.archives)).items():
        path = HERE / name
        require(path.resolve() == path and path.parent == HERE and not path.is_symlink(), "Unsafe output")
        if args.record:
            path.write_bytes(blob)
        else:
            require(blob == path.read_bytes(), "Archived result differs: "+name)
        print(name, hashlib.sha256(blob).hexdigest())


if __name__ == "__main__":
    run_cli(outputs)
