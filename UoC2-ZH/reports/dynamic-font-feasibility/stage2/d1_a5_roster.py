"""Alpha 5 union of the frozen v1.5.1 corpus and the v1.5.2 unit review."""
from collections import defaultdict
import csv
from datetime import date
from functools import cache
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace

import d1_paint as paint
import d1_position as pos
import d1_profiles as profiles
from d1_paint import require


ROOT = Path(__file__).resolve().parents[4]
BASE = "cbbd20983503e1df8a51e83db943b45396f361c2"
REVIEW = "888df9ddcd3b5049d672e726089633488e3f677e"
REVIEW_CSV = "reports/v1.5.2-unit-review.csv"
STATUS = "translation_status.json"
OFFSET = 20000
STRESS = {2987: "“大德意志”装甲掷弹兵"}
PACKAGES = ("base", *(f"dlc{i}" for i in range(1, 11)))
RECORD_FILES = ("units.yml", "enroute_units.yml", "prepositioned_assets.yml")


def _git(commit, filename):
    return subprocess.check_output(
        ["git", "show", f"{commit}:UoC2-ZH/{filename}"], cwd=ROOT)


def _review(commit=REVIEW, expected_white=317):
    snapshot = _git(BASE, STATUS)
    csv_blob = _git(commit, REVIEW_CSV)
    entries = {row["n"]: row for row in json.loads(snapshot)["entries"]}
    rows = list(csv.DictReader(StringIO(csv_blob.decode("utf-8-sig"))))
    white, blue = {}, {}
    for row in rows:
        if row["决定"] != "修订":
            continue
        n = int(row["序号"])
        entry = entries[n]
        previous, revised = row["v1.5.1"], row["复核译文"]
        require(entry["text"] == previous and revised and previous != revised,
                f"Review or base text differs at {n}")
        is_blue = row["项目"] == "蓝字"
        require((not is_blue) == (entry["module"] == "units")
                and (is_blue or entry["k"].startswith("id_unit_name_brief_"))
                and n not in white and n not in blue, f"Unexpected review row {n}")
        (blue if is_blue else white)[n] = dict(key=entry["k"], old=previous, text=revised)
    require((len(white), len(blue)) == (expected_white, 12), "Review delta differs")
    require(len({entry["key"] for entry in (*white.values(), *blue.values())}) == expected_white+12,
            "Multiple revised rows share a localization key")
    sources = dict(v151_commit=BASE, v151_status_sha256=sha256(snapshot).hexdigest(),
                   v152_review_commit=commit, v152_review_csv=REVIEW_CSV,
                   v152_review_csv_sha256=sha256(csv_blob).hexdigest())
    return entries, white, blue, sources


def _records(rows, filename):
    if filename == "units.yml":
        return rows
    # Reinforcements and subsequently activated units wrap the parent in "unit".
    return [unit for row in rows if isinstance(unit := row.get("unit"), dict)]


def _variant_records(read, scenario, variant, filename):
    base = read(scenario / filename) or []
    if variant is None:
        return _records(base, filename)
    added = read(variant / filename) or []
    if filename == "enroute_units.yml":
        return _records(added or base, filename)
    group = "units" if filename == "units.yml" else "pp_assets"
    removed = set((read(variant / "deleted_entities.yml") or {}).get(group, []))
    removed.update(row["id"] for row in added)
    # A prepositioned asset's own ID governs deletion, independent of its unit ID.
    return _records(added + [row for row in base if row["id"] not in removed], filename)


def _segments(root, days, read, split_variant):
    result = defaultdict(list)
    for source in sorted(root.glob("fronts/*/segments/*/data.yml")):
        groups = [[split_variant(tag) for tag in group]
                  for group in read(source)["situations"] if group]
        if not groups:
            continue
        dates = [days.get(tag) for tag, _ in groups[0]]
        start = min(dates) if all(isinstance(day, date) for day in dates) else None
        rules = read(source.with_name("unit_types.yml")) or {}
        require(isinstance(rules, dict), f"Unexpected segment rules {source.parent.name}")
        choice = source, start, rules
        for tag, variant in sorted({(tag, variant or "") for group in groups for tag, variant in group}):
            result[tag, variant].append(choice)
    return result


def _key_types(rt, data, entries, white):
    """Reproduce D1's exact-key legacy pairs, then add evidenced revised-key contexts."""
    p = rt.p
    packages = p.GAME / "_packages"
    for n, primary in data.aliases.items():
        require(entries[n]["text"] == data.titles[primary], f"Base title differs at {n}")
    key_to_primary = {}
    for n, primary in data.aliases.items():
        key = entries[n]["k"]
        require(key_to_primary.setdefault(key, primary) == primary, f"Conflicting old key {key}")
    changed = {row["key"] for row in white.values()}
    require(changed <= key_to_primary.keys(), "Revised white key absent from D1")
    direct, conditional = defaultdict(set), defaultdict(set)
    extra_direct, extra_conditional = defaultdict(set), defaultdict(set)
    checks = dict(revised_inferred_with_no_segment_date=0)
    revised_references = {name: {"explicit": 0, "inherited": 0} for name in RECORD_FILES}
    placed_keys = set()
    digest = sha256()

    @cache
    def read(file):
        return p.yaml.load(file.read_bytes(), Loader=p.yaml.CSafeLoader) if file.is_file() else None

    chains = {}
    for package in PACKAGES:
        path = packages / package / "data/entity_types/unit_type_upgrades.yml"
        for chain in read(path) or []:
            for member, _when in chain:
                chains[member] = chain
    state = SimpleNamespace(_unit_type_upgrades=chains)
    history = p.native("uoc2/state/entity_types/unit_types.pyc", "UnitTypes.get_history_unit_type", {})
    upgraded = p.native("uoc2/state/campaign/campaign_doc.pyc", "CampaignDoc.get_upgraded_unit_type", {})
    split = p.native("uoc2/state/campaign/segments.pyc", "_scenario_variant_from_str", {})
    unknown = object()

    def historic_kind(kind, day):
        if day is None:
            return unknown if kind in chains else kind
        return history(state, kind, day)

    unit_types = SimpleNamespace(get_history_unit_type=historic_kind)

    roots = [
        root for package in PACKAGES for section in ("campaigns", "scenarios")
        for root in (packages / package / "data" / section).glob("*.usc")
    ]
    inventory = sorted((file.relative_to(packages).as_posix(), file)
                       for root in roots for file in root.rglob("units.yml"))
    for source, file in inventory:
        digest.update(source.encode("utf8") + b"\0" + sha256(file.read_bytes()).digest())
        for row in read(file) or []:
            key, kind = row.get("name_brief"), row.get("type")
            if key in key_to_primary and isinstance(kind, str):
                direct[key].add(kind)
    checks["legacy_units_files"] = len(inventory)
    checks["legacy_units_sha256"] = digest.hexdigest()
    require((len(inventory), digest.hexdigest()) ==
            (data.stats["units_files"], data.stats["input_manifest_digest_sha256"]),
            "D1 source inventory differs")

    for root in sorted(roots):
        raw = read(root / "units.yml") or []
        catalog = {row["id"]: row for row in raw if row.get("type") and row.get("name_brief") in key_to_primary}
        scenarios = sorted(path for path in (root / "scenarios").glob("*") if path.is_dir())
        days = {path.name: (read(path / "main.yml") or {}).get("start") for path in scenarios}
        segments = _segments(root, days, read, split)

        @cache
        def effective(uid, source):
            day, rules = segment_rules[source]
            record = catalog[uid]
            initial = record["type"]
            doc = SimpleNamespace(unit_types=unit_types, get_segment_start_date=lambda _segment: day)
            segment = SimpleNamespace(get_unit_type_upgrades=lambda: rules)
            resolved = upgraded(doc, source.parent.name, SimpleNamespace(id=uid, type=initial), segment)
            return None if resolved is unknown else resolved

        segment_rules = {path: (day, rules) for choices in segments.values() for path, day, rules in choices}
        for scenario in scenarios:
            declared = segments.get((scenario.name, ""), [])
            for row in read(scenario / "units.yml") or []:
                uid = row["id"]
                if row.get("type") or uid not in catalog:
                    continue
                key = catalog[uid]["name_brief"]
                for source, day, _ in declared:
                    if day is not None:
                        conditional[key].add(effective(uid, source))

            tag_choices = {path: (path, day, rules) for (tag, _), choices in segments.items()
                           if tag == scenario.name for path, day, rules in choices}
            variants = [None, *sorted(path for path in (scenario / "variants").glob("*") if path.is_dir())]
            for variant in variants:
                candidates = segments.get((scenario.name, variant.name if variant else ""))
                if not candidates:
                    candidates = tag_choices.values()
                for filename in RECORD_FILES:
                    for row in _variant_records(read, scenario, variant, filename):
                        uid, kind = row.get("id"), row.get("type")
                        if kind:
                            key = row.get("name_brief")
                            if key in changed:
                                extra_direct[key].add(kind)
                                placed_keys.add(key)
                                revised_references[filename]["explicit"] += 1
                        elif uid in catalog and (key := catalog[uid]["name_brief"]) in changed:
                            placed_keys.add(key)
                            revised_references[filename]["inherited"] += 1
                            for source, _, _ in candidates:
                                actual = effective(uid, source)
                                if actual is None:
                                    checks["revised_inferred_with_no_segment_date"] += 1
                                elif actual != catalog[uid]["type"]:
                                    extra_conditional[key].add(actual)

    grouped_direct, grouped_conditional = defaultdict(set), defaultdict(set)
    for key, primary in key_to_primary.items():
        grouped_direct[primary].update(direct[key])
        grouped_conditional[primary].update(conditional[key])
    grouped_conditional = {n: kinds - grouped_direct[n] for n, kinds in grouped_conditional.items()
                           if kinds - grouped_direct[n]}
    require(dict(grouped_direct) == data.direct and grouped_conditional == data.conditional,
            "Exact-key replay does not reconstruct the frozen D1 pairs")
    checks.update(revised_scenario_references=revised_references,
                  revised_keys_with_scenario_records=len(placed_keys),
                  revised_keys_catalogue_only=len(changed - placed_keys),
                  revised_catalogue_only_ns=sorted(n for n, row in white.items() if row["key"] not in placed_keys),
                  legacy_direct_pairs=sum(map(len, grouped_direct.values())),
                  legacy_conditional_pairs=sum(map(len, grouped_conditional.values())),
                  revised_keys_with_additional_direct=sum(bool(extra_direct[k] - direct[k]) for k in changed),
                  revised_keys_with_additional_conditional=sum(
                      bool(extra_conditional[k] - (direct[k] | conditional[k])) for k in changed))
    exact = {key: (direct[key] | extra_direct[key],
                   (conditional[key] | extra_conditional[key]) - (direct[key] | extra_direct[key]))
             for key in changed}
    require(all(d or c for d, c in exact.values()), "Revised white key without a documented type")
    normalized = {key: [sorted(d), sorted(c)] for key, (d, c) in sorted(exact.items())}
    checks["revised_key_type_pairs_sha256"] = sha256(json.dumps(normalized).encode("utf8")).hexdigest()
    return exact, checks


def _expand_white(data, white, exact):
    titles = dict(data.titles)
    direct = {n: set(kinds) for n, kinds in data.direct.items()}
    conditional = {n: set(kinds) for n, kinds in data.conditional.items()}
    ids = dict(data.aliases)
    by_text = {text: n for n, text in titles.items()}
    require(len(by_text) == len(titles), "Old titles are not unique")
    mapping = {}

    def add(n, here, extra):
        direct.setdefault(n, set()).update(here)
        alternatives = (conditional.get(n, set()) | extra) - direct[n]
        if alternatives:
            conditional[n] = alternatives
        else:
            conditional.pop(n, None)

    for n, row in sorted(white.items()):
        base_n = ids[n]
        key, text = row["key"], row["text"]
        here, extra = exact[key]
        require((here | extra) <= data.resources.keys(), f"Unprofiled type for {n}: {(here | extra) - data.resources.keys()}")
        if text not in by_text:
            test_n = OFFSET + n
            require(test_n not in titles and test_n not in ids, f"Reserved title ID collides: {test_n}")
            by_text[text] = test_n
            titles[test_n] = text
            ids[test_n] = test_n
        test_n = by_text[text]
        add(base_n, here, extra)
        add(test_n, here, extra)
        mapping[str(n)] = dict(**row, base_n=base_n, test_n=test_n,
                               direct=sorted(here), conditional=sorted(extra))
    require(all(direct.values()), "An expanded title has no direct portrait")
    expanded = SimpleNamespace(**(vars(data) | dict(titles=titles, direct=direct,
                                                    conditional=conditional, aliases=ids)))
    return expanded, mapping


def _expand_blue(rt, work, data, blue):
    paths, unit = paint.isolated(rt, work)
    require(unit == data.unit, "Original subtitle style changed")
    portraits = dict(data.portraits)
    by_key = defaultdict(list)
    for kind, resources in data.resources.items():
        definition, = resources["definitions"]
        by_key[definition["subtitle_key"]].append((kind, definition))

    evidence = {}
    with paint.painter(rt, paths) as render:
        for n, row in sorted(blue.items()):
            affected = by_key[row["key"]]
            require(affected, f"Unreferenced blue review key {n}")
            texts = [row["old"], row["text"]]
            if n in STRESS:
                texts.append(STRESS[n])
            variants = [dict(text=text, scales={}) for text in texts]
            for kind, definition in sorted(affected):
                require(definition["zh_subtitle"] == row["old"], f"Old blue string differs for {kind}")
                path = rt.p.GAME / "_packages" / definition["source"]
                desc = rt.p.yaml.load(path.read_bytes(), Loader=rt.p.yaml.CSafeLoader)
                require(desc["name_brief"] == row["key"], f"Blue key differs for {kind}")
                color = unit["unit_type_colors"][desc["faction"]]
                for scale, layout in sorted(data.layouts.items()):
                    anchor = (layout["title_anchor_after_shadow"][0], pos.anchor_for(unit["unit_type_h"], scale))
                    old = data.portraits[kind, scale]
                    top = dict(old.top)
                    for item in variants:
                        rec, canvas = render(unit["unit_type_font"], item["text"], scale, anchor, color)
                        require(not rec["missing"], f"Missing subtitle glyph at {n}/{scale}: {rec['missing']}")
                        edge = profiles.profile(canvas, True)
                        if item is variants[0]:
                            require(edge == old.top, f"Old subtitle raster differs at {kind}/{scale}")
                        for x, y in edge.items():
                            top[x] = min(top.get(x, y), y)
                        item["scales"].setdefault(str(scale), {})[kind] = dict(
                            font=rec["font"], px=rec["px"], bounds=rec["ink"]["bounds"],
                            ink_sha256=rec["ink"]["sha256"])
                    portraits[kind, scale] = profiles.Obstacle(old.right, top)
            evidence[str(n)] = dict(**row, types=sorted(k for k, _ in affected), variants=variants)

    @cache
    def get(types, scale, marker=False):
        selected = [portraits[kind, scale] for kind in types]
        if marker:
            selected.append(profiles.Obstacle(data.markers[scale], {}))
        return profiles.combine(selected)

    return portraits, get, evidence


def augment(rt, work, data, *, review=REVIEW, white_count=317, union=(5392, 270, 20, 5642)):
    """Add reviewed text and native subtitle envelopes to an unmodified Alpha 4 context."""
    entries, white, blue, sources = _review(review, white_count)
    exact, checks = _key_types(rt, data, entries, white)
    expanded, white_mapping = _expand_white(data, white, exact)
    expanded.portraits, expanded.get, blue_evidence = _expand_blue(rt, work, data, blue)
    unique = {row["text"] for row in white.values()}
    base_overlap = unique & set(data.titles.values())
    require((len(data.titles), len(unique), len(base_overlap), len(expanded.titles)) ==
            union, "Title union differs")
    metadata = dict(sources=sources, checks=checks, white=white_mapping, blue=blue_evidence,
                    counts=dict(white_revisions=len(white), blue_revisions=len(blue),
                                blue_candidate_stress=len(STRESS), base_titles=len(data.titles),
                                revised_distinct_titles=len(unique), overlapping_titles=len(base_overlap),
                                new_titles=len(unique - base_overlap), union_titles=len(expanded.titles),
                                direct_pairs=sum(map(len, expanded.direct.values())),
                                conditional_pairs=sum(map(len, expanded.conditional.values())),
                                affected_subtitle_types=sum(len(row["types"]) for row in blue_evidence.values())))
    return expanded, metadata
