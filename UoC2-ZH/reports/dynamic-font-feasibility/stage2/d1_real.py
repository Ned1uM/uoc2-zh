"""Measure the frozen real unit-title holdout using the unchanged D1 14/17 rules."""
import argparse
from collections import Counter
from contextlib import ExitStack
import csv
import ctypes as ct
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_context as ctx
import d1_real_samples as fixtures

iso, p = fixtures.iso, fixtures.p
REFERENCES = ("control", "narrow", "extra")
TIERS = {"narrow": (14, 0.85), "extra": (17, 0.72)}
MODES = ("noto", "upstream", *REFERENCES, "contextual")


def cmap(blob):
    from fontTools.ttLib import TTFont

    with TTFont(BytesIO(blob), lazy=True) as font:
        return {chr(code) for code, glyph in font.getBestCmap().items() if glyph != ".notdef"}


def coverage(strings, available):
    alphabet = set("".join(strings))
    missing = sorted(alphabet - available)
    return {"titles": len(strings), "titles_complete": sum(set(text) <= available for text in strings),
            "codepoints": len(alphabet), "covered_codepoints": len(alphabet) - len(missing),
            "missing_codepoints": [f"U+{ord(ch):04X}" for ch in missing]}


def init_font_metrics(ttf):
    pointer, integer = ct.c_void_p, ct.c_int
    glyph = ctx.bind(ttf, "TTF_GlyphMetrics", integer, pointer, ct.c_uint16, *([ct.POINTER(integer)] * 5))
    ascent = ctx.bind(ttf, "TTF_FontAscent", integer, pointer)
    provided = ctx.bind(ttf, "TTF_GlyphIsProvided32", integer, pointer, ct.c_uint32)

    def properties(handle):
        min_y, max_y = integer(), integer()
        result = glyph(handle, ord("A"), None, None, ct.byref(min_y), ct.byref(max_y), None)
        iso.require(result == 0, "Cannot resolve alignment glyph A")
        return SimpleNamespace(ascent=ascent(handle), height_a=max_y.value - min_y.value)

    return properties, provided


def measure_case(draw, ttf, handle, text, align, anchor, props):
    rows = ctx.measured(ttf, draw, handle, text)
    width, height = len(rows[0]), len(rows)
    rect = align(anchor, (width, height), props, "midright")
    pixels = ctx.metrics(rows)
    left, top, right, bottom = pixels["ink_bounds"]
    ink = [rect.x + left, rect.y + top, rect.x + right, rect.y + bottom]
    return rows, (width, height, rect.y, ink)


def fits(measurement, width_budget, low, high):
    if measurement is None:
        return False
    width, height, y, _ink = measurement
    return width <= width_budget and low <= y and y + height <= high


def missing_chars(text, available):
    return " ".join(f"U+{ord(ch):04X}" for ch in sorted(set(text) - available))


def measure(sdl, ttf, blobs, samples, alphabets, archived):
    draw = ctx.renderer(sdl, ttf)
    properties, provided = init_font_metrics(ttf)
    draw_globals = {"R": p.Rect}
    align = p.native("tools/draw.pyc", "align_with_font", draw_globals)
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["n", "px", "expected_length_tier", "actual_pixel_tier", "noto_missing", "smiley_missing",
                     "same_upstream_pixels", *[f"{face}_{field}" for face in MODES for field in ("w", "h", "y")],
                     "context_ink_box", "best_fit_budget", "best_fit_budget_minus_10", "context_pixels_sha256"])
    sizes = {}
    for scale, size in ((100, 22), (150, 33)):
        data = archived[f"unit_{scale}"]
        width_budget = data["synthetic_safe_width"]
        low, high = data["synthetic_vertical_bounds"]
        cases = data["extra_samples"]
        heights = {item["attempts"][0]["rect"]["y"] for item in cases}
        iso.require(len(heights) == 1, "Historical alignment anchors differ")
        margins = {width_budget: Counter(), width_budget - 10: Counter()}
        tiers = Counter()
        unresolved = []
        geometry_disagreements = 0
        upstream_pixel_disagreements = 0
        edge_touch = 0
        with ExitStack() as stack:
            handles = {name: stack.enter_context(ctx.font_handle(sdl, ttf, blob, size))
                       for name, blob in blobs.items()}
            props = {name: properties(handle) for name, handle in handles.items()}
            for name in handles:
                alphabet = alphabets["noto" if name == "noto" else "upstream"]
                if name not in ("noto", "upstream"):
                    alphabet = alphabets["subset"]
                iso.require(all(provided(handles[name], ord(ch)) for ch in alphabet),
                            f"SDL_ttf missing a mapped sample character in {name}")
            anchor = (data["optimistic_anchor_px"], 28 * scale // 100)
            for case in cases:
                _pixels, rect = measure_case(draw, ttf, handles["noto"], case["text"], align, anchor, props["noto"])
                known = case["attempts"][0]["rect"]
                iso.require(rect[:3] == (known["w"], known["h"], known["y"]), "Noto baseline differs")

            for sample in samples:
                text = sample["text"]
                unavailable = {name: missing_chars(text, alphabets[name]) for name in ("noto", "upstream")}
                pixels, geometry = {}, {}
                for mode in MODES:
                    relevant = "noto" if mode == "noto" else "upstream"
                    if not unavailable[relevant]:
                        pixels[mode], geometry[mode] = measure_case(
                            draw, ttf, handles[mode], text, align, anchor, props[mode])
                length_tier = "extra" if len(text) >= 17 else ("narrow" if len(text) >= 14 else "control")
                if unavailable["upstream"]:
                    actual, upstream_equal, pixel_hash, ink = "unsupported", "", "", ""
                else:
                    matches = [face for face in REFERENCES if pixels[face] == pixels["contextual"]]
                    actual = "/".join(matches) if matches else "unclassified"
                    if actual != length_tier:
                        unresolved.append({"n": sample["n"], "expected": length_tier, "actual": actual})
                    upstream_equal = pixels["upstream"] == pixels["control"]
                    upstream_pixel_disagreements += not upstream_equal
                    geometry_disagreements += geometry["upstream"][:3] != geometry["control"][:3]
                    width, _height, _y, bbox = geometry["contextual"]
                    relative_ink = ctx.metrics(pixels["contextual"])["ink_bounds"]
                    edge_touch += relative_ink[0] == 0 or relative_ink[2] == width
                    ink = " ".join(map(str, bbox))
                    pixel_hash = ctx.sha(b"".join(pixels["contextual"]))
                tiers[actual] += 1

                bests = []
                for budget, summary in margins.items():
                    best = "unsupported" if unavailable["upstream"] else next(
                        (mode for mode in REFERENCES if fits(geometry[mode], budget, low, high)), "none")
                    bests.append(best)
                    for mode in MODES:
                        summary[f"{mode}_fit"] += fits(geometry.get(mode), budget, low, high)
                    if unavailable["noto"]:
                        summary["noto_unsupported"] += 1
                    if unavailable["upstream"]:
                        summary["smiley_unsupported"] += 1
                        continue
                    control_fits = fits(geometry["control"], budget, low, high)
                    context_fits = fits(geometry["contextual"], budget, low, high)
                    summary["control_to_context_gain"] += context_fits and not control_fits
                    summary["control_to_context_loss"] += control_fits and not context_fits
                    summary["unnecessary_trigger_control_already_fit"] += control_fits and actual != "control"
                    summary["overcompressed"] += context_fits and best in REFERENCES and geometry["contextual"][0] < geometry[best][0]
                    summary["missed_fit_any_reference"] += not context_fits and best in REFERENCES
                    summary["none_of_three_tiers_fit"] += best == "none"
                writer.writerow([sample["n"], size, length_tier, actual, unavailable["noto"], unavailable["upstream"],
                                 upstream_equal, *(value for mode in MODES for value in geometry.get(mode, ("", "", ""))[:3]),
                                 ink, *bests, pixel_hash])
        sizes[str(size)] = {"simulated_vertical_bounds": [low, high], "pixel_tiers": dict(sorted(tiers.items())),
                            "length_reference_differences": unresolved,
                            "upstream_vs_no_rule_geometry_differences": geometry_disagreements,
                            "upstream_vs_no_rule_pixel_differences": upstream_pixel_disagreements,
                            "context_surface_side_ink_touch": edge_touch,
                            "budgets": {str(budget): dict(sorted(counts.items())) for budget, counts in margins.items()}}
    return sizes, output.getvalue().encode("utf8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group(required=True)
    sources.add_argument("--archive", type=Path)
    sources.add_argument("--fetch", action="store_true")
    parser.add_argument("--wheel", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    if args.wheel:
        sys.path.insert(0, str(args.wheel.resolve()))
    before, _manifest = iso.check_baseline()
    corpus, corpus_stats = fixtures.load_title_corpus()
    samples, _selection = fixtures.select_samples(corpus)
    iso.require(samples == fixtures.read_samples(), "Holdout manifest differs")
    iso.require(all(sample["definition_source"] for sample in samples), "Holdout lacks unit definition")
    all_text = [row.text for row in corpus]
    titles = [row["text"] for row in samples]
    blobs = {"noto": (p.FONT_DIR / "NotoSerifCJKsc-Bold.otf").read_bytes(),
             "upstream": ctx.load_source(args.archive)}
    cmaps = {name: cmap(blob) for name, blob in blobs.items()}
    experiment_chars = set("A0123456789" + "".join(titles))
    subset_chars = experiment_chars & cmaps["upstream"]
    with patch.dict(ctx.TIERS, TIERS):
        blobs.update(ctx.build_faces(blobs["upstream"], subset_chars))
    alphabets = {name: values & experiment_chars for name, values in cmaps.items()}
    alphabets["subset"] = subset_chars
    _samples, _alphabet, archived = ctx.experiment_samples()

    with os.add_dll_directory(str(p.BIN)):
        sdl, ttf = ctx.bind_game(p.GAME)
        iso.require(ttf.TTF_Init() == 0, "SDL_ttf init failed")
        try:
            sizes, data = measure(sdl, ttf, blobs, samples, alphabets, archived)
        finally:
            ttf.TTF_Quit()
    iso.require(iso.check_baseline()[0] == before, "Baseline changed")
    summary = {"build": 25892462, "live": False, "sample_count": len(samples), "tiers": TIERS,
               "sample_manifest_sha256": p.sha(fixtures.SAMPLE_PATH), "corpus_digest": corpus_stats["input_manifest_digest_sha256"],
               "noto_sha256": ctx.sha(blobs["noto"]), "smiley_sha256": ctx.sha(blobs["upstream"]),
               "coverage": {name: {"frozen": coverage(titles, values), "corpus": coverage(all_text, values)}
                            for name, values in cmaps.items()},
               "generated_subset_codepoints": len(subset_chars), "sizes": sizes}
    outputs = {"d1-real-results.csv": data, "d1-real-summary.json": (json.dumps(summary, indent=2) + "\n").encode("utf8")}
    for name, content in outputs.items():
        destination = HERE / name
        iso.require(not destination.is_symlink(), f"Unexpected output symlink: {name}")
        if args.record:
            destination.write_bytes(content)
        else:
            iso.require(destination.read_bytes() == content, f"Archived result differs: {name}")
        print(name, ctx.sha(content))


if __name__ == "__main__":
    main()
