"""Audit the 48 official name_brief references outside the v1.5.1 holdout corpus."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_real_samples as fixtures

iso, p = fixtures.iso, fixtures.p
OUTPUT = HERE / "d1-fallback.json"


def read_yaml(path, archive_hash):
    contents = path.read_bytes()
    archive_hash[path.relative_to(p.GAME / "_packages").as_posix()] = hashlib.sha256(contents).hexdigest()
    return p.yaml.load(contents, Loader=p.yaml.CSafeLoader)


def nested_keys(node, wanted):
    found = set()
    if isinstance(node, dict):
        found.update(wanted.intersection(node))
        for value in node.values():
            found.update(nested_keys(value, wanted))
    elif isinstance(node, list):
        for value in node:
            found.update(nested_keys(value, wanted))
    return found


def native_locale(active, english, production=True, default_to_eng=False):
    """Create an isolated instance for the game-shipped lookup code only."""
    app = SimpleNamespace(debug=SimpleNamespace(production=production),
                          settings=SimpleNamespace(debug=SimpleNamespace(default_to_eng=default_to_eng)))
    errors = []
    env = {"app": app, "logger": SimpleNamespace(error=errors.append)}
    module = "tools/localization.pyc"
    target = SimpleNamespace(_lang="chi", DEFAULT_LANG="eng", _lang_strings=active,
                             _default_lang_strings=english)
    for name in ("is_str_id", "is_str_id_plural"):
        setattr(target, name, p.native(module, f"LocalizationManager.{name}", env))
    get = p.native(module, "LocalizationManager.get", env)
    return lambda key: get(target, key), errors


def audit():
    root = p.GAME / "_packages"
    assets = sorted(path for package in fixtures.PACKAGES for section in ("campaigns", "scenarios")
                    for path in (root / package / "data" / section).rglob("units.yml"))
    archive_hash = {}
    definitions = {}
    for path in assets:
        rows = read_yaml(path, archive_hash) or []
        definitions[path] = {row["id"]: row for row in rows}
        iso.require(len(definitions[path]) == len(rows), f"Duplicate unit IDs: {path.name}")
    installed = p.yaml.load((p.INSTALLED / iso.LANGUAGE_FILE).read_bytes(), Loader=p.yaml.CSafeLoader)
    snapshot = json.loads((p.ROOT / "UoC2-ZH/translation_status.json").read_text("utf8"))["entries"]
    translations = defaultdict(set)
    for row in snapshot:
        if row["module"] == "units":
            translations[row["k"]].add(row["n"])
    excluded = defaultdict(list)
    for path, rows in definitions.items():
        for uid, row in rows.items():
            key = row.get("name_brief")
            if key and (key not in installed or key not in translations):
                excluded[key].append((path, uid, bool(row.get("type"))))
    iso.require(len(excluded) == 48 and not (excluded.keys() & installed.keys())
                and not (excluded.keys() & translations.keys()), "Excluded key set differs from D1-E")

    english_matches, chinese_matches, local_matches = defaultdict(list), defaultdict(list), defaultdict(list)
    wanted = set(excluded)
    source_counts = Counter()
    for package in fixtures.PACKAGES:
        for lang, sink in (("eng", english_matches), ("chi", chinese_matches)):
            for path in sorted((root / package / "localization" / lang).glob("*.yml")):
                data = read_yaml(path, archive_hash)
                source_counts[lang] += 1
                for key in nested_keys(data, wanted):
                    sink[key].append(path.relative_to(root).as_posix())
        for path in sorted((root / package / "data").rglob("locale.yml")):
            data = read_yaml(path, archive_hash)
            source_counts["directory_locale"] += 1
            for key in nested_keys(data, wanted):
                local_matches[key].append(path.relative_to(root).as_posix())
    iso.require(not (english_matches or chinese_matches or local_matches), "New matching localization needs review")

    # Documented scenario enumerator reads these three entity channels.
    # Campaign card IDs are another static reference, with separate gameplay gating.
    potential_use = defaultdict(set)
    audited_roots = {root.joinpath(*path.relative_to(root).parts[:4])
                     for records in excluded.values() for path, _uid, _typed in records}
    for owner in sorted(audited_roots):
        for path, entries in definitions.items():
            if path.parent != owner and path.is_relative_to(owner / "scenarios"):
                for uid in entries:
                    potential_use[owner, uid].add(path.relative_to(root).as_posix())
        for filename in ("enroute_units.yml", "prepositioned_assets.yml"):
            for path in sorted((owner / "scenarios").rglob(filename)):
                for entry in read_yaml(path, archive_hash) or []:
                    unit = entry.get("unit")
                    if unit:
                        potential_use[owner, unit["id"]].add(path.relative_to(root).as_posix())
        main = owner / "main.yml"
        if main.is_file():
            data = read_yaml(main, archive_hash)
            for card in data.get("card_type_units", []):
                for key in ("unit_id", "replacement_unit_id"):
                    if card.get(key) is not None:
                        potential_use[owner, card[key]].add(f"{main.relative_to(root).as_posix()}#{key}")

    # Use an unrelated, explicitly synthetic English-only key to separate
    # the default branch from the case where the English ID is missing too.
    witness = "id_d1_fallback_witness"
    english = {witness: "D1 English witness"}
    normal, errors = native_locale(installed, english)
    debug_english, _debug_errors = native_locale(installed, english, default_to_eng=True)
    nonproduction, _nonproduction_errors = native_locale(installed, english, production=False)
    iso.require(normal(witness) == "ERR: " + witness and debug_english(witness) == english[witness]
                and nonproduction(witness) == english[witness], "English fallback behaves differently")

    lookup_catalog = p.native("uoc2/state/campaign/campaign_doc.pyc", "CampaignDoc.get_doc_unit", {})
    sample_text = {row["text"] for row in fixtures.read_samples()}
    sample_alphabet = set("A0123456789" + "".join(sample_text))
    rows_out = {}
    distinct_title_classes = defaultdict(set)
    inherited_titles = set()
    summary = Counter()
    for key, occurrences in sorted(excluded.items()):
        literal = not key.startswith("id_")
        raw_lookup = normal(key)
        iso.require(raw_lookup == debug_english(key) == nonproduction(key)
                    and raw_lookup == (key if literal else "ERR: " + key), "Missing-key lookup mismatch")
        detail = {"direct_lookup": raw_lookup, "production_status_if_input_is_raw": "literal" if literal else "missing_id",
                  "occurrences": []}
        for path, uid, typed in occurrences:
            relative = path.relative_to(root)
            row = {"source": relative.as_posix(), "unit_id": uid, "has_type": typed}
            if typed:
                effective = key
                kind = "literal_definition" if literal else "unresolved_id_definition"
                owner = root.joinpath(*relative.parts[:4])
                references = sorted(potential_use[owner, uid])
                row["static_scenario_or_card_references"] = references
                if references:
                    summary[f"{kind}_with_static_reference"] += 1
            else:
                main_file = root.joinpath(*relative.parts[:4], "units.yml")
                iso.require(main_file in definitions and uid in definitions[main_file], "Missing owning unit definition")
                owner = definitions[main_file][uid]
                retrieved, type_marker = lookup_catalog(
                    SimpleNamespace(units={uid: owner}, get_upgraded_unit_type=lambda *_args, **_kw: "fixture-type"),
                    uid, "fixture-scenario-tag", None)
                iso.require(retrieved == owner and type_marker == "fixture-type" and retrieved.get("type"),
                            "Unexpected native campaign unit lookup")
                effective = retrieved["name_brief"]
                kind = "inherited_translated" if effective in installed else "inherited_literal"
                iso.require(kind == "inherited_translated" or not effective.startswith("id_"),
                            "Unresolved inherited ID needs review")
                row.update(definition=main_file.relative_to(root).as_posix(),
                           raw_field_differs_from_definition=effective != key)
            rendered = normal(effective)
            row.update(static_lookup_class=kind, effective_lookup_key=effective,
                       production_lookup_result=rendered, project_ids=sorted(translations[effective]),
                       in_frozen_titles=rendered in sample_text,
                       missing_in_frozen_subset=[f"U+{ord(ch):04X}" for ch in sorted(set(rendered) - sample_alphabet)])
            summary[kind] += 1
            distinct_title_classes[kind].add(rendered)
            if kind == "inherited_translated":
                inherited_titles.add(rendered)
            detail["occurrences"].append(row)
        rows_out[key] = detail

    reachability = {key.removesuffix("_with_static_reference"): value for key, value in summary.items()
                    if key.endswith("_with_static_reference")}
    classes = {key: value for key, value in summary.items() if not key.endswith("_with_static_reference")}
    migration = {"occurrences_by_class": dict(sorted(classes.items())),
                 "typed_definitions_with_static_reference": reachability,
                 "distinct_output_texts_by_class": {key: len(value) for key, value in sorted(distinct_title_classes.items())},
                 "inherited_title_already_in_real_corpus": len(inherited_titles & {item.text for item in fixtures.load_title_corpus()[0]}),
                 "inherited_title_already_selected": len(inherited_titles & sample_text),
                 "new_literal_or_diagnostic_missing_in_old_subset": sum(
                     not set(text) <= sample_alphabet for kind in ("literal_definition", "unresolved_id_definition")
                     for text in distinct_title_classes[kind])}
    iso.require(len(assets) == 428 and sum(classes.values()) == 62, "Unexpected unit occurrence count")
    iso.require(classes == {"literal_definition": 24, "unresolved_id_definition": 6,
                            "inherited_translated": 31, "inherited_literal": 1}, "Static classes changed")
    return {"build": 25892462, "language": "chi", "live_game": False, "raw_excluded_keys": len(excluded),
            "units_files": len(assets), "localization_files_scanned": dict(sorted(source_counts.items())),
            "excluded_key_matches_global_eng_chi_or_directory_locale": 0,
            "scanned_source_digest_sha256": iso.digest(archive_hash), "classification": migration,
            "english_fallback_synthetic_control": {"production_default": normal(witness),
                                                   "production_default_to_eng": debug_english(witness),
                                                   "nonproduction": nonproduction(witness)},
            "fields": rows_out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    before, _manifest = iso.check_baseline()
    native_paths = [p.LIB / "tools/localization.pyc", p.LIB / "uoc2/state/campaign/campaign_doc.pyc",
                    p.LIB / "uoc2/state/entities/unit.pyc", p.LIB / "uoc2/state/scenario/variant_serialization.pyc"]
    native_hashes = {path.relative_to(p.GAME).as_posix(): p.sha(path) for path in native_paths}
    result = audit()
    iso.require(iso.check_baseline()[0] == before and not OUTPUT.is_symlink(), "Unsafe baseline/output")
    iso.require(all(p.sha(p.GAME / name) == value for name, value in native_hashes.items()), "Inspected code changed")
    result["native_sha256"] = native_hashes
    data = (json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    if args.record:
        OUTPUT.write_bytes(data)
    else:
        iso.require(data == OUTPUT.read_bytes(), "Fallback archive differs")
    print(result["classification"])


if __name__ == "__main__":
    main()
