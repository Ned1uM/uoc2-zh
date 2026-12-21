"""Archive static official unit-title/type pairs without copying any portraits."""
import argparse
from collections import Counter, defaultdict
from datetime import date
import json
from pathlib import Path
import sys
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE / "d1-roster.json"


def load_pairs() -> dict[int, set[str]]:
    """Map each canonical real-title n to all explicitly documented unit types."""
    data = json.loads(ARCHIVE.read_text("utf8"))
    return {int(n): set(unit_types) for n, unit_types in data["pairs"].items()}


def load_type_resources():
    """Read official candidates for each type; portrait paths are package-relative."""
    return json.loads(ARCHIVE.read_text("utf8"))["type_resources"]


def load_segment_pairs() -> dict[int, set[str]]:
    """Read additional conditional types, derived only for declared base scenarios."""
    data = json.loads(ARCHIVE.read_text("utf8"))["conditional_segment_pairs"]
    return {int(n): set(unit_types) for n, unit_types in data.items()}


def load_aliases() -> dict[int, int]:
    """Map non-canonical localization IDs to the canonical exact-title IDs."""
    data = json.loads(ARCHIVE.read_text("utf8"))["aliases"]
    return {int(n): primary for n, primary in data.items()}


def collect():
    sys.path.insert(0, str(HERE))
    import d1_real_samples as fixtures

    p, iso = fixtures.p, fixtures.iso
    baseline, _manifest = iso.check_baseline()
    root = p.GAME / "_packages"
    corpus, stats = fixtures.load_title_corpus()
    installed = p.yaml.load((p.INSTALLED / iso.LANGUAGE_FILE).read_bytes(), Loader=p.yaml.CSafeLoader)
    snapshot = json.loads((p.ROOT / "UoC2-ZH/translation_status.json").read_text("utf8"))["entries"]
    key_by_id = {row["n"]: row["k"] for row in snapshot if row["module"] == "units"}
    keys = {}
    for title in corpus:
        for n in title.ids:
            key = key_by_id[n]
            iso.require(keys.setdefault(key, title.n) == title.n, "Conflicting canonical title ID")

    def read_yaml(path):
        return p.yaml.load(path.read_bytes(), Loader=p.yaml.CSafeLoader)

    inputs = sorted(path for package in fixtures.PACKAGES for section in ("campaigns", "scenarios")
                    for path in (root / package / "data" / section).rglob("units.yml"))
    pairs = {title.n: set() for title in corpus}
    per_key = defaultdict(set)
    direct_occurrences = 0
    owner_catalogues = defaultdict(dict)
    base_scenario_units = defaultdict(set)
    for path in inputs:
        relative = path.relative_to(root)
        owner = relative.parts[:4]
        is_catalogue = len(relative.parts) == 5
        is_base_scenario = len(relative.parts) == 7 and relative.parts[4] == "scenarios"
        for record in read_yaml(path) or []:
            unit_type, key = record.get("type"), record.get("name_brief")
            if is_base_scenario and not unit_type:
                base_scenario_units[owner, relative.parts[5]].add(record["id"])
            if isinstance(unit_type, str) and key in keys:
                n = keys[key]
                direct_occurrences += 1
                pairs[n].add(unit_type)
                per_key[key].add(unit_type)
                if is_catalogue:
                    owner_catalogues[owner][record["id"]] = (n, unit_type)
    iso.require(all(pairs.values()) and len(inputs) == stats["units_files"], "Incomplete official type pair coverage")
    ids_with_additional_alias_types = sum(
        bool(pairs[title.n] - per_key[key_by_id[title.n]]) for title in corpus
    )

    def find_resources(unit_type):
        definitions = []
        portraits = {}
        for package in fixtures.PACKAGES:
            folder = root / package
            unit_definition = folder / "data/entity_types/unit_types" / f"{unit_type}.yml"
            if unit_definition.is_file():
                subtitle = read_yaml(unit_definition).get("name_brief")
                definitions.append({"source": unit_definition.relative_to(root).as_posix(), "subtitle_key": subtitle,
                                    "zh_subtitle": installed.get(subtitle)})
            for side in ("L", "R"):
                portrait = folder / "assets/surfaces/unit" / unit_type / f"sheet_{side}.png"
                if portrait.is_file():
                    portraits.setdefault(side, []).append(portrait.relative_to(root).as_posix())
        return {"definitions": definitions, "portraits": portraits}

    # Keep only authoritative explicit pairs in load_pairs. Report available
    # progression inputs and concrete catalogue keys separately.
    history = []
    history_chains = {}
    for package in fixtures.PACKAGES:
        path = root / package / "data/entity_types/unit_type_upgrades.yml"
        if not path.is_file():
            continue
        for chain in read_yaml(path):
            for member, _when in chain:
                history_chains[member] = chain
            rows = [[value, when.isoformat() if isinstance(when, date) else str(when)] for value, when in chain]
            history.append({"source": path.relative_to(root).as_posix(), "chain": rows,
                            "explicit_titles_with_a_type_in_chain": sum(
                                bool(unit_types & {row[0] for row in rows}) for unit_types in pairs.values())})
    segment_sources = []
    segment_candidates = defaultdict(dict)
    observed_history = Counter()
    n_verified_segment_cases = 0
    n_segment_dates_unavailable = 0
    history_type = p.native("uoc2/state/entity_types/unit_types.pyc", "UnitTypes.get_history_unit_type", {})
    upgraded = p.native("uoc2/state/campaign/campaign_doc.pyc", "CampaignDoc.get_upgraded_unit_type", {})
    split_variant = p.native("uoc2/state/campaign/segments.pyc", "_scenario_variant_from_str", {})
    history_state = SimpleNamespace(_unit_type_upgrades=history_chains)
    for owner, catalog in sorted(owner_catalogues.items()):
        directory = root.joinpath(*owner)
        scenario_dates = {}
        for source in sorted(directory.glob("fronts/*/segments/*/data.yml")):
            overrides = source.with_name("unit_types.yml")
            declarations = read_yaml(overrides) if overrides.is_file() else {}
            iso.require(isinstance(declarations, dict), f"Unexpected segment override schema: {source.parent.name}")
            if overrides.is_file():
                by_id = {str(key): value for key, value in declarations.items()
                         if isinstance(key, int) and key in catalog}
                by_type = {key: value for key, value in declarations.items()
                           if isinstance(key, str) and any(unit_type == key for _n, unit_type in catalog.values())}
                segment_sources.append({"source": overrides.relative_to(root).as_posix(), "applicable_unit_id_keys": by_id,
                                        "applicable_base_type_keys": by_type})
            situations = [[split_variant(tag) for tag in group] for group in read_yaml(source)["situations"] if group]
            if not situations:
                continue
            for tag, _variant in situations[0]:
                if tag not in scenario_dates:
                    main = directory / "scenarios" / tag / "main.yml"
                    scenario_dates[tag] = read_yaml(main).get("start") if main.is_file() else None
            dates = [scenario_dates[tag] for tag, _variant in situations[0]]
            if not all(isinstance(day, date) for day in dates):
                n_segment_dates_unavailable += 1
                continue
            n_verified_segment_cases += 1
            begins = min(dates)
            segment = SimpleNamespace(get_unit_type_upgrades=lambda: declarations)
            doc = SimpleNamespace(unit_types=SimpleNamespace(
                get_history_unit_type=lambda unit_type, day: history_type(history_state, unit_type, day)),
                get_segment_start_date=lambda _segment: begins)
            for tag in sorted({tag for group in situations for tag, variant in group if variant is None}):
                for uid in sorted(base_scenario_units[owner, tag] & catalog.keys()):
                    n, old_type = catalog[uid]
                    new_type = upgraded(doc, tag, SimpleNamespace(id=uid, type=old_type), segment)
                    if new_type == old_type:
                        continue
                    rule = "unit_id" if isinstance(declarations.get(uid), str) else (
                        "base_type" if declarations.get(old_type) else "dated_history")
                    observed_history[rule] += 1
                    if new_type not in pairs[n]:
                        segment_candidates[n].setdefault(new_type, {
                            "from_type": old_type, "rule": rule, "unit_id": uid, "base_scenario": tag,
                            "segment": source.relative_to(root).as_posix(), "segment_start": begins.isoformat(),
                        })

    types = sorted(set().union(*pairs.values()))
    extra_types = sorted({name for candidates in segment_candidates.values() for name in candidates} - set(types))
    resources = {name: find_resources(name) for name in (*types, *extra_types)}
    iso.require(iso.check_baseline()[0] == baseline, "Read-only baseline changed")

    return {
        "build": 25892462, "localization": "v1.5.1", "corpus_digest": stats["input_manifest_digest_sha256"],
        "source_files": stats["units_files"], "explicit_typed_occurrences": direct_occurrences,
        "summary": {"titles": len(pairs), "distinct_title_type_pairs": sum(len(items) for items in pairs.values()),
                    "distinct_types": len(types), "title_type_count_histogram": dict(sorted(Counter(map(len, pairs.values())).items())),
                    "canonical_titles_with_extra_types_from_alias_ids": ids_with_additional_alias_types,
                    "types_missing_definition": [name for name, row in resources.items() if not row["definitions"]],
                    "types_missing_chinese_subtitle": [name for name, row in resources.items()
                                                      if not any(entry["zh_subtitle"] for entry in row["definitions"])],
                    "types_missing_L_portrait": [name for name, row in resources.items() if not row["portraits"].get("L")],
                    "types_missing_R_portrait": [name for name, row in resources.items() if not row["portraits"].get("R")],
                    "types_multiple_L_portrait_paths": [name for name, row in resources.items()
                                                        if len(row["portraits"].get("L", [])) > 1]},
        "aliases": {n: title.n for title in corpus for n in title.ids if n != title.n},
        "pairs": {n: sorted(values) for n, values in sorted(pairs.items())},
        "type_resources": resources,
        "conditional_segment_pairs": {n: sorted(values) for n, values in sorted(segment_candidates.items())},
        "progression_not_applied_to_pairs": {"dated_histories": history, "segment_override_sources": segment_sources,
                "dated_base_scenario_segments": n_verified_segment_cases, "segments_with_unavailable_dates": n_segment_dates_unavailable,
                "changed_base_scenario_rows_by_rule": dict(sorted(observed_history.items())),
                "conditional_pairs_examples": {n: values for n, values in sorted(segment_candidates.items())}},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    archive = collect()
    if ARCHIVE.is_symlink():
        raise ValueError("Unsafe archive output")
    # One line per title keeps the title-to-type dictionary compact and readable.
    pairs = archive.pop("pairs")
    lines = [json.dumps(archive, ensure_ascii=False, indent=2)[:-2] + ',', '  "pairs": {']
    lines.extend(f"    {json.dumps(str(n))}: {json.dumps(types, ensure_ascii=False)}{',' if index < len(pairs) else ''}"
                 for index, (n, types) in enumerate(pairs.items(), 1))
    data = ("\n".join([*lines, "  }", "}"]) + "\n").encode("utf8")
    if args.record:
        ARCHIVE.write_bytes(data)
    elif ARCHIVE.read_bytes() != data:
        raise ValueError("Roster archive differs")
    print(archive["summary"])


if __name__ == "__main__":
    main()
