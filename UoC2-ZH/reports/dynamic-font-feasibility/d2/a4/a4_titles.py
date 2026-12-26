"""Stock scenario names shared by the objective and score headers, Build 25892462."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

D2 = Path(__file__).resolve().parents[1]
if str(D2) not in sys.path:
    sys.path.insert(0, str(D2))

from d2_cases import BUILD, CODE_HASHES, DEFAULT_GAME, locale_get, pinned, yaml_file
from d2_inventory import fingerprint


LOCALES_SHA256 = "416225bb4f49ffd86b4da446f5d50c6d3bb08dfa969c20d076394d587b09b7b8"
LABELS_SHA256 = "24ce7ae18cef9cfa921305410b726a6a1757f1bedf7b81a8c1c77fe79ae4a75a"
# Gamelike._load_entities reads locale.yml and GamelikeProxy.locale exposes it.
# VariantSerialization.load_yaml selects the variant's own file for this field.
SOURCES = {
    "uoc2/state/gamelike/gamelike": "2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    "uoc2/state/scenario/variant_serialization": "2959464a8ff5cc7aee0bc7986e616f5bac4d4f7f212506735d6b296ea1dc6846",
    "uoc2/state/proxy/gamelike_proxy": "897703993d5b17f1e9d9551ffc317d357c290a6669c4ef822087050b24c8fe9c",
    "tools/localization": "765d3d78bd05daaeaa5f9010dbf616543d30990a93b03e1c58e6c304dd1a4894",
    "uoc2/common/sheets/objective_sheet": CODE_HASHES["common/sheets/objective_sheet"],
    "uoc2/common/sheets/score_sheet": CODE_HASHES["common/sheets/score_sheet"],
}


def _name(dictionary, key):
    # _render_objective_sheet:93 and _render_score_sheet:77 have the same fallback.
    # An untranslated ID can yield a nonempty ERR string, so reject it explicitly.
    name = locale_get(dictionary, key) or locale_get(dictionary, "id_sheet_no_name")
    if not name.strip() or name.startswith("ERR:"):
        raise ValueError(f"Missing scenario header: {key}")
    return name


def titles(dictionary: dict) -> list[dict]:
    """One row per scenario or variant, including variants with no objectives.yml."""
    build = (DEFAULT_GAME.parents[1] / "appmanifest_809230.acf").read_text("utf8")
    if not re.search(rf'"buildid"\s+"{BUILD}"', build):
        raise ValueError(f"Header corpus requires Steam Build {BUILD}")
    for module, digest in SOURCES.items():
        pinned(DEFAULT_GAME / "lib" / (module + ".pyc"), digest)

    root = DEFAULT_GAME / "_packages"
    scenarios = [p for p in root.glob("*/data/*/*.usc/scenarios/*") if p.is_dir()]
    variants = [v for p in scenarios for v in (p / "variants").glob("*") if v.is_dir()]
    paths = [p / "locale.yml" for p in scenarios + variants]
    if fingerprint(root, paths) != LOCALES_SHA256:
        raise ValueError("Changed stock scenario locale paths or bytes")

    rows = []
    for path in sorted(paths, key=lambda p: p.relative_to(root).as_posix()):
        source = path.relative_to(root)
        package, _, group, document, _, scenario = source.parts[:6]
        key = yaml_file(path, {})["scenario_name"]
        rows.append(dict(source=source.as_posix(), name=_name(dictionary, key), key=key,
                         package=package, campaign=Path(document).stem if group == "campaigns" else "",
                         standalone=group == "scenarios", scenario=scenario,
                         variant=path.parent.name if path.parent.parent.name == "variants" else ""))

    # Check the entire v1.5.3 header namespace, including unused fallback text.
    labels = {k: v for k, v in dictionary.items() if k.startswith("id_scenario_name_")}
    if labels.keys() != {r["key"] for r in rows}:
        raise ValueError("Stock scenarios and scenario-name dictionary keys differ")
    labels["id_sheet_no_name"] = dictionary.get("id_sheet_no_name")
    encoded = json.dumps(labels, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf8")
    if sha256(encoded).hexdigest() != LABELS_SHA256:
        raise ValueError("Scenario labels differ from v1.5.3")
    return rows
