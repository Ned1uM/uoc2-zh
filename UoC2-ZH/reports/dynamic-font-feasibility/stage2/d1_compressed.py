"""Compare official Glow Sans SC Compressed Bold with D1 baselines offline."""
import argparse
from dataclasses import asdict
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import sys
from urllib.request import urlopen
import uuid
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_candidates as previous

iso, p, require = previous.iso, previous.p, previous.require
RELEASE = "https://github.com/welai/glow-sans/releases/download/v0.93/"
FONTS = {
    "condensed": {
        "width": "Condensed",
        "official_zip_md5": "3e4175253e324d11596a8a66beb1a5af",
        "zip_sha256": "9eb59505b8b6a863f8b61b9941fd2ac4b748e501d5c272987c3408052b0765aa",
        "font_sha256": "bf629288eac53fc31ff0be445e8dab7844a2a6982dcdeecd3db1cfa358b532d7",
    },
    "compressed": {
        "width": "Compressed",
        "official_zip_md5": "da1bf2ab932eed8fb387da22e1374467",
        "zip_sha256": "fe0fa382c8f5be8c1632cbc5837f7da3730b18b4dba12d351812d07d6d6bb56f",
        "font_sha256": "8e9c8145a17723954741e4b6a3b4c5a1d70a1c66ac4169719c723d5bb20ad2a0",
    },
}
LABELS = {"base": "Noto baseline", "condensed": "Condensed", "compressed": "Compressed"}


def upstream(font, folder):
    width = font["width"]
    name = f"GlowSansSC-{width}-v0.93.zip"
    member = f"GlowSansSC-{width}-Bold.otf"
    if folder:
        data = (folder / name).read_bytes()
    else:
        with urlopen(RELEASE + name, timeout=60) as response:
            data = response.read(72_000_001)
    require(previous.sha(data) == font["zip_sha256"], f"Unexpected ZIP SHA-256: {name}")
    require(hashlib.md5(data, usedforsecurity=False).hexdigest() == font["official_zip_md5"],
            f"Official ZIP checksum mismatch: {name}")
    with ZipFile(BytesIO(data)) as archive:
        contents = archive.read(member)
    require(previous.sha(contents) == font["font_sha256"], f"Unexpected font SHA-256: {member}")
    return contents, {"archive": name, "member": member, **font}


def sheet(rasters, budget, size, label):
    anchor, width, line = 752, 880, 39 if size == 22 else 52
    height = 62 + len(rasters) * (3 * line + 8)
    dark, alternate = (20, 29, 38), (26, 38, 49)
    white, teal, amber = (244, 242, 232), (102, 218, 194), (255, 177, 103)
    canvas = [bytearray(dark * width) for _ in range(height)]

    def paint(image, x, y, color=white):
        require(0 <= x <= width - len(image[0]) and 0 <= y <= height - len(image), "Sheet overflow")
        for j, values in enumerate(image):
            row = canvas[y + j]
            for i, alpha in enumerate(values):
                if alpha:
                    offset = (x + i) * 3
                    for channel, value in enumerate(color):
                        k = offset + channel
                        row[k] = (row[k] * (255 - alpha) + value * alpha) // 255

    paint(label(f"UoC2   /   {size} px   /   1:1"), 16, 12)
    paint(label(f"{budget} px simulated"), anchor - budget + 8, 12, teal)
    paint(label("Width x H"), anchor + 24, 12)
    y = 45
    for index, (unit, images) in enumerate(rasters.items()):
        if index % 2:
            for row in canvas[y - 4:y + 3 * line + 4]:
                row[:] = bytes(alternate * width)
        for key, title in LABELS.items():
            image = images[key]
            w, h = len(image[0]), len(image)
            require(anchor - w >= 191, "Label overlapping unit name")
            for offset in range(line):
                if offset % 5 < 3:
                    marker = (anchor - budget) * 3
                    canvas[y + offset][marker:marker + 3] = bytes((57, 123, 114))
            paint(label(unit), 16, y + line // 2 - 9, teal)
            paint(label(title), 75, y + line // 2 - 9)
            paint(image, anchor - w, y + (line - h) // 2)
            paint(label(f"{w} x {h}"), anchor + 24, y + line // 2 - 9, teal if w <= budget else amber)
            y += line
        y += 8
    return previous.png(canvas)


def record_font(work, inputs, meta, sdl, ttf):
    from fontTools.ttLib import TTFont

    original = json.loads((HERE.parent / "probe-evidence.json").read_text("utf8"))["text_probe"]
    earlier = json.loads((HERE / "d1-candidates.json").read_text("utf8"))
    chars = sorted(set("0123456789" + "".join(v["text"] for v in original["unit_150"]["extra_samples"])))
    require(len(chars) == 39, "Unexpected fixed samples")
    raster = previous.renderer(sdl, ttf)
    mod, user = work / "mods", work / "user"
    mod.mkdir()
    user.mkdir()
    language = user / "UoC2_ZH_Proofread" / iso.LANGUAGE_FILE
    language.parent.mkdir(parents=True)
    shutil.copyfile(p.INSTALLED / iso.LANGUAGE_FILE, language)
    language_hash = p.sha(language)
    paths = iso.isolated_paths(mod, user)
    paths._build_package_list(False)
    base_sources, base_unit = iso.load_style(paths, "unit.yml")
    label_font = previous.open_font(ttf, p.FONT_DIR / "LiberationSans-Bold.ttf", 16)
    tracker = iso.TrackingTTF(ttf)
    figures, metrics, metadata = {}, {}, {}
    try:
        for key in LABELS:
            family = f"D1GlowSC{key.title()}"
            face = p.FONT_DIR / "NotoSerifCJKsc-Bold.otf"
            if key != "base":
                package = mod / family
                patch = package / iso.PATCH
                patch.parent.mkdir(parents=True)
                patch.write_text(f"unit_font:\n  font_family: {family}\n", encoding="utf8", newline="\n")
                face = package / "assets/fonts" / f"{family}-Bold.otf"
                face.parent.mkdir(parents=True)
                face.write_bytes(inputs[key])
                paths._disabled_packages = {str(item) for item in mod.iterdir() if item != package}
                paths._build_package_list(False)
                require([item for item in paths._packages if Path(item).parent == mod] == [str(package)],
                        "Unexpected isolated package selection")
            sources, unit = iso.load_style(paths, "unit.yml")
            title = unit["unit_font"]
            if key != "base":
                require(sources == [*base_sources, patch]
                        and unit == {**base_unit, "unit_font": {**base_unit["unit_font"], "font_family": family}},
                        "Unexpected style patch")
            language_path = paths.join_abs(*iso.LANGUAGE_FILE.split("/"), package=None)
            require(Path(language_path) == language and p.sha(language) == language_hash, "Base language changed")

            with TTFont(face, lazy=True) as font:
                cmap = font.getBestCmap()
                missing = "".join(ch for ch in chars if cmap.get(ord(ch), ".notdef") == ".notdef")
                details = {"name": font["name"].getDebugName(4), "version": font["name"].getDebugName(5),
                           "has_cff": "CFF " in font, "outline_signature": font.sfntVersion,
                           "covered": len(chars) - len(missing), "missing": missing}
            require(not missing and details["has_cff"] and details["outline_signature"] == "OTTO",
                    f"Coverage or font kind differs: {key}")
            if key != "base":
                require(details["name"] == f"Glow Sans SC {meta[key]['width']} Bold"
                        and details["version"] == "Version 0.93", "Unexpected upstream name or version")

            scratch, ctx = previous.setup_scratch(paths, tracker)
            requested = scratch._ttf_font_filename(scratch._fake_css_node(**title), None)
            expected = face
            if key != "base":
                require(requested == f"{family}-Bold.ttf" and paths.font_dir_abs(requested) is None,
                        "OTF-only negative control failed")
                expected = face.with_name(requested)
                shutil.copyfile(face, expected)
                details.update(meta[key], otf_only_lookup_miss=True)
            require(Path(paths.font_dir_abs(requested)) == expected, "Font selected outside the expected package")
            details.update(requested=requested, opened_path=expected.relative_to(work).as_posix() if key != "base"
                           else "$GAME/" + expected.relative_to(p.GAME).as_posix(), opened_sha256=p.sha(expected))
            require(details["opened_sha256"] == p.sha(face), "Alias changed file bytes")
            metadata[key] = details

            for scale, factor in ((100, 1.0), (150, 1.5)):
                data = original[f"unit_{scale}"]
                anchor, budget = data["optimistic_anchor_px"], data["synthetic_safe_width"]
                low, high = data["synthetic_vertical_bounds"]
                style, _props = ctx["adjust_font"](title, factor, None)
                handle = scratch._ttf_font(scratch._fake_css_node(**style), None)
                opened, size = tracker.opens[handle]
                require(opened == expected and size == int(22 * factor), "Unexpected font opened")
                direct = previous.open_font(ttf, face, size)
                try:
                    for case in data["extra_samples"]:
                        n, text = str(case["n"]), case["text"]
                        rect = asdict(ctx["painted_text_rect"](None, title, text,
                            (anchor, ctx["scale_int"](unit["unit_h"], factor)), factor, None, "midright"))
                        img = raster(handle, text)
                        require(img == raster(direct, text), "Alias and source rasters differ")
                        w, h = len(img[0]), len(img)
                        require((w, h) == (rect["w"], rect["h"]), "Surface and layout dimensions differ")
                        pixels = b"".join(img)
                        pixel_hash = previous.sha(pixels)
                        if key in ("base", "condensed"):
                            old = earlier["samples"][str(scale)][n]["base" if key == "base" else "glow"]
                            require(rect == old["rect"] and pixel_hash == old["pixels_sha256"],
                                    f"Previous baseline differs: {key} {scale} {n}")
                        ink = [(x, y) for y, row in enumerate(img) for x, value in enumerate(row) if value]
                        ink_x, ink_y = zip(*ink)
                        metrics.setdefault(str(scale), {}).setdefault(n, {"text": text})[key] = {
                            "w": w, "h": h, "y": rect["y"], "width_margin": budget - w,
                            "fits_simulation": w <= budget and low <= rect["y"] and rect["y"] + h <= high,
                            "ink_bbox": [min(ink_x), min(ink_y), max(ink_x) + 1, max(ink_y) + 1],
                            "ink_past_simulated_left_px": max(0, w - budget - min(ink_x)),
                            "pixels_sha256": pixel_hash,
                        }
                        figures.setdefault(scale, {}).setdefault(n, {})[key] = img
                finally:
                    ttf.TTF_CloseFont(direct)
            details["source_and_alias_raster_equal_at_both_sizes"] = True
        paths._disabled_packages = {str(item) for item in mod.iterdir()}
        paths._build_package_list(False)
        reverted_sources, reverted_unit = iso.load_style(paths, "unit.yml")
        require(reverted_sources == base_sources and reverted_unit == base_unit, "Withdrawal failed")
        require(p.sha(language) == p.sha(p.INSTALLED / iso.LANGUAGE_FILE), "Language file changed")
        images = {}
        simulation = {}
        for scale, samples in figures.items():
            data = original[f"unit_{scale}"]
            budget, size = data["synthetic_safe_width"], 22 * scale // 100
            images[scale] = sheet(samples, budget, size, lambda text: raster(label_font, text))
            simulation[str(scale)] = {"physical_size_px": size, "width_budget_px": budget,
                                      "vertical_bounds_px": data["synthetic_vertical_bounds"],
                                      "png_sha256": previous.sha(images[scale])}
        return {"build": 25892462, "language": "chi", "live_game": False,
                "source": RELEASE, "coverage_sample": "".join(chars), "fonts": metadata,
                "simulated_viewport": simulation, "samples": metrics}, images
    finally:
        for handle in tracker.opens:
            ttf.TTF_CloseFont(handle)
        ttf.TTF_CloseFont(label_font)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--archives", type=Path, help="Directory containing both verified ZIPs")
    source.add_argument("--fetch", action="store_true", help="Read the release ZIPs into memory")
    cli.add_argument("--wheel", type=Path, help="Local FontTools 4.69.1 wheel")
    cli.add_argument("--record", action="store_true", help="Record JSON and PNGs rather than verifying")
    args = cli.parse_args()
    require(__debug__, "Optimized Python not supported")
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    baseline, _manifest = iso.check_baseline()
    raw, profiles = {}, {}
    for key, pins in FONTS.items():
        raw[key], profiles[key] = upstream(pins, args.archives)
    work = HERE / ("d1-compressed-" + uuid.uuid4().hex)
    work.mkdir()
    try:
        with os.add_dll_directory(str(p.BIN)):
            sdl, ttf = p.bind_ttf()
            require(ttf.TTF_Init() == 0, "SDL_ttf unavailable")
            try:
                report, sheets = record_font(work, raw, profiles, sdl, ttf)
            finally:
                ttf.TTF_Quit()
    finally:
        require(work.resolve().parent == HERE and not work.is_symlink(), "Unsafe cleanup path")
        shutil.rmtree(work)
    require(iso.check_baseline()[0] == baseline, "Baseline changed")
    outputs = {"d1-compressed.json": (json.dumps(report, ensure_ascii=False, indent=2) + "\n").encode("utf8"),
               **{f"d1-compressed-{scale}.png": img for scale, img in sheets.items()}}
    for name, data in outputs.items():
        path = HERE / name
        require(path.resolve().parent == HERE and not path.is_symlink(), "Unsafe output path")
        if args.record:
            path.write_bytes(data)
        else:
            require(data == path.read_bytes(), f"Artifact differs: {name}")
        print(name, previous.sha(data))


if __name__ == "__main__":
    main()
