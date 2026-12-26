"""Frozen v1.5.3 controls for UI-01 and UI-09. No live map or scoring test."""
from hashlib import sha256


PLACE = "克拉斯诺格瓦尔杰伊斯克"
BRIEF = "id_objective_name_brief_Krasnogvardeysk"
LABELS = {
    "5947": (BRIEF, PLACE),
    "1667": ("id_cities_label_Krasnogvardeysk", PLACE),
    "8990": ("id_super_tooltip_milestone_moscow_we_bring_you_bread", f"在柳班进攻战关卡中占领{PLACE}\n"),
}
SCENES = {
    "leningrad_novgorod": ("primary", 50, {"classic": 2, "normal": 3, "easy": 4}),
    "lyuban_offensive": ("bonus", 20, {"classic": 12, "normal": 13, "easy": 14}),
}
UI09_SHA = "ec5b6aea020dacaa0e177be811125cc47e06026104685bf7e6e2f7aa365c48d9"


def place_samples(rows):
    evidence = {}
    for scene, (panel, points, deadlines) in SCENES.items():
        samples = [r for r in rows if r["scenario"] == scene]
        required = {(level, phase, field) for level in deadlines for phase in ("opening", "deadline")
                    for field in (panel, "score")}
        required.update(("classic", "captured", field) for field in (panel, "score"))
        if panel == "bonus":
            required.update(("classic", "failed", field) for field in (panel, "score"))
        for row in samples:
            level, phase, field = row["difficulty"], row["phase"], row["panel"]
            turn = deadlines[level]
            required.discard((level, phase, field))
            strike = phase in ("captured", "failed")
            suffix = description = value = ""
            if field == "bonus":
                description = f"最迟第{turn}回合占领并守住"
            elif phase == "opening":
                suffix = f" （第 {turn} 回合）"
            if field == "score":
                if phase == "deadline":
                    suffix = f" ({points})"
                awarded = {"captured": points, "failed": 0}.get(phase, "-")
                value = f"{awarded}/{points}"
            expected = dict(name=PLACE, deadline=turn, suffix=suffix, value=value, description=description,
                            strike=strike, strike_description=strike and field == "bonus",
                            strike_value=False, strike_suffix=False)
            if field not in (panel, "score") or any(row[k] != v for k, v in expected.items()):
                raise ValueError(f"UI-01 text or strike changed: {scene} {level} {phase} {field}")
        if required:
            raise ValueError(f"Missing UI-01 samples for {scene}: {sorted(required)}")
        evidence[scene] = dict(panel=panel, score=points, deadlines=deadlines, samples=len(samples),
                               strike_phases=sorted({r["phase"] for r in samples if r["strike"]}),
                               strike_levels=sorted({r["difficulty"] for r in samples if r["strike"]}))
    return evidence


def score_templates(dictionary, cases):
    names = set()
    for row in cases:
        if row["panel"] != "score" or row["model"] not in ("unit_kill", "unit_survive"):
            continue
        brief = dictionary[row["key"]]
        expected = f"Destroy {brief}" if row["model"] == "unit_kill" else f"Keep {brief} Alive"
        if row["name"] != expected:
            raise ValueError(f"Unexpected UI-09 name for {row['source']}")
        names.add((row["source"], row["key"], row["name"]))
    # Include table-relative record identity so a substitution cannot hide behind equal counts.
    data = "".join("\t".join(entry) + "\n" for entry in sorted(names))
    tables = len({source.split("#")[0] for source, _, _ in names})
    keys = len({key for _, key, _ in names})
    digest = sha256(data.encode("utf8")).hexdigest()
    if (tables, len(names), keys) != (20, 26, 24) or digest != UI09_SHA:
        raise ValueError("Incomplete or modified UI-09 score controls")
    return dict(tables=tables, records=len(names), keys=keys, sha256=digest)


def controls(dictionary: dict, cases: list[dict]) -> dict:
    labels = {}
    for number, (key, expected) in LABELS.items():
        value = dictionary[key]
        if value != expected:
            raise ValueError(f"Changed UI-01 label: {key}")
        labels[number] = dict(key=key, text=value, sha256=sha256(value.encode("utf8")).hexdigest())
    rows = [row for row in cases if row["key"] == BRIEF]
    if {row["scenario"] for row in rows} != set(SCENES):
        raise ValueError("UI-01 scenario coverage changed")
    return dict(ui01=dict(labels=labels, scenes=place_samples(rows), map_and_milestone="dictionary_only"),
                ui09=score_templates(dictionary, cases))
