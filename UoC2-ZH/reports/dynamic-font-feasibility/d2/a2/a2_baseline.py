"""Compare measured Alpha 2 results with the immutable Alpha 1 offline evidence."""
from hashlib import sha256
import json
from pathlib import Path


A1 = Path(__file__).resolve().parents[1]
REPORT_SHA256 = "9b6d2e477c6ce456a9b05446ae4a1ba2ca85c200509e209016f6f73e557c95b3"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def load() -> dict:
    raw = (A1 / "d2-a1.json").read_bytes()
    require(sha256(raw).hexdigest() == REPORT_SHA256, "Alpha 1 report changed")
    old = json.loads(raw)
    for filename, digest in old["artifacts_sha256"].items():
        require(sha256((A1 / filename).read_bytes()).hexdigest() == digest, f"Changed Alpha 1 {filename}")
    iso = old["isolation"]
    manifest = A1.parents[2] / "release/enhanced-v1.0.0-rc.1/manifest.json"
    pair = json.loads(manifest.read_bytes())
    require(pair["base_version"] == "v1.5.3" and pair["components"] == ["D1"]
            and pair["build"] == iso["build"] and pair["base_zip_sha256"] == iso["base_zip_sha256"]
            and pair["zip_sha256"] == iso["d1_zip_sha256"]
            and pair["base_yaml_sha256"] == iso["states"]["d1_d2"]["dictionary_sha256"]
            and iso["mounted_callback"] and iso["withdrawn"] and iso["d1_unchanged"]
            and len(iso["sheet_changes"]) == 4, "Alpha 1 pairing or mount differs")
    return old


def unchanged(old, new, keys, section):
    for key in keys:
        require(new[key] == old[key], f"Changed Alpha 1 reference: {section}.{key}")


def compare(report: dict) -> dict:
    old = load()
    unchanged(old, report, ("reference_scale", "live_game_tested", "wheel_sha256"), "context")
    for key in ("d1", "inventory", "controls"):
        unchanged(old[key], report[key], old[key], key)
    base, iso = old["isolation"], report["isolation"]
    unchanged(base, iso, ("build", "base_zip_sha256", "d1_zip_sha256", "styles_checked",
                          "mounted_callback", "d1_unchanged", "withdrawn", "live_game_tested"), "isolation")
    changes = set(base["sheet_changes"]) | {"objective.subtitle_font.font_family",
                                           "score.objective_font_turns.font_family"}
    require(set(iso["sheet_changes"]) == changes, "Unexpected Alpha 2 sheet scope")
    for phase, prior in base["states"].items():
        current = iso["states"][phase]
        unchanged(prior, current, ("packages", "patches", "dictionary_sha256"), phase)
        unchanged(prior["opened"], current["opened"], ("unit.unit_font",), phase)

    for panel, prior in old["widths"].items():
        for group in ("scales", "supplement"):
            for scale, before in prior.get(group, {}).items():
                now = report["widths"][panel][group][scale]
                label = f"{panel}.{group}.{scale}"
                unchanged(before, now, ("rows", "budget", "overflow_before", "minimum_gap_before"), label)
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
        overlaps[scale] = dict(a1=before["after_overlap"], a2=now["after_overlap"])
    return dict(report_sha256=REPORT_SHA256, artifacts_sha256=old["artifacts_sha256"],
                d1_unchanged=True, overflow_after=0, bonus_overlap=overlaps)
