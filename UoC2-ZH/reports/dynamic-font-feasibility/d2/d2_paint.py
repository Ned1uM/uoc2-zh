"""Repaint D2 strings on the mounted Scratch path, including negative bearings."""
import ctypes as ct
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

from d2_metrics import FIELDS, Raster, pixels

STAGE = Path(__file__).resolve().parents[1] / "stage2"
if str(STAGE) not in sys.path:
    sys.path.insert(0, str(STAGE))

import d1_langguard as guard
import d1_paint as paint
from d1_paint import require


def _styles(rt, paths):
    # Raw YAML lacks the schema's normal-weight default for the description.
    with patch.dict(sys.modules), patch.object(guard, "probe", rt.p, create=True):
        schema = guard.isolated("uoc2/constants", {
            "tools.data_validation": guard.validation_module(),
            "tools.yaml_": NS(yaml_load=guard.unexpected), "os.path": NS(join=os.path.join)})
        objective = schema.objective_sheet_schema(rt.iso.load_style(paths, "objective.yml")[1])
        score = schema.score_sheet_schema(rt.iso.load_style(paths, "score.yml")[1])
    return {panel: getattr(score if panel == "score" else objective, field.style)
            for panel, field in FIELDS.items()}


def _samples(rows, selected):
    # Include every selected run, even supplementary examples outside the stock tables.
    names = {panel: set() for panel in FIELDS}
    for row in rows:
        names[row["panel"]].add(row["name"])
    for panel, pool in names.items():
        controls = {"50", "20", "100%", "+25%", "-/50", "50/50", "布拉格", "阿纳帕"}
        free = pool - set(selected[panel])
        for subset in (free, {s for s in pool if s.startswith("Destroy ")},
                        {s for s in pool if s.startswith("Keep ")}):
            if subset:
                ordered = sorted(subset, key=lambda s: (len(s), s))
                controls.update((ordered[0], ordered[-1]))
        yield panel, sorted(controls | set(selected[panel]))


def _space_advance(ttf, handle):
    advance = ct.c_int()
    require(ttf.TTF_GlyphMetrics(handle, ord(" "), None, None, None, None, ct.byref(advance)) == 0,
            "Cannot measure the Scratch space")
    return advance.value


def _check(draw, raster, panel, style, scale, texts, goals):
    field = FIELDS[panel]
    px = pixels(field.base, scale)
    advance = _space_advance(raster.rt.ttf, raster._font(panel, px, False))
    prefixed, deltas, placed = [], [], []
    for text in texts:
        nominal = raster.width(panel, px, text)
        record, _ = draw(style, text, scale, (800, 64))
        reason = f"{panel}/{scale} {text!r}"
        require(not record["missing"] and record["font"] == field.filename and record["px"] == px,
                f"Scratch glyph, face or size mismatch for {reason}")
        prefix = record["prefixed_space"]
        require(prefix == (record["bearing"] < 0), f"Unexpected Scratch prefix for {reason}")
        expected = " " + text if prefix else text
        raw = record["raw_size"][0]
        require(raw == raster.width(panel, px, expected), f"Unexpected paint input for {reason}")
        skip = advance + record["bearing"] if prefix else 0
        delta = raw - skip - nominal
        placed_delta = record["painted_rect"][2] - nominal
        require(record["rect"]["w"] == nominal and placed_delta == 0,
                f"Scratch extents no longer match SDL_ttf for {reason}")
        deltas.append(delta)
        placed.append(placed_delta)
        if prefix:
            mask = raster.bitmap(panel, px, expected)
            outside = sum(sum(bool(b) for b in row[:skip] + row[skip+nominal:]) for row in mask)
            occupied = sum(len(row) - row.count(0) for row in mask)
            require(not outside and occupied == record["ink"]["pixels"],
                    f"Scratch clipped prefixed ink at {reason}: {outside} pixels outside")
            prefixed.append(dict(name=text, selected=text in goals, minx=record["bearing"],
                                 nominal=nominal, raw=raw, skipped=skip,
                                 delta=delta, outside_pixels=outside))
            require(skip >= 0 and abs(delta) <= 2, f"Scratch prefix bypassed shaping at {reason}: {delta}px")
    return dict(px=px, draws=len(texts), selected=len(goals), prefixed_space=len(prefixed),
                max_abs_draw_delta=max(map(abs, deltas)), max_abs_placement_delta=max(map(abs, placed)),
                prefix_cases=prefixed)


def verify(rt, paths, rows, selected):
    """Validate single run widths, without simulating screen positions or gameplay."""
    styles = _styles(rt, paths)
    files = {p: Path(paths.font_dir_abs(field.filename)) for p, field in FIELDS.items()}
    result = {}
    with paint.painter(rt, paths) as draw, Raster(rt, files) as raster:
        for panel, texts in _samples(rows, selected):
            result[panel] = {str(scale): _check(draw, raster, panel, styles[panel], scale,
                                                texts, selected[panel])
                             for scale in (100, 150, 200)}
    return result
