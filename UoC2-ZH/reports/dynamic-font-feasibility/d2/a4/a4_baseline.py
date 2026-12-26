"""Recover the four byte-exact Alpha 3 references without building Alpha 2."""
import csv
from io import StringIO
import json
from pathlib import Path
import sys

A3 = Path(__file__).resolve().parents[1] / "a3"
if str(A3) not in sys.path:
    sys.path.insert(0, str(A3))
import a3_type as prior
import d2_run as one
from d2_report import LABELS
from d2_metrics import Raster, SCALES, pixels


REPORT_SHA256 = "ae510b7b3dee517e3b934794d790df957ab8aea77e16e2ed48f06be37ce9b003"
WIDTHS_SHA256 = "8359de045d65af1ffc2d31d9f63111da9eb753c8dad9c377562b2c8202d3e69b"


def load() -> dict:
    report = json.loads(one.corpus.pinned(A3 / "a3.json", REPORT_SHA256))
    one.corpus.pinned(A3 / "a3-widths.csv", WIDTHS_SHA256)
    return report


def _title_limits():
    # The archived CSV includes the tightest state for every selected title,
    # and every state for the ten focus titles. A3 used A2 side-run advances.
    panels = {LABELS[p]: p for p in ("primary", "score")}
    limits = {p: {} for p in panels.values()}
    raw = one.corpus.pinned(A3 / "a3-widths.csv", WIDTHS_SHA256)
    for row in csv.DictReader(StringIO(raw.decode("utf-8-sig"))):
        panel = panels.get(row["字段"])
        if not panel:
            continue
        name = row["正文"]
        side = int(row["A2总宽"]) - int(row["A2正文宽"])
        limit = int(row["A3可用"]) - side - prior.margin(panel, name)
        if int(row["原正文宽"]) > limit:
            limits[panel][name] = min(limit, limits[panel].get(name, limit))
    return {p: dict(sorted(names.items())) for p, names in limits.items()}


def _rebuild(rt, files, rows, extra, report, wheel):
    one.corpus.pinned(wheel, report["wheel_sha256"])
    one.d1.load_fonttools(wheel)
    with Raster(rt, files) as raster:
        # Bonus rows and generated descriptions have no deadline or score run.
        chosen = prior.select(raster, [r for r in rows if r["panel"] in ("bonus", "description")] + extra)
        chosen.update(_title_limits())
        padded = {}
        for panel, field in prior.FIELDS.items():
            if len(chosen[panel]) != report["widths"][panel]["selected_names"]:
                raise ValueError(f"Changed Alpha 3 selection: {panel}")
            padded[panel] = sorted(name for name in chosen[panel] if any(
                raster.padded(field.weight, pixels(field.base, scale), name) for scale in SCALES))

    fonts = {}
    for panel, field in prior.FIELDS.items():
        source = files[field.weight]
        if panel == "description":
            # The unchanged Alpha 1 description forms the body of the shared
            # Alpha 3 face. Only the deadline positioning and identity change.
            original = one.d2_font.build_font(source, one.d2_font.DESCRIPTION, chosen[panel],
                                              pixels(field.base, 150), wheel, padded=padded[panel])
            with one.d2_font.serif._open(original) as face:
                prior.a2_suffix.install(face, prior._labels(rows, "score"))
                prior.a3_identity.rename(face, field.family)
                fonts[panel] = one.d2_font.serif._save(face)
        else:
            compiler = prior._compiler(panel, rows)
            fonts[panel] = compiler.titles(rt, source, panel, chosen[panel], padded[panel])
    return fonts


def reference_files(rt, work, rows, extra, cache=None, *, wheel=None) -> dict[str, Path]:
    """Stage verified bytes in the caller's disposable work tree. Never write to the cache."""
    report = load()
    files = {"Bold": rt.p.FONT_DIR / "NotoSerifCJKsc-Bold.otf",
             "Regular": rt.p.FONT_DIR / "NotoSerifCJKsc-Regular.otf",
             "Sans": rt.p.FONT_DIR / "NotoSansCJKsc-Bold.otf"}
    if cache is None:
        fonts = _rebuild(rt, files, rows, extra, report, wheel if wheel is not None else one.WHEEL)
    else:
        fonts = {p: (cache / field.filename).read_bytes() for p, field in prior.FIELDS.items()}
    for panel in prior.FIELDS:
        if one.digest(fonts[panel]) != report["fonts"][panel]["sha256"]:
            raise ValueError(f"Changed Alpha 3 face: {panel}")
    folder = work / "alpha3"
    folder.mkdir()
    for panel, field in prior.FIELDS.items():
        path = folder / field.filename
        path.write_bytes(fonts[panel])
        files["old_" + panel] = path
    for alias, panel in prior.SHARED.items():
        files["old_" + alias] = files["old_" + panel]
    return files
