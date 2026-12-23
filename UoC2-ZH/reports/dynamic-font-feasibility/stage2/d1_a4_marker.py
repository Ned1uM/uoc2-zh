"""Fail-closed proof of one inactive campaign emblem in the official roster."""

import json
from types import SimpleNamespace as NS

from d1_paint import require


NUMBER = 11236
KEY = "id_unit_name_brief_17_dot__SS_minus_PzGr__singlequote_GvB_singlequote_"
TITLE = "党卫军第17“古兹·冯·伯利辛根”装甲掷弹兵师"
KIND = "ss_pzgr_42"
ROOTS = {
    "base/data/scenarios/nordwind.usc": (11, None),
    "base/data/campaigns/france.usc": (228, "allies"),
    "base/data/campaigns/west.usc": (228, "allies"),
}
RECORD_FILES = ("units.yml", "enroute_units.yml", "prepositioned_assets.yml")
FLOW = {
    "uoc2/state/campaign/campaign.pyc": "0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    "uoc2/state/campaign/campaign_doc.pyc": "d2fc1b494bb1c7f1a6a32cde44702d3bd61965fe9b01898ef9962816376d826c",
    "uoc2/state/campaign/segments.pyc": "e5d7e89608c901d352f92be99eb60e89ddd1070de8e720b5885cbdaf20dfbea4",
    "uoc2/state/entities_view/unit.pyc": "6df9ef8d0d0e74399e03647bb3464b010ac72d6cf8501a352b78c7fd4d6d7434",
    "uoc2/state/game/game.pyc": "5786c31e62d79e3f9096ecaf7bbbe1ef0826911204aa3e8f8e7f7fed7af40e21",
    "uoc2/common/sheets/unit_sheet.pyc": "af87b3afad34a94f80ebafeb43761aaef3ee08ed6efaa00dc9a17ab907feadb6",
}


def _check_title(data, words):
    aliases = {n for n, primary in data.aliases.items() if primary == NUMBER}
    require(data.titles.get(NUMBER) == TITLE and sum(text == TITLE for text in data.titles.values()) == 1
            and aliases == {NUMBER}
            and data.direct.get(NUMBER) == {KIND} and not data.conditional.get(NUMBER),
            "Review the inactive-emblem title, aliases and type pairs")
    require([key for key, value in words.items() if value == TITLE] == [KEY],
            "Another localization key can emit the inactive-emblem title")


def _check_record(unit, expected_id, source):
    require(unit.get("id") == expected_id and unit.get("type") in (None, KIND)
            and unit.get("name_brief") in (None, KEY), f"Unit identity or type changed in {source}")


def _read_references(packages):
    """Locate the one key and fail on a literal copy or an unreviewed location."""
    key = KEY.encode()
    literal = TITLE.encode()
    escaped = json.dumps(TITLE, ensure_ascii=True)[1:-1].encode()
    references = {}
    for section in ("campaigns", "scenarios"):
        for root in sorted(packages.glob(f"*/data/{section}/*.usc")):
            path = root.relative_to(packages).as_posix()
            for file in root.rglob("*.yml"):
                blob = file.read_bytes()
                require(literal not in blob and escaped not in blob.lower(),
                        f"Review literal title in {file.relative_to(packages).as_posix()}")
                if key in blob:
                    require(path in ROOTS and file.name in RECORD_FILES, f"Unreviewed title reference in {path}")
                    references.setdefault(path, set()).add(file)
    require(references.keys() == ROOTS.keys(), "Known title sources changed")
    return references


def proof(rt, data):
    """Prove the exception against stock scenarios and the pinned native flow."""
    p = rt.p
    for path, digest in FLOW.items():
        require(p.sha(p.LIB / path) == digest, f"Review changed emblem flow in {path}")
    words = p.yaml.load((p.INSTALLED / rt.iso.LANGUAGE_FILE).read_bytes(), Loader=p.yaml.CSafeLoader)
    _check_title(data, words)

    packages = p.GAME / "_packages"
    type_rel = f"data/entity_types/unit_types/{KIND}.yml"
    type_sources = list(packages.glob(f"*/{type_rel}"))
    require(type_sources == [p.BASE / type_rel], "The checked unit type was overridden")

    def read(file):
        return p.yaml.safe_load(file.read_bytes())

    unit_type = NS(**read(p.BASE / type_rel))
    require(unit_type.faction == "axis", "The checked unit faction changed")
    for file in packages.glob("*/data/entity_types/unit_type_upgrades.yml"):
        require(all(type_name != KIND for chain in read(file) for type_name, _ in chain),
                "Review a dated upgrade of the checked unit type")
    references = _read_references(packages)
    faction_ids = p.native("uoc2/state/campaign/campaign_doc.pyc", "CampaignDoc._player_faction_unit_ids", {})
    transfers = p.native("uoc2/state/campaign/segments.pyc", "_Segment.get_unit_upgrades", {})
    contexts = []
    for relative, (unit_id, player) in ROOTS.items():
        root = packages / relative
        local_title_files = references[relative]
        root_units = read(root / "units.yml")
        definitions = [u for u in root_units if u.get("name_brief") == KEY or u.get("id") == unit_id]
        require(len(definitions) == 1 and definitions[0].get("name_brief") == KEY
                and definitions[0].get("type") == KIND, f"Campaign definition changed in {relative}")
        _check_record(definitions[0], unit_id, relative)
        main = read(root / "main.yml")
        require(main.get("player_faction") == player, f"Player faction changed in {relative}")

        # Include inherited IDs even if the scenario does not repeat the localization key.
        found_sources = {root / "units.yml"}
        deployed = 0
        for name in RECORD_FILES:
            for file in (root / "scenarios").rglob(name):
                for record in read(file) or []:
                    unit = record if name == "units.yml" else (record.get("unit") or {})
                    if unit.get("id") == unit_id or unit.get("name_brief") == KEY:
                        _check_record(unit, unit_id, file.relative_to(root).as_posix())
                        if unit.get("name_brief") == KEY:
                            found_sources.add(file)
                        deployed += 1
        require(local_title_files == found_sources and deployed > 0, f"Unexpected title reference in {relative}")

        segment_files = list(root.rglob("unit_types.yml"))
        for file in segment_files:
            rules = read(file) or {}
            require(not ({unit_id, str(unit_id), KIND} & rules.keys())
                    and all(unit_id not in (before, after)
                            for before, after in transfers(NS(_unit_types=rules))),
                    f"Review a segment transfer for {relative}")

        if player is not None:
            doc = NS(player_faction=player, unit_types=NS(get_type=lambda _: unit_type),
                     units={unit_id: NS(id=unit_id, type=KIND)})
            require(unit_id not in faction_ids(doc), f"Unit can enter the future appearance list in {relative}")
        contexts.append(dict(source=relative, unit_id=unit_id, type=KIND, player_faction=player,
                             reason="standalone" if player is None else "excluded_player_faction",
                             deployment_records=deployed, checked_segment_tables=len(segment_files)))
    return dict(inactive_markers=[NUMBER], title=TITLE, key=KEY, contexts=contexts,
                scope="Build 25892462 official scenarios and campaigns with the v1.5.1 dictionary",
                third_party_and_player_renames_checked=False, flow_sha256=FLOW.copy())
