"""Rebuild D2 Alpha 1 inside an isolated, disposable resource tree."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import d2_cases as corpus
import d2_font
from d2_inventory import inventory
import d2_isolation as isolation
from d2_metrics import FIELDS, Raster, coverage, pixels, split_descriptions, targets
from d2_replay import d1, roster, replay, require
from d2_vertical import counted_pairs, vertical
from d2_controls import controls

HERE = Path(__file__).resolve().parent
GAME = corpus.DEFAULT_GAME
ZIP = isolation.RELEASE / "enhanced-v1.0.0-rc.1/UoC2-ZH-Enhanced-v1.0.0-rc.1.zip"
WHEEL = HERE.parents[4] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"
WHEEL_SHA = "84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a"
INPUTS = {
    "assets/fonts/NotoSerifCJKsc-Regular.otf": d2_font.REGULAR_SHA256,
    "assets/fonts/NotoSansCJKsc-Bold.otf": "9cd6c106d54cec938405ae19388cb4bc685ad2ff0270d03358bf61aa67e1ccb9",
    "config/ui/sheets/score.yml": "203a8bdc31e1b9d1606fdd37e2eb35bff0d747fb620c1180190491062f9ac455",
    "config/ui/css/sheet.css": "857c700bec26d42e9ffa396e2d31bfb9c94b59fceb52aa2a8e73a392fa840336",
}
CONTROLS = ("10", "20", "30", "50", "100", "0/20", "50/50", "-/50", "+25%", "100%", "布拉格",
            "塔曼", "胜利", "失败", "总计", "额外目标", "Buffs", "第72师第266步兵团",
            "战俘数至少 135（当前：1000）", "战俘数至少 135（当前：019）", "战俘数至少 134（当前：135）")


def digest(raw):
    return sha256(raw).hexdigest()


def samples(base_zip):
    from d2_counts import count_samples
    dictionary = corpus.load_dictionary(base_zip)
    cases = corpus.cases(GAME, dictionary)
    audit = inventory(GAME, cases)
    rows = list(split_descriptions(cases))
    templates = corpus.description_samples(dictionary)
    extra = [dict(panel="description", name=text, suffix="", value="", strike=False)
             for texts in templates.values() for text in texts]
    counted = count_samples(GAME, dictionary)
    audit.update(template_keys=len(templates), template_samples=len(extra), counted_samples=len(counted),
                 lines=len(rows))
    return cases, rows, extra + counted, audit


def build(rt, rows, wheel):
    originals = {"Bold": rt.p.FONT_DIR / "NotoSerifCJKsc-Bold.otf",
                 "Regular": rt.p.FONT_DIR / "NotoSerifCJKsc-Regular.otf",
                 "Sans": rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf"}
    with Raster(rt, originals) as raster:
        selected = targets(raster, rows)
        padded = {p: sorted(s for s in selected[p]
                            if any(raster.padded(info.weight, pixels(info.base, k), s) for k in (100, 150, 200)))
                  for p, info in FIELDS.items()}
    print("Selected names by field:", {p: len(t) for p, t in selected.items()}, "padding:", padded)
    fonts = {}
    for panel in ("primary", "score", "bonus", "description"):
        field = FIELDS[panel]
        source = originals[field.weight]
        blob = d2_font.build_font(source, field.family, selected[panel], pixels(field.base, 150),
                                  wheel, padded=padded[panel])
        fonts[field.family] = blob
        print("Built", panel, len(blob), digest(blob)[:12])
    return originals, fonts, selected, padded


def run(base_zip, wheel):
    for path, sha in INPUTS.items():
        corpus.pinned(GAME / "_packages/base" / path, sha)
    corpus.pinned(wheel, WHEEL_SHA)
    d1.load_fonttools(wheel)
    cases, rows, extra, audit = samples(base_zip)
    report = dict(prototype="D2 Alpha 1", live_game_tested=False, reference_scale=150, inventory=audit,
                  wheel_sha256=WHEEL_SHA)
    print("Verified inventory:", audit)
    report["controls"] = controls(corpus.load_dictionary(base_zip), cases)
    output = {}
    with d1.paint.scratch_space() as work, roster.isolated_runtime(work, roster.historical()), d1.paint.runtime() as rt:
        originals, fonts, selected, padded = build(rt, rows + extra, wheel)
        report["scratch_space_prefix"] = padded

        def mounted(paths, unit):
            # Measure the actual files chosen by the package loader, not another copy.
            from d2_paint import verify
            from d2_identity import validate
            from d2_report import analyze
            from d2_board import board
            files = dict(originals)
            report["fonts"] = {}
            for panel, field in FIELDS.items():
                files[panel] = Path(paths.font_dir_abs(field.filename))
                blob = fonts[field.family]
                require(files[panel].read_bytes() == blob, f"Wrong mounted font: {panel}")
                report["fonts"][panel] = validate(originals[field.weight], blob, field.family)
            print("Verified four mounted font identities")
            with Raster(rt, files) as raster:
                report["pixels"] = coverage(raster, rows + extra, selected, CONTROLS, padded)
                report["widths"], output["d2-widths.csv"] = analyze(raster, rows, extra, selected)
                print("Width and raster checks passed")
                pairs = counted_pairs(cases, extra)
                report["vertical"] = check = vertical(raster, cases + pairs)
                require(not check["scales"]["150"]["after_overlap"] and
                        all(not any(s[k] for k in ("new_contact", "new_overlap", "increased_existing_overlap"))
                            for s in check["scales"].values()), "New or unresolved two-line collision")
                print("Verified", check["unique_pairs"], "bonus title/description pairs")
                output["d2-comparison.png"] = board(raster, cases)
            report["native_paint"] = verify(rt, paths, rows, selected)
            print("Native paint checked. Replaying D1 while D2 is mounted.")
            report["d1"] = replay(rt, work, base_zip, paths, unit)

        report["isolation"] = isolation.verify(GAME, base_zip, ZIP, fonts, on_mounted=mounted)
    report["artifacts_sha256"] = {name: digest(raw) for name, raw in output.items()}
    output["d2-a1.json"] = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=corpus.DEFAULT_ARCHIVE, help="Paired v1.5.3 ZIP in release tree")
    parser.add_argument("--wheel", type=Path, default=WHEEL, help="Local, pinned FontTools wheel")
    parser.add_argument("--record", action="store_true", help="Write evidence only after all checks pass")
    args = parser.parse_args()
    evidence = run(args.base.resolve(), args.wheel.resolve())
    for name, data in evidence.items():
        path = HERE / name
        if args.record:
            path.write_bytes(data)
        require(path.read_bytes() == data, f"Rebuilt evidence differs: {name}")
        print(name, digest(data))
    print("Verified D2 Alpha 1 offline. No launch or installation.")
