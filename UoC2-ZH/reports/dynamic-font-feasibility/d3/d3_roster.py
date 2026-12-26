"""HQ detail names and initial resource-derived CP for Steam Build 25892462."""
from collections import Counter, defaultdict
from pathlib import Path
import re
import sys


D2 = Path(__file__).resolve().parents[1] / "d2"
if str(D2) not in sys.path:
    sys.path.insert(0, str(D2))

from d2_cases import BUILD, DEFAULT_ARCHIVE, DEFAULT_GAME, load_dictionary, locale_get, pinned, yaml_file
from d2_inventory import fingerprint


CODE = {
    "uoc2/game_world/hq_ctrl.pyc": "d78e6320b34fcdf22e12ad3c3da18f4f25a285cf3aafa38ee657ee236b763a00",
    "uoc2/state/entities/hq.pyc": "f1953576281ac6003341450793c8c47e5bbbe144915572c2d4182bb9df5940ef",
    "uoc2/state/entities_view/hq.pyc": "d7a0d4c1f0ea2baf6b13f7fa49ae374fed95445e497a190885455b6401cc0761",
    "uoc2/state/entities/data_validation/hq.pyc": "952a6fcc3cb4c443eebc919030120df4ee57010f206ffdf6b0bffc9ed2f0727e",
    "uoc2/state/scenario/variant_serialization.pyc": "2959464a8ff5cc7aee0bc7986e616f5bac4d4f7f212506735d6b296ea1dc6846",
}
INPUTS = {
    "variant_deletions": "88e166a39f047b07a4a564f4f712e99a1587e95619655d38145bf37f2be956de",
    "hq_tables": "f6bd4712cc95d8938310c0def8557965607a7c18fe90325eca17a67d35d46170",
    "templates": "eca0f5dace5c4fea38a5386fb3b13d1948e67e0e9e100caee9c9240da4ec6999",
    "generals": "ee54b951b60090ace9451df4cfe099073735296c3418f4136fab0b6d6f5cc804",
    "locales": "416225bb4f49ffd86b4da446f5d50c6d3bb08dfa969c20d076394d587b09b7b8",
}


def _source(root, file, hq):
    return f"{file.relative_to(root).as_posix()}#{hq['id']}"


def _initial_cp(record, template):
    """HQState 103, 128, 140 and 146–158; before Game.set_hqs_data."""
    if record is None:
        return None, None, None, "not_instanced"
    nominal = record.get("max_cp")
    max_source = "scenario" if nominal is not None else "template"
    if nominal is None:
        nominal = template.get("max_cp")
    if nominal is None:
        return record.get("cp"), None, None, "missing_max_cp"
    suppression = {3: 0, 2: 2}.get(record.get("supply", 0), nominal)
    available = nominal - suppression
    current = record.get("cp")
    return (available if current is None else current), available, nominal, max_source


def _row(root, dictionary, case, record, identities, templates, generals):
    kind, document, scenario, variant, scene, source, hq_id = case
    hq = record or {}
    identity = identities.get(hq_id)
    if identity is None:
        info = {}
        roster_source = ""
    else:
        roster, info = identity
        roster_source = _source(root, roster, info)
    # In campaign/standalone play, HQState reads the display names from get_doc_hq.
    brief_key = info.get("name_brief") or ""
    full_key = info.get("name_full") or ""
    super_brief_key = info.get("name_super_brief") or ""
    name_key = full_key or brief_key
    brief, full, name = (locale_get(dictionary, key) for key in (brief_key, full_key, name_key))
    template_id = hq.get("template")
    template = templates.get(template_id, {})
    general_id = hq.get("general")
    general_type = generals.get(general_id, {})
    general_key = general_type.get("name_brief") or ""
    cp, max_cp, nominal, max_source = _initial_cp(record, template)
    return dict(kind=kind, document=document, scenario=scenario, scene=scene, variant=variant, hq_id=hq_id,
                source=source, roster_source=roster_source, roster_missing=identity is None,
                inherited=kind == "variant" and "/variants/" not in source,
                name=name, name_key=name_key, brief=brief, brief_key=brief_key, full=full, full_key=full_key,
                scenario_brief_key=hq.get("name_brief") or "", super_brief=locale_get(dictionary, super_brief_key),
                super_brief_key=super_brief_key,
                nationality=info.get("nationality"), faction=template.get("faction"), template=template_id,
                general=locale_get(dictionary, general_key), general_key=general_key, general_id=general_id,
                general_full=locale_get(dictionary, general_type.get("name_full")),
                general_type_missing=general_id is not None and not general_type,
                cp=cp, max_cp=max_cp, nominal_max_cp=nominal, supply=hq.get("supply"), max_cp_source=max_source,
                cp_source=("explicit" if hq.get("cp") is not None else "constructor" if cp is not None else "unavailable"),
                cp_remaining_text="" if cp is None else str(cp),
                cp_total_text="" if max_cp is None else f"/{max_cp if max_cp > 0 else '-'}",
                persistent=hq.get("persistent"), turn_disbanded=hq.get("turn_disbanded"),
                trucks=hq.get("trucks"), fixed_range=hq.get("fixed_range"),
                on_map=hq.get("uv") is not None if record is not None else None)


def _scene_rows(root, tables, directory, variant, dictionary):
    original = directory / "hqs.yml"
    active = (variant or directory) / "hqs.yml"
    selected = [(active, row) for row in tables.get(active, [])]
    variant_name = variant.name if variant else ""
    if variant:
        omitted = set(yaml_file(variant / "deleted_entities.yml", {}).get("hqs", []))
        omitted.update(row["id"] for _, row in selected)
        # VariantSerialization.load_yaml places replacements first and then inherited rows.
        selected.extend((original, row) for row in tables.get(original, []) if row["id"] not in omitted)
    loc = yaml_file((variant or directory) / "locale.yml", {})
    scene = locale_get(dictionary, loc.get("scenario_name")) or directory.name
    for file, row in selected:
        yield variant_name, scene, _source(root, file, row), row


def collect(game: Path, base_zip: Path) -> tuple[list[dict], dict]:
    """Return detail samples before deduplication, with raw/effective coverage."""
    game = Path(game).resolve(strict=True)
    build = (game.parents[1] / "appmanifest_809230.acf").read_text("utf8")
    if not re.search(rf'"buildid"\s+"{BUILD}"', build):
        raise ValueError(f"司令部语料仅支持 Steam Build {BUILD}")
    for file, digest in CODE.items():
        pinned(game / "lib" / file, digest)
    dictionary = load_dictionary(Path(base_zip))
    root = game / "_packages"
    directories = sorted(p.parent for p in root.glob("*/data/*/*.usc/scenarios/*/main.yml"))
    variants = {scene: sorted(p.parent for p in scene.glob("variants/*/main.yml")) for scene in directories}
    all_scenes = {p for scene, changes in variants.items() for p in (scene, *changes)}
    stock = dict(hq_tables=sorted(root.glob("*/data/**/hqs.yml")),
                 variant_deletions=sorted(root.glob("*/data/*/*.usc/scenarios/*/variants/*/deleted_entities.yml")),
                 templates=sorted(root.glob("*/data/entity_types/hq_types/*.yml")),
                 generals=sorted(root.glob("*/data/entity_types/generals/*.yml")),
                 locales=[p / "locale.yml" for p in all_scenes])
    digests = {label: fingerprint(root, paths) for label, paths in stock.items()}
    if digests != INPUTS:
        raise ValueError("官方司令部名册、部署、模板、将领或场景标签变化")
    tables = {path: yaml_file(path, []) for path in stock["hq_tables"]}
    templates = {path.stem: yaml_file(path, {}) for path in stock["templates"]}
    generals = {path.stem: yaml_file(path, {}) for path in stock["generals"]}
    inventories = {path.parent: {row["id"]: (path, row) for row in rows} for path, rows in tables.items()
                   if path.parent.suffix == ".usc"}

    result = []
    for directory in directories:
        owner = directory.parent.parent
        document = owner.relative_to(root).as_posix()
        identities = inventories.get(owner, {})
        for variant in (None, *variants[directory]):
            kind = "variant" if variant else "scenario"
            for label, scene, source, hq in _scene_rows(root, tables, directory, variant, dictionary):
                case = (kind, document, directory.name, label, scene, source, hq["id"])
                result.append(_row(root, dictionary, case, hq, identities, templates, generals))

    for owner, identities in inventories.items():
        for path, hq in identities.values():
            case = ("catalogue", owner.relative_to(root).as_posix(), "", "", "", _source(root, path, hq), hq["id"])
            result.append(_row(root, dictionary, case, None, identities, templates, generals))

    by_text = defaultdict(set)
    for key, text in dictionary.items():
        if key.startswith(("id_hq_name_brief_", "id_hq_name_full_")):
            by_text[text].add(key)
    by_display = defaultdict(set)
    for row in result:
        row["same_name_keys"] = sorted(by_text[row["name"]] - {row["name_key"]})
        if row["name_key"]:
            by_display[row["name"]].add(row["name_key"])
    matches = {k: sorted(v) for k, v in sorted(by_display.items()) if len(v) > 1}
    kinds = Counter(row["kind"] for row in result)
    deployment = [row for row in result if row["kind"] != "catalogue"]
    summary = dict(build=int(BUILD), dictionary_version="v1.5.3", live_game_tested=False,
                   inventory=dict(hq_tables=len(tables), source_hq_records=sum(map(len, tables.values())),
                                  scenarios=len(directories), variants=sum(map(len, variants.values())),
                                  catalogue_rows=kinds["catalogue"], effective_scenario_rows=kinds["scenario"],
                                  effective_variant_rows=kinds["variant"], inherited_variant_rows=sum(r["inherited"] for r in result),
                                  template_files=len(templates), general_files=len(generals)),
                   coverage=dict(rows=len(result), unique_names=len(by_display),
                                 localized_names=sum(not name.startswith("ERR:") for name in by_display),
                                 used_name_keys=len({row["name_key"] for row in result if row["name_key"]}),
                                 deployment_unique_names=len({r["name"] for r in deployment}),
                                 deployment_used_name_keys=len({r["name_key"] for r in deployment if r["name_key"]}),
                                 full_name_rows=sum(bool(r["full_key"]) for r in result),
                                 short_name_fallback_rows=sum(bool(r["brief_key"] and not r["full_key"]) for r in result),
                                 deployment_full_name_rows=sum(bool(r["full_key"]) for r in deployment),
                                 deployment_short_name_fallback_rows=sum(bool(r["brief_key"] and not r["full_key"]) for r in deployment),
                                 deployment_without_general=sum(r["general_id"] is None for r in deployment),
                                 unique_general_names=len({r["general"] for r in deployment if r["general"]}),
                                 initial_cp=sorted({r["cp"] for r in deployment if r["cp"] is not None}),
                                 unplaced_rows=sum(r["on_map"] is False for r in deployment)),
                   missing=dict(rosters=sorted({r["source"] for r in result if r["roster_missing"]}),
                                name_keys=sorted({r["source"] for r in result if not r["name_key"]}),
                                templates=sorted({r["template"] for r in deployment if r["template"] not in templates},
                                                 key=lambda value: value or ""),
                                general_types=sorted({r["general_id"] for r in result if r["general_type_missing"]}),
                                localized_names=sorted({r["name_key"] for r in result if r["name"].startswith("ERR:")}),
                                deployed_localized_names=sorted({r["name_key"] for r in deployment if r["name"].startswith("ERR:")}),
                                localized_generals=sorted({r["general_key"] for r in result if r["general"].startswith("ERR:")}),
                                deployment_cp=sorted({r["source"] for r in deployment if r["cp"] is None})),
                   scenario_brief_disagreements=sorted({r["source"] for r in deployment
                                                        if r["scenario_brief_key"] != r["brief_key"]}),
                   paired_display_keys=matches, source_sha256=digests, code_sha256=CODE.copy(),
                   boundaries=["词典中的同译只作形状与调用联查。",
                               "CP 以关卡明示的基准和初始补给计算，前于回合补给更新。period 或难度的模板替换、战役继承及存档状态未覆盖。",
                               "名册无战场实例，指挥点留空。开局部署与显式或继承变体经过原版关系拼接。",
                               "on_map 仅表示资源内有坐标，turn_disbanded 保留原值，不推断当回合可见性或增援资格。"])
    return result, summary
