"""Finite text-only count grid, including overshoots of the highest threshold."""
from pathlib import Path
from types import SimpleNamespace

from d2_cases import COUNTED, presenters, scenario_inputs

MAX_DISPLAY_COUNT = 999


def count_samples(game: Path, dictionary: dict) -> list[dict]:
    """Use real bonus thresholds with every one-, two- and three-digit count.
    A threshold need not cap a counter. The range is a layout test boundary.
    """
    game = Path(game)
    describe = presenters(game, dictionary)["bonus_objective_sub_text"]
    thresholds = {}
    for _, _, _, _, rows in scenario_inputs(game / "_packages"):
        for _, row in rows:
            model = row["model"]
            if not row["primary"] and model["type"] in COUNTED:
                thresholds.setdefault(model["type"], set()).add(model["num"])
    samples = {}
    for kind, limits in sorted(thresholds.items()):
        for threshold in sorted(limits):
            model = SimpleNamespace(type=kind, num=threshold)
            objective = SimpleNamespace(primary=False, model=model)
            for current in range(MAX_DISPLAY_COUNT + 1):
                model._count = current
                name = describe(objective)
                if not name or name.startswith("ERR:"):
                    raise ValueError(f"Missing count description for {kind} {threshold} {current}")
                samples[name] = dict(panel="description", name=name, suffix="", value="",
                                     description="", strike=False, phase="count_grid",
                                     model=kind, threshold=threshold, count=current)
    return list(samples.values())
