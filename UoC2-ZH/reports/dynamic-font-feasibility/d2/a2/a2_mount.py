"""Use Alpha 1's five-state cold load with Alpha 2's six sheet styles."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = {
    "objective.objective_font": "UoC2D2Obj2",
    "objective.bonus_name_font": "UoC2D2Bonus2",
    "objective.bonus_description_font": "UoC2D2Desc1",
    "objective.subtitle_font": "UoC2D2Turn2",
    "score.objective_font": "UoC2D2Score2",
    "score.objective_font_turns": "UoC2D2Time2",
}
FAMILIES = tuple(D2.values())


def filename(family):
    weight = "Regular" if family in ("UoC2D2Desc1", "UoC2D2Time2") else "Bold"
    return f"{family}-{weight}.ttf"


def _adapter():
    # The old verifier reads its edition constants from its module namespace.
    # A private module keeps any concurrent import of d2_isolation unchanged.
    spec = spec_from_file_location("_a2_isolation", HERE.parent / "d2_isolation.py")
    engine = module_from_spec(spec)
    spec.loader.exec_module(engine)
    # STAGE and RELEASE were resolved relative to the original file. Only local
    # patches and temporary scratch space belong in the new edition directory.
    engine.HERE = HERE
    engine.D2 = D2.copy()
    engine.FAMILIES = FAMILIES
    engine.filename = filename
    return engine


_engine = _adapter()
RELEASE = _engine.RELEASE


def verify(game: Path, base_zip: Path, d1_zip: Path, fonts: dict[str, bytes], *, on_mounted=None) -> dict:
    """Check the D1 pair plus exactly six D2 fonts, then withdraw in reverse order."""
    if set(fonts) != set(FAMILIES) or not all(isinstance(b, bytes) and b for b in fonts.values()):
        raise ValueError("Supply the six nonempty D2 Alpha 2 font byte strings")
    return _engine.verify(game, base_zip, d1_zip, fonts, on_mounted=on_mounted)
