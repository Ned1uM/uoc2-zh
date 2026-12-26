"""Verify that the shared score font leaves every stock map legend row intact."""
from hashlib import sha256
import importlib.util
import marshal
from pathlib import Path
import sys

D2 = Path(__file__).resolve().parents[1]
if str(D2) not in sys.path:
    sys.path.insert(0, str(D2))

from d2_cases import DEFAULT_GAME, descendants, pinned, yaml
from d2_metrics import SCALES, pixels


INPUTS = {
    "lib/uoc2/common/sheets/legend_sheet.pyc": "acf8273e1ba91841804b313ecd74c5b52f413a4afe9308bd0d8b3f0d3c10f0b5",
    "lib/tools/map/terrain_types.pyc": "3ff365a57dfbfb6db5e73c231c3017be67962272433e4f7c5cd7029980b13550",
    "_packages/base/config/terrain/terrain.yml": "97298ae3aa1cf279a3f637acf3a19e933aa8497953f728653b286dfb9eee44f3",
    "_packages/base/config/ui/sheets/score.yml": "203a8bdc31e1b9d1606fdd37e2eb35bff0d747fb620c1180190491062f9ac455",
}


def _views(game):
    source = {Path(path).name: pinned(game / path, digest) for path, digest in INPUTS.items()}
    data = source["legend_sheet.pyc"]
    if data[:4] != importlib.util.MAGIC_NUMBER:
        raise ValueError("Legend probe requires the game's Python version")
    methods = {c.co_qualname: c for c in descendants(marshal.loads(data[16:]))}
    # Read only the labels used by the two SCORE.objective_font drawing paths.
    # The heading and view subtitle use other unchanged styles.
    render = methods["_render_legend_sheet"]
    if any("objective_font" not in c.co_names or "objective_font_turns" in c.co_names
           for c in (render, methods["_group"])):
        raise ValueError("Legend font routing changed")
    score = yaml.safe_load(source["score.yml"])
    font = score["objective_font"]
    if font["font_weight"] != "bold" or font["font_size"] != 15 or score["side_padding"] != 12:
        raise ValueError("Score and legend no longer match the measured geometry")

    # Native lines 111–116 exclude sea tiles and show two terrain columns.
    terrain = yaml.safe_load(source["terrain.yml"])
    tiles = [k for k in terrain["types"] if k not in terrain["special"]["sea_types"]]
    if len(tiles) != 12:
        raise ValueError("Unexpected paired terrain count")

    # The pinned presenter defines these nine groups in this order at lines
    # 149–210. Each (name, dname) references one text and up to two images.
    groups = [v for v in render.co_consts if isinstance(v, tuple) and v and isinstance(v[0], tuple)]
    transit, movement, weather, features, hubs, edges, supply, bridges, deployment = groups

    def labels(prefix, *sections):
        return [prefix + "_" + name for section in sections for name, _ in section]

    supply_view = labels("id_supply_legend", transit, hubs, supply)
    return {
        "terrain": (["id_terrain_" + key for key in tiles] + labels("id_terrain", features)
                    + labels("id_hexside", edges, bridges)),
        "movement": labels("id_movement_legend", movement),
        "weather": labels("id_weather_legend", weather),
        "supply": supply_view,
        "edit_supply": supply_view,
        "enemy_supply": supply_view,
        "deploy_supply": supply_view + labels("id_supply_legend", deployment),
    }


def verify(raster, dictionary) -> dict:
    views = _views(DEFAULT_GAME)
    keys = sorted({key for group in views.values() for key in group})
    if len(keys) != 40 or any(not isinstance(dictionary.get(key), str) or not dictionary[key] for key in keys):
        raise ValueError("Missing stock legend strings")
    checks = {}
    for scale in SCALES:
        size = pixels(15, scale)
        digest = sha256()
        missing = raster.missing("score", size, set("".join(dictionary[k] for k in keys)))
        if missing:
            raise ValueError(f"Missing legend glyphs: {missing!r}")
        for key in keys:
            text = dictionary[key]
            before = raster.stats("Bold", size, text)
            after = raster.stats("score", size, text)
            if before != after:
                raise ValueError(f"Legend changed at {scale}%: {key} {text!r}")
            digest.update(key.encode("utf8") + b"\0" + text.encode("utf8") + b"\0" + before[2])
        checks[str(scale)] = dict(px=size, unchanged=len(keys), label_mask_sha256=digest.hexdigest())
    return dict(source_sha256=INPUTS, field="score.objective_font", unique_keys=len(keys),
                view_rows={view: len(group) for view, group in views.items()}, scales=checks)
