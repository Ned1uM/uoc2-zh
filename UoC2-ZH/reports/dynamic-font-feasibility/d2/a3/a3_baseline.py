"""Compare A3 with the exact archived A2, keeping stock and patched geometry separate."""
from hashlib import sha256
import json
from pathlib import Path


A2 = Path(__file__).resolve().parents[1] / "a2"
REPORT_SHA256 = "b1bb16b23741a94753f935cd2fe27d2de2192920ef779302cb5853e3f9b698b9"
FACES = {
    "objective.objective_font": "primary",
    "objective.subtitle_font": "primary",
    "objective.bonus_name_font": "bonus",
    "objective.bonus_description_font": "description",
    "score.objective_font": "score",
    "score.objective_font_turns": "description",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load() -> dict:
    raw = (A2 / "a2.json").read_bytes()
    require(sha256(raw).hexdigest() == REPORT_SHA256, "Alpha 2 report changed")
    old = json.loads(raw)
    for name, digest in old["artifacts_sha256"].items():
        require(sha256((A2 / name).read_bytes()).hexdigest() == digest, f"Changed Alpha 2 {name}")
    iso = old["isolation"]
    meta = json.loads((A2.parents[3] / "release/enhanced-v1.0.0-rc.1/manifest.json").read_bytes())
    require(meta["base_version"] == "v1.5.3" and meta["components"] == ["D1"]
            and meta["build"] == iso["build"] and meta["base_zip_sha256"] == iso["base_zip_sha256"]
            and meta["zip_sha256"] == iso["d1_zip_sha256"]
            and meta["base_yaml_sha256"] == iso["states"]["d1_d2"]["dictionary_sha256"],
            "Alpha 2 pairing changed")
    return old


def unchanged(old, new, keys, section):
    for key in keys:
        require(new[key] == old[key], f"Changed Alpha 2 reference: {section}.{key}")


def check_mount(base, iso, fonts):
    unchanged(base, iso, ("build", "base_zip_sha256", "d1_zip_sha256", "styles_checked",
                          "mounted_callback", "d1_unchanged", "withdrawn", "live_game_tested"), "isolation")
    changes = set(base["sheet_changes"]) | {"objective.side_padding"}
    require(len(iso["sheet_changes"]) == 7 and set(iso["sheet_changes"]) == changes,
            "Unexpected Alpha 3 sheet scope")
    for phase, prior in base["states"].items():
        state = iso["states"][phase]
        unchanged(prior, state, ("packages", "patches", "dictionary_sha256", "unchanged_styles"), phase)
        unchanged(prior["opened"], state["opened"], ("unit.unit_font",), phase)
        require(state["objective_side_padding"] == (8 if phase == "d1_d2" else 12),
                f"Incorrect objective padding in {phase}")
    require(set(fonts) == set(FACES.values()), "Expected four Alpha 3 faces")
    mounted = iso["states"]["d1_d2"]["opened"]
    paths = {}
    for style, panel in FACES.items():
        item = mounted[style]
        unchanged(base["states"]["d1_d2"]["opened"][style], item, ("size", "style"), style)
        path = item["path"].removeprefix("UoC2-ZH-Enhanced/")
        require(item["sha256"] == fonts[panel]["sha256"] == iso["added_sha256"][path]
                and paths.setdefault(panel, path) == path, f"Incorrect shared face: {style}")
    require(len(set(paths.values())) == 4 and set(paths.values()) ==
            {path for path in iso["added_sha256"] if path.endswith(".ttf")}, "Unexpected font inventory")


def compare(report: dict) -> dict:
    old = load()
    unchanged(old, report, ("reference_scale", "live_game_tested", "wheel_sha256", "d1", "inventory",
                            "controls", "shared", "legend"), "context")
    check_mount(old["isolation"], report["isolation"], report["fonts"])
    for panel, prior in old["widths"].items():
        for group in ("scales", "supplement"):
            for scale, before in prior.get(group, {}).items():
                now = report["widths"][panel][group][scale]
                label = f"{panel}.{group}.{scale}"
                unchanged(before, now, ("rows", "overflow_before", "minimum_gap_before"), label)
                # The two objective margins each shrink from 12 to 8. Score is unchanged.
                gain = 0 if panel == "score" else 8 * int(scale) // 100
                require(now["budget"] == before["budget"] + gain, f"Wrong budget: {label}")
                require(now["overflow_after"] == 0 and now["minimum_gap_after"] >= 0, f"Overflow: {label}")

    prior, vertical = old["vertical"], report["vertical"]
    unchanged(prior, vertical, prior.keys() - {"scales"}, "vertical")
    overlaps = {}
    for scale, before in prior["scales"].items():
        now = vertical["scales"][scale]
        unchanged(before, now, ("before_overlap", "before_touch_only", "max_shared_pixels_before"), scale)
        require(not any(now[k] for k in ("new_overlap", "increased_existing_overlap", "new_contact"))
                and 0 <= now["after_overlap"] <= before["after_overlap"]
                and 0 <= now["max_shared_pixels_after"] <= before["max_shared_pixels_after"],
                f"Bonus vertical regression at {scale}%")
        overlaps[scale] = dict(a2=before["after_overlap"], a3=now["after_overlap"])
    return dict(report_sha256=REPORT_SHA256, artifacts_sha256=old["artifacts_sha256"],
                d1_unchanged=True, overflow_after=0, bonus_overlap=overlaps)
