"""Alpha 3 cold load. Six styles share four faces and only objective padding changes."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = {
    "objective.objective_font": "UoC2D2Obj3",
    "objective.bonus_name_font": "UoC2D2Bonus3",
    "objective.bonus_description_font": "UoC2D2Info3",
    "objective.subtitle_font": "UoC2D2Obj3",
    "score.objective_font": "UoC2D2Score3",
    "score.objective_font_turns": "UoC2D2Info3",
}
FAMILIES = tuple(dict.fromkeys(D2.values()))
PADDING = 8
RETIRED = ("Obj1-Bold", "Bonus1-Bold", "Desc1-Regular", "Score1-Bold", "Obj2-Bold",
           "Bonus2-Bold", "Turn2-Bold", "Score2-Bold", "Time2-Regular")


def filename(family):
    weight = "Regular" if family == "UoC2D2Info3" else "Bold"
    return f"{family}-{weight}.ttf"


def _check_fonts(fonts):
    if set(fonts) != set(FAMILIES) or not all(isinstance(b, bytes) and b for b in fonts.values()):
        raise ValueError("Supply the four nonempty D2 Alpha 3 font byte strings")


def _extensions(fonts):
    # As in Alpha 1, match exact patch text before the native YAML parser sees it.
    # In particular, duplicate keys must not disappear into a parsed dictionary.
    _check_fonts(fonts)
    entries = {"assets/fonts/" + filename(name): fonts[name] for name in FAMILIES}
    for sheet in ("objective", "score"):
        name = sheet + ".patch.yml"
        raw = (HERE / name).read_bytes()
        expected = "".join(f"{key.split('.')[1]}:\n  font_family: {family}\n"
                           for key, family in D2.items() if key.startswith(sheet + "."))
        if sheet == "objective":
            expected += f"side_padding: {PADDING}\n"
        if raw.decode("utf8").replace("\r\n", "\n") != expected:
            raise ValueError(f"Unexpected fields in {name}")
        entries[_engine.SHEETS + name] = raw
    return entries


def _adapter():
    # Keep the historical editions and their import namespaces untouched.
    spec = spec_from_file_location("_a3_isolation", HERE.parent / "d2_isolation.py")
    engine = module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.HERE = HERE
    engine.D2 = D2.copy()
    engine.FAMILIES = FAMILIES
    engine.filename = filename
    engine._extensions = _extensions
    check_config, read_state = engine._check_config, engine._state

    def check(raw, original, fields):
        engine._require(original["objective"]["side_padding"] == 12, "Unexpected base padding")
        if fields == engine.D1 | D2:
            # Let the original strict comparison validate every other field.
            original = original | {"objective": original["objective"] | {"side_padding": PADDING}}
        check_config(raw, original, fields)

    def state(*args, **kwargs):
        report, paths, raw, resolved = read_state(*args, **kwargs)
        report["objective_side_padding"] = raw["objective"]["side_padding"]
        for suffix in RETIRED:
            engine._require(paths.font_dir_abs(f"UoC2D2{suffix}.ttf") is None,
                            f"Retired D2 face remains visible: {suffix}")
        return report, paths, raw, resolved

    engine._check_config = check
    engine._state = state
    return engine


_engine = _adapter()
RELEASE = _engine.RELEASE


def verify(game: Path, base_zip: Path, d1_zip: Path, fonts: dict[str, bytes], *, on_mounted=None) -> dict:
    """Check six bindings, one geometry change and both levels of withdrawal."""
    _check_fonts(fonts)
    report = _engine.verify(game, base_zip, d1_zip, fonts, on_mounted=on_mounted)
    report["sheet_changes"].append("objective.side_padding")
    return report
