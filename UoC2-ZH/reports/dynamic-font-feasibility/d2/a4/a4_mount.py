"""Alpha 4 cold load. Eight styles share four faces across two narrower margins."""
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
D2 = {
    "objective.objective_font": "UoC2D2Obj4",
    "objective.bonus_name_font": "UoC2D2Bonus4",
    "objective.bonus_description_font": "UoC2D2Info4",
    "objective.subtitle_font": "UoC2D2Obj4",
    "objective.title_font": "UoC2D2Score4",
    "score.objective_font": "UoC2D2Score4",
    "score.objective_font_turns": "UoC2D2Info4",
    "score.title_font": "UoC2D2Score4",
}
FAMILIES = tuple(dict.fromkeys(D2.values()))
PADDING = 8
SCORE_PADDING = 8
PADDINGS = {"objective": PADDING, "score": SCORE_PADDING}
RETIRED = ("Obj1-Bold", "Bonus1-Bold", "Desc1-Regular", "Score1-Bold", "Obj2-Bold",
           "Bonus2-Bold", "Turn2-Bold", "Score2-Bold", "Time2-Regular",
           "Obj3-Bold", "Bonus3-Bold", "Info3-Regular", "Score3-Bold")


def filename(family):
    weight = "Regular" if family == "UoC2D2Info4" else "Bold"
    return f"{family}-{weight}.ttf"


def _check_fonts(fonts):
    if set(fonts) != set(FAMILIES) or not all(isinstance(b, bytes) and b for b in fonts.values()):
        raise ValueError("Supply the four nonempty D2 Alpha 4 font byte strings")


def _extensions(fonts):
    # Check the exact YAML before a dictionary parser can discard duplicate keys.
    _check_fonts(fonts)
    entries = {"assets/fonts/" + filename(name): fonts[name] for name in FAMILIES}
    for sheet, padding in PADDINGS.items():
        name = sheet + ".patch.yml"
        raw = (HERE / name).read_bytes()
        expected = "".join(f"{key.split('.')[1]}:\n  font_family: {family}\n"
                           for key, family in D2.items() if key.startswith(sheet + "."))
        expected += f"side_padding: {padding}\n"
        if raw.decode("utf8").replace("\r\n", "\n") != expected:
            raise ValueError(f"Unexpected fields in {name}")
        entries[_engine.SHEETS + name] = raw
    return entries


def _adapter():
    # Isolate edition-specific globals. The archived loaders remain reproducible.
    spec = spec_from_file_location("_a4_isolation", HERE.parent / "d2_isolation.py")
    engine = module_from_spec(spec)
    spec.loader.exec_module(engine)
    engine.HERE = HERE
    engine.D2 = D2.copy()
    engine.FAMILIES = FAMILIES
    engine.filename = filename
    engine._extensions = _extensions
    check_config, read_state = engine._check_config, engine._state

    def check(raw, original, fields):
        engine._require(all(original[sheet]["side_padding"] == 12 for sheet in PADDINGS),
                        "Unexpected base padding")
        if fields == engine.D1 | D2:
            original = original | {sheet: original[sheet] | {"side_padding": padding}
                                   for sheet, padding in PADDINGS.items()}
        check_config(raw, original, fields)

    def state(rt, *args, **kwargs):
        report, paths, raw, resolved = read_state(rt, *args, **kwargs)
        # These headers use per-sheet styles. Never replace shared window CSS.
        css = paths.join_abs("config", "ui", "css", "sheet.css", package=None)
        localized = paths.join_abs("config", "ui", "css", "sheet_chi.css", package=None)
        engine._require(css and Path(css) == rt.p.BASE / "config/ui/css/sheet.css" and not localized,
                        "Unexpected shared Sheet CSS override")
        for sheet in PADDINGS:
            report[sheet + "_side_padding"] = raw[sheet]["side_padding"]
        for suffix in RETIRED:
            engine._require(paths.font_dir_abs(f"UoC2D2{suffix}.ttf") is None,
                            f"Retired D2 face remains visible: {suffix}")
        return report, paths, raw, resolved

    engine._check_config = check
    engine._state = state
    return engine


_engine = _adapter()
RELEASE = _engine.RELEASE
D1_ZIP = RELEASE / "enhanced-v1.0.0/UoC2-ZH-Enhanced-v1.0.0.zip"


def _stable_pair():
    # The historical cold loader and D1 regression read the candidate manifest.
    # Reuse their byte checks only for the exact pair promoted to stable.
    stable = json.loads((D1_ZIP.parent / "manifest.json").read_bytes())
    candidate = json.loads((RELEASE / "enhanced-v1.0.0-rc.1/manifest.json").read_bytes())
    keys = ("build", "package", "components", "language", "files_sha256", "zip_sha256",
            "base_version", "base_zip_sha256", "base_yaml_sha256", "source_zip_sha256", "report_sha256")
    _engine._require(stable["version"] == "v1.0.0" and stable["channel"] == "stable"
                     and stable["archive"] == D1_ZIP.name and stable["base_version"] == "v1.5.3"
                     and stable["source_candidate"] == candidate["version"] == "v1.0.0-rc.1"
                     and stable["source_candidate_zip_sha256"] == stable["zip_sha256"]
                     and all(stable[k] == candidate[k] for k in keys), "Wrong stable D1 pairing")
    return stable


def verify(game: Path, base_zip: Path, d1_zip: Path, fonts: dict[str, bytes], *, on_mounted=None) -> dict:
    """Verify the released pair, both panels, unrelated controls and two withdrawals."""
    _check_fonts(fonts)
    stable = _stable_pair()
    report = _engine.verify(game, base_zip, d1_zip, fonts, on_mounted=on_mounted)
    report["d1_version"] = stable["version"]
    report["base_version"] = stable["base_version"]
    report["sheet_changes"].extend(sheet + ".side_padding" for sheet in PADDINGS)
    return report
