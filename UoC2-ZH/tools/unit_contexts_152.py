"""Read-only references from the installed stock UoC2 scenario and campaign YAML."""

import argparse
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache
import json
from pathlib import Path
import sys


WORKSPACE = Path(__file__).resolve().parents[1]
DEFAULT_GAME = Path(r"E:\Steam\steamapps\common\Unity of Command 2")
PACKAGES = ("base", *(f"dlc{i}" for i in range(1, 11)))
FILES = {"deployment": "units.yml", "reinforcement": "enroute_units.yml",
         "prepositioned": "prepositioned_assets.yml"}
FIELDS = ("name_brief", "name_full")
TYPE_FIELDS = ("name_brief", "equipment", "movement", "faction", "nationality")

sys.path.insert(0, str(WORKSPACE.parent / "UoC2-phase1/vendor"))
import yaml


def _segments(root, days, read):
    """Index the declared base scenarios and variant choices, retaining alternative segments."""
    result = defaultdict(list)
    for path in sorted(root.glob("fronts/*/segments/*/data.yml")):
        groups = [[tuple((entry + ":").split(":")[:2]) for entry in group] for group in
                  (read(path) or {}).get("situations", []) if group]
        if not groups:
            continue
        dates = [days.get(tag) for tag, _ in groups[0]]
        begins = min(dates) if dates and all(isinstance(value, date) for value in dates) else None
        rules_path = path.with_name("unit_types.yml")
        rules = read(rules_path) or {}
        for tag, variant in sorted({pair for group in groups for pair in group}):
            result[tag, variant or None].append((path, rules, rules_path, begins))
    return result


def _segment_choices(segments, scenario, variant):
    exact = segments.get((scenario, variant))
    if exact:
        return exact, "declared_scenario_variant"
    by_tag = {item[0]: item for (tag, _), choices in segments.items() if tag == scenario for item in choices}
    # The native fallback searches by scenario tag, without the variant component.
    return (list(by_tag.values()), "scenario_tag_candidate") if by_tag else ([None], None)


def _inherited_type(root_record, choice, history):
    """Resolve string type overrides. Integer ID transfers are separate progression events."""
    kind = root_record.get("type")
    if choice is None:
        return kind, None, "campaign_definition"
    _, rules, source, begins = choice
    by_id = rules.get(root_record["id"])
    if isinstance(by_id, str) and by_id:
        return by_id, source, "segment_unit_id"
    by_type = rules.get(kind)
    if isinstance(by_type, str) and by_type:
        return by_type, source, "segment_type"
    if kind in history:
        chain, source = history[kind]
        if begins is None:
            return None, source, "unresolved_segment_date"
        return next((value for value, when in reversed(chain) if begins > when), chain[0][0]), source, "dated_type"
    return kind, None, "campaign_definition"


def _records(scenario, variant, kind, read):
    filename = FILES[kind]
    base = scenario / filename
    original = read(base) or []
    if variant is None:
        return [(row, base) for row in original]
    alternate = variant / filename
    rows = read(alternate) or []
    if kind == "reinforcement":
        # A nonempty variant enroute table replaces the inherited list.
        return [(row, alternate) for row in rows] if rows else [(row, base) for row in original]
    tag = "units" if kind == "deployment" else "pp_assets"
    omitted = set((read(variant / "deleted_entities.yml") or {}).get(tag, []))
    omitted.update(row["id"] for row in rows)
    return [(row, alternate) for row in rows] + [(row, base) for row in original if row["id"] not in omitted]


def _appearance_date(start, length, turns, kind, on_turn):
    if isinstance(start, date) and kind == "deployment":
        return start.isoformat()
    if (isinstance(start, date) and kind == "reinforcement"
            and all(type(n) is int and n > 0 for n in (length, turns, on_turn))):
        # GameProxy.get_turn_date:194–197. The game has a turn 0 deployment phase.
        return (start + timedelta(days=(min(turns, on_turn) - 1) * length)).isoformat()
    return None


def collect(game=DEFAULT_GAME, *, entries=None):
    """Return units by integer translation n, parent types, and the shared blue labels."""
    package_root = Path(game).resolve() / "_packages"
    if not (package_root / "base/data/entity_types/unit_types").is_dir():
        raise ValueError(f"Missing game package inventory: {package_root}")

    @lru_cache(maxsize=None)
    def read(path):
        if path.is_file():
            return yaml.load(path.read_bytes(), Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
        return None

    def relative(path):
        return path.relative_to(package_root).as_posix() if path is not None else None

    def day(value):
        return value.isoformat() if isinstance(value, date) else None

    if entries is None:
        entries = json.loads((WORKSPACE / "translation_status.json").read_bytes())["entries"]
    values = {row["k"]: row for row in entries if not row.get("branch")}
    units = {row["n"]: dict(key=row["k"], english=row.get("en"), chinese=row.get("text"),
                            occurrences=[], catalogue=[], status=None)
             for row in entries if row["module"] == "units"}
    by_key = defaultdict(list)
    for n, row in units.items():
        by_key[row["key"]].append(n)

    type_sources, history = defaultdict(list), {}
    for package in PACKAGES:
        types = package_root / package / "data/entity_types"
        for file in sorted((types / "unit_types").glob("*.yml")):
            row = read(file)
            type_sources[file.stem].append(dict(source=relative(file), equipment_field="equipment" in row,
                                                **{k: row.get(k) for k in TYPE_FIELDS}))
        history_file = types / "unit_type_upgrades.yml"
        for chain in read(history_file) or []:
            for member, _ in chain:
                history[member] = (chain, history_file)

    types, blue = {}, {}
    for kind, definitions in sorted(type_sources.items()):
        first = definitions[0]
        ambiguous = any(any(row[k] != first[k] for k in TYPE_FIELDS) for row in definitions[1:])
        fields = {k: None if ambiguous else first[k] for k in TYPE_FIELDS if k != "name_brief"}
        key = None if ambiguous else first["name_brief"]
        portraits = [relative(path) for package in PACKAGES if
                     (path := package_root / package / "assets/surfaces/unit" / kind / "sheet_L.png").is_file()]
        types[kind] = dict(**fields, blue_key=key, definitions=definitions, ambiguous=ambiguous,
                           sheet_L=portraits, unit_ns=set(), occurrences=0, catalogue_unit_ns=set())
        if key:
            label = values.get(key, {})
            record = blue.setdefault(key, dict(n=label.get("n"), english=label.get("en"), chinese=label.get("text"),
                                               types=[], unit_ns=set(), occurrences=0, active_types=[]))
            record["types"].append(kind)
    unlinked, renames = [], []

    def publish(record, keys, catalogue=False):
        kind = types.get(record["type"])
        known = set()
        for field, key in keys.items():
            row = dict(record, field=field, key=key)
            ns = by_key.get(key, [])
            if ns:
                for n in ns:
                    units[n]["catalogue" if catalogue else "occurrences"].append(row)
                known.update(ns)
            elif field == "name_brief":
                unlinked.append(dict(row, catalogue=catalogue))
        if kind:
            if catalogue:
                kind["catalogue_unit_ns"].update(known)
            else:
                kind["unit_ns"].update(known)
                kind["occurrences"] += 1

    def resolve(row, source, owner_defs, definitions_path, context, choice):
        uid = row.get("id")
        definition = owner_defs.get(uid)
        explicit = row.get("type")
        keys = {field: row.get(field) for field in FIELDS}
        if explicit:
            kind, source_type, resolution = explicit, source, "explicit_parent_type"
            name_source = source
            effective = keys
            if definition and keys["name_brief"] != definition.get("name_brief"):
                renames.append(dict(context, unit_id=uid, source=relative(source), old=definition.get("name_brief"),
                                    new=keys["name_brief"], rule="explicit_scenario_name"))
        elif definition:
            kind, override, resolution = _inherited_type(definition, choice, history)
            source_type = override or definitions_path
            name_source = definitions_path
            effective = {field: definition.get(field) for field in FIELDS}
            if keys["name_brief"] and keys["name_brief"] != effective["name_brief"]:
                renames.append(dict(context, unit_id=uid, source=relative(source), old=keys["name_brief"],
                                    new=effective["name_brief"], rule="inherited_name_overrides_written_field"))
        else:
            kind, source_type, resolution = None, None, "missing_parent_definition"
            name_source = None
            effective = keys
        info = types.get(kind, {})
        if kind and not info:
            resolution = "missing_type_definition"
        if info.get("ambiguous"):
            resolution = "ambiguous_type_definition"
        record = dict(context, source=relative(source), unit_id=uid, name_source=relative(name_source),
                      type=kind, type_source=relative(source_type),
                      blue_key=info.get("blue_key"), equipment=info.get("equipment"), movement=info.get("movement"),
                      faction=info.get("faction"), nationality=info.get("nationality"),
                      written_key=keys["name_brief"], resolution=resolution)
        publish(record, effective, catalogue=context["kind"] == "catalogue")

    for package in PACKAGES:
        for section in ("campaigns", "scenarios"):
            for root in sorted((package_root / package / "data" / section).glob("*.usc")):
                definitions_path = root / "units.yml"
                owner_defs = {row["id"]: row for row in read(definitions_path) or []}
                for row in owner_defs.values():
                    context = dict(owner=relative(root), scenario=None, scenario_name=None, variant=None,
                                   date=None, date_source=None, kind="catalogue", on_turn=None,
                                   appearance_date=None, turn_len=None, segment=None,
                                   segment_date=None, segment_match=None)
                    resolve(row, definitions_path, {}, definitions_path, context, None)
                scenarios = sorted(p for p in (root / "scenarios").iterdir() if p.is_dir()) if (root / "scenarios").is_dir() else []
                days = {p.name: (read(p / "main.yml") or {}).get("start") for p in scenarios}
                segments = _segments(root, days, read)
                for scenario in scenarios:
                    for variant in [None, *sorted(p for p in (scenario / "variants").glob("*") if p.is_dir())]:
                        tag = variant.name if variant is not None else None
                        directory = variant or scenario
                        locale = (read(scenario / "locale.yml") or {}) | (read(directory / "locale.yml") or {})
                        name_key = locale.get("scenario_name")
                        label = values.get(name_key, {}).get("text") or name_key or scenario.name
                        variant_main = read(directory / "main.yml") or {}
                        scenario_main = (read(scenario / "main.yml") or {}) | variant_main
                        alternate_start = variant_main.get("start")
                        start = alternate_start or days.get(scenario.name)
                        length, turns = scenario_main.get("turn_len"), scenario_main.get("base_num_turns")
                        context = dict(owner=relative(root), scenario=scenario.name, scenario_name=label, variant=tag,
                                       date=day(start), turn_len=length,
                                       date_source=relative((directory if alternate_start else scenario) / "main.yml")
                                       if day(start) else None)
                        choices, segment_match = _segment_choices(segments, scenario.name, tag)
                        for kind in FILES:
                            for record, source in _records(scenario, variant, kind, read):
                                row = record if kind == "deployment" else record.get("unit")
                                if not row:  # Prepositioned HQs and other assets are outside the unit table.
                                    continue
                                on_turn = record.get("on_turn")
                                arrival = _appearance_date(start, length, turns, kind, on_turn)
                                for choice in choices if not row.get("type") else [None]:
                                    resolve(row, source, owner_defs, definitions_path,
                                            dict(context, kind=kind, on_turn=on_turn, appearance_date=arrival,
                                                 segment=relative(choice[0]) if choice else None,
                                                 segment_date=day(choice[3]) if choice else None,
                                                 segment_match=segment_match if choice else None), choice)
                        for segment, mapping, source, begins in (item for item in choices if item is not None):
                            for before, after in mapping.items():
                                if isinstance(before, int) and isinstance(after, int) and before != after:
                                    old, new = owner_defs.get(before, {}), owner_defs.get(after, {})
                                    renames.append(dict(context, source=relative(source), segment=relative(segment),
                                                        segment_date=day(begins), unit_id=before, to_unit_id=after,
                                                        old=old.get("name_brief"), new=new.get("name_brief"),
                                                        rule="conditional_transfer_requires_runtime_source_and_same_nationality"))

    for row in units.values():
        if any(item["type"] and item["blue_key"] for item in row["occurrences"]):
            row["status"] = "documented_scenario"
        elif row["occurrences"]:
            row["status"] = "scenario_type_or_blue_key_unresolved"
        else:
            row["status"] = "catalogue_only" if row["catalogue"] else "no_static_reference"
    for kind, item in types.items():
        if item["blue_key"]:
            label = blue[item["blue_key"]]
            label["unit_ns"].update(item["unit_ns"])
            label["occurrences"] += item["occurrences"]
            if item["occurrences"]:
                label["active_types"].append(kind)
        for key in ("unit_ns", "catalogue_unit_ns"):
            item[key] = sorted(item[key])
    for item in blue.values():
        item["unit_ns"] = sorted(item["unit_ns"])
    return dict(units=units, types=types, blue=blue, unlinked=unlinked, renames=renames,
                packages=[name for name in PACKAGES if (package_root / name).is_dir()],
                scope="official static YAML; runtime names, active campaign paths and save-state eligibility unverified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", type=Path, default=DEFAULT_GAME)
    parser.add_argument("--ids", type=int, nargs="+")
    parser.add_argument("--blue", action="store_true", help="emit the shared blue labels and their type definitions")
    args = parser.parse_args()
    data = collect(args.game)
    if args.ids:
        ids = set(args.ids)
        blue_requested = {key for key, row in data["blue"].items() if row["n"] in ids}
        unknown = ids - data["units"].keys() - {data["blue"][key]["n"] for key in blue_requested}
        if unknown:
            parser.error("not a unit or blue-label translation ID: " + ", ".join(map(str, sorted(unknown))))
        units = {n: row for n, row in data["units"].items() if n in ids}
        known_names = {row["key"] for row in units.values()}
        kinds = {item["type"] for row in units.values()
                 for item in row["occurrences"] + row["catalogue"] if item["type"] in data["types"]}
        keys = blue_requested | {data["types"][kind]["blue_key"] for kind in kinds}
        for key in blue_requested:
            item = data["blue"][key]
            kinds.update(item["types"])
            for n in item["unit_ns"]:
                if n not in ids:
                    row = data["units"][n]
                    units[n] = dict(row, **{category: [ref for ref in row[category] if ref["blue_key"] in blue_requested]
                                           for category in ("occurrences", "catalogue")})
        known_names.update(row["key"] for row in units.values())
        data = dict(units=units, blue={k: row for k, row in data["blue"].items() if k in keys},
                    types={k: row for k, row in data["types"].items() if k in kinds},
                    renames=[r for r in data["renames"] if {r["old"], r["new"]} & known_names],
                    packages=data["packages"], scope=data["scope"])
    if args.blue:
        data.pop("units", None)
        data.pop("unlinked", None)
        data.pop("renames", None)
    print(json.dumps(data, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
