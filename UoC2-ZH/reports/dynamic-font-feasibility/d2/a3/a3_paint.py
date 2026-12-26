"""Native Alpha 3 paint checks with the Alpha 2 side and Alpha 1 body probes."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
for directory in (HERE, HERE.parent, HERE.parent / "a2", HERE.parents[1] / "stage2"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import a3_mount
import d2_cases
from d1_paint import require
from d2_counts import MAX_DISPLAY_COUNT, count_samples
from d2_metrics import FIELDS as ORIGINAL


def _private(path):
    # Keep the historic probes' globals unchanged even during a failed replay.
    spec = spec_from_file_location("_a3_" + path.stem, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _check_mount(rt, paths, fields):
    require(fields.keys() == ORIGINAL.keys(), "Expected four body fields")
    files = {}
    for panel, field in fields.items():
        old = ORIGINAL[panel]
        sheet = "score" if panel == "score" else "objective"
        family = a3_mount.D2[sheet + "." + old.style]
        name = a3_mount.filename(family)
        require((field.family, field.filename, field.style, field.base, field.weight) ==
                (family, name, old.style, old.base, old.weight), f"Wrong Alpha 3 body style: {panel}")
        files[family] = Path(paths.font_dir_abs(name)).resolve(strict=True)
    require(set(files) == set(a3_mount.FAMILIES) and len(set(files.values())) == 4,
            "The six sheet styles must resolve to four distinct faces")
    require(all(paths.font_dir_abs("UoC2D2" + retired + ".ttf") is None
                for retired in a3_mount.RETIRED), "Legacy D2 face still mounted")
    for sheet, padding in (("objective", 8), ("score", 12)):
        _, raw = rt.iso.load_style(paths, sheet + ".yml")
        require(raw["side_padding"] == padding, f"Unexpected {sheet} padding")
        for slot, family in a3_mount.D2.items():
            section, prop = slot.split(".")
            if section == sheet:
                require(raw[prop]["font_family"] == family, f"Unexpected family at {slot}")


def _descriptions(rt, paths, rows):
    """Replay every observed line, all template examples and numeric boundaries."""
    path = Path(paths.join_abs("localization", "chi", "strings.yml", package=None))
    raw = d2_cases.pinned(path, d2_cases.YAML_SHA256)
    words = rt.p.yaml.load(raw, Loader=rt.p.yaml.CSafeLoader)
    names = {r["name"] for r in rows if r["panel"] == "description"}
    require(names and names == {r["description"] for r in rows if r["panel"] == "bonus" and r["description"]},
            "Expected the original bonus rows and their separate descriptions")
    for examples in d2_cases.description_samples(words).values():
        names.update(examples)
    grid = count_samples(rt.p.GAME, words)
    require(len(grid) == 32000 and MAX_DISPLAY_COUNT == 999, "Changed count coverage")
    for item in grid:
        n = item["threshold"]
        if item["count"] in (0, 1, 9, 10, 99, 100, MAX_DISPLAY_COUNT, n-1, n, n+1):
            names.add(item["name"])
    return names


def verify(rt, paths, rows, selected, fields):
    """Return (shared, native_paint). The separate raster pass checks every count."""
    _check_mount(rt, paths, fields)
    side = _private(HERE.parent / "a2/a2_sidepaint.py")
    side.a2_mount = a3_mount
    shared = side.verify(rt, paths, rows)

    body = _private(HERE.parent / "d2_paint.py")
    body.FIELDS = fields
    descriptions = _descriptions(rt, paths, rows)
    # Preserve the meaning of 'selected': only targeted strings actually drawn.
    goals = dict(selected, description={k: v for k, v in selected["description"].items() if k in descriptions})
    original_samples = body._samples

    def samples(records, targets):
        for panel, texts in original_samples(records, targets):
            if panel == "description":
                texts = sorted(descriptions.union(texts))
            yield panel, texts

    body._samples = samples
    return shared, body.verify(rt, paths, rows, goals)
