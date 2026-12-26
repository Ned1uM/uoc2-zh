"""Audit the unsplit d2_cases corpus against the stock Build 25892462 tables."""
from collections import Counter
from hashlib import sha256
from pathlib import Path

from d2_cases import BUILD, yaml_file


OBJECTIVES = "38b2d7cb768d1e2749e125c5cccf6327b3da8fef71dfa2e1bfb401ad58cf7a10"
INPUTS = "91c92b1eaff0fabb929294d1ff4428ae1044692d0fc28fcb7b01baca16f8a8f5"


def fingerprint(root, paths):
    """SHA256 of sorted UTF-8 '<file SHA256 or ->  <relative POSIX path>\n' rows."""
    digest = sha256()
    for name in sorted(path.relative_to(root).as_posix() for path in paths):
        path = root / name
        value = sha256(path.read_bytes()).hexdigest() if path.is_file() else "-"
        digest.update(f"{value}  {name}\n".encode("utf8"))
    return digest.hexdigest()


def inventory(game: Path, cases: list[dict]) -> dict:
    """Build and presenter checks run in d2_cases.cases before this audit."""
    root = game / "_packages"
    tables = sorted(root.glob("*/data/**/objectives.yml"))
    inputs = set(tables)
    for path in tables:
        folder = path.parent
        if folder.parent.name == "variants":
            inputs.update(folder / f for f in ("main.yml", "locale.yml", "deleted_entities.yml"))
            folder = folder.parent.parent
        inputs.update((folder / "main.yml", folder / "locale.yml"))
    if fingerprint(root, tables) != OBJECTIVES or fingerprint(root, inputs) != INPUTS:
        raise ValueError(f"Stock scenario paths or bytes differ from Build {BUILD}")

    records = {}
    for path in tables:
        for row in yaml_file(path, []):
            source = f"{path.relative_to(root).as_posix()}#{row['id']}"
            if source in records:
                raise ValueError(f"Duplicate objective: {source}")
            records[source] = row
    names = {}
    panels = Counter()
    for sample in cases:
        panel, source = sample["panel"], sample["source"]
        raw = records[source]
        title_panel = "primary" if raw["primary"] else "bonus"
        if (panel not in (title_panel, "score") or sample["key"] != raw["name_brief"]
                or sample["model"] != raw["model"]["type"]):
            raise ValueError(f"Unexpected {panel} sample for {source}")
        if not sample["name"].strip() or any("ERR:" in sample[k] for k in
                                             ("scene", "name", "suffix", "value", "description")):
            raise ValueError(f"Missing localized text for {source}")
        if names.setdefault((source, panel), sample["name"]) != sample["name"]:
            raise ValueError(f"Unstable {panel} title for {source}")
        panels[panel] += 1

    # A record can reappear in a variant and in many states. Count it only once.
    english = Counter()
    for source, row in records.items():
        name = names.get((source, "primary" if row["primary"] else "bonus"))
        score = names.get((source, "score"))
        if not name or not score:
            raise ValueError(f"Missing objective or score sample for {source}")
        model = row["model"]["type"]
        expected = {"unit_kill": f"Destroy {name}", "unit_survive": f"Keep {name} Alive"}.get(model, name)
        if score != expected:
            raise ValueError(f"Score template changed for {source}")
        if score != name:
            english["Destroy" if model == "unit_kill" else "Keep ... Alive"] += 1
        if not row["name_brief"].startswith("id_"):
            if name != row["name_brief"]:
                raise ValueError(f"Stock literal changed for {source}")
            english[name] += 1
    return dict(build=int(BUILD), tables=len(tables), records=len(records),
                objectives_sha256=OBJECTIVES, inputs_sha256=INPUTS,
                panels=dict(panels), samples=len(cases), missing=0, english=dict(english))
