"""Use Alpha 2's exact placed ink masks with the Alpha 3 objective margins."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIMITS_150 = {"primary_name_turn": 6, "score_name_turn": 3,
              "score_turn_value": 5, "score_points_value": 5}


def _adapter():
    # Keep the historical verifier's own globals unchanged for baseline comparisons.
    spec = spec_from_file_location("_a3_ink", HERE.parent / "a2/a2_gaps.py")
    engine = module_from_spec(spec)
    spec.loader.exec_module(engine)
    return engine


_engine = _adapter()
_base_budget = _engine.budget


def budget(panel, scale):
    room = _base_budget(panel, scale)
    if panel == "score":
        return room
    return room + 2 * (_engine.pixels(12, scale) - _engine.pixels(8, scale))


_engine.budget = budget


def verify(raster, rows):
    """Measure all six adjacent pairs, then enforce stricter minima at UI 150%."""
    result = _engine.verify(raster, rows)
    for pair, floor in LIMITS_150.items():
        stats = result["150"][pair]
        stats["required"] = max(stats["required"], floor)
        if stats["minimum"] < stats["required"]:
            raise ValueError(f"Insufficient ink gap {pair} at 150%: {stats['minimum']}px, "
                             f"need {stats['required']}px for {stats['example']!r}")
    return result
