"""Validate the archived experiment without importing the game or running probe.py."""
from pathlib import Path
import hashlib
import json


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def verify(data):
    manifest = load(PROJECT / "release/v1.5.1/manifest.json")
    snapshot = PROJECT / "translation_status.json"
    rows = {row["n"]: row["text"] for row in load(snapshot)["entries"]}
    check(hashlib.sha256(snapshot.read_bytes()).hexdigest() == manifest["status_sha256"],
          "Use the v1.5.1 snapshot to validate the baseline")
    check(str(data["build"]) == str(manifest["build"]) == "25892462", "Build mismatch")
    check(data["before_hashes"] == data["after_hashes"] and data["baseline_unchanged"],
          "Recorded fingerprints changed")
    check(data["before_hashes"]["installed_localization_sha256"] == manifest["yaml_sha256"],
          "Language fingerprint mismatch")
    resource = data["resource_probe"]
    check(resource["baseline_color"] == resource["reverted_color"] != resource["probe_color"]
          and resource["font_size_sequence"] == [22, 22, 22]
          and resource["all_other_style_values_equal"] and not resource["live_game_loaded"],
          "Unexpected resource control")
    probe = data["text_probe"]
    for scale, budget in [(100, 232), (150, 349)]:
        sample = probe[f"unit_{scale}"]
        check(sample["synthetic_safe_width"] == budget, "Unexpected simulated width")
        for field, sizes in [("native_sequence", [22, 22, 22]),
                             ("prototype_sequence", [22, 16, 22])]:
            seq = sample[field]
            check([x["n"] for x in seq] == [14796, 12409, 14796]
                  and [x["logical_size"] for x in seq] == sizes
                  and all(rows[x["n"]] == x["text"] for x in seq), field)
        check((sample["boundary_fit"], sample["one_pixel_over"]) == (22, 21),
              "Boundary result changed")
        low, high = sample["synthetic_vertical_bounds"]
        results = {}
        for case in sample["extra_samples"]:
            n = case["n"]
            check(n not in results and case["text"] == rows[n], f"Bad case {n}")
            attempts = case["attempts"]
            selected = None
            for index, a in enumerate(attempts):
                r = a["rect"]
                check(a["logical_size"] == 22 - index >= 16, f"Skipped size {n}")
                check(r["x"] + r["w"] == sample["optimistic_anchor_px"], f"Anchor {n}")
                fits = r["w"] <= budget and low <= r["y"] and r["y"] + r["h"] <= high
                check(fits == a["fits"], f"Geometry {n}")
                if fits:
                    check(index == len(attempts) - 1, f"Skipped first fit {n}")
                    selected = a["logical_size"]
            if selected is None:
                check(len(attempts) == 7 and case["status"] == "overflow" and
                      case["excess_at_minimum"] == attempts[-1]["rect"]["w"] - budget,
                      f"Overflow {n}")
            else:
                check(case["status"] == "fits" and case["logical_size"] == selected
                      and case["rect"] == attempts[-1]["rect"], f"Selection {n}")
            results[n] = selected
        check(results == {13211: 17, 12409: 16, 14018: 16, 10798: None,
                          10379: None, 10848: 18, 14796: 22}, f"Cases at {scale}%")
        print(f"{scale}%: 1 unchanged, 4 improved, 2 overflow")
    hq = probe["hq_estimate"]
    check(hq["text"] == rows[4197] and max(a["logical_size"] for a in hq["sizes"]
          if a["rect"]["w"] <= hq["illustrative_budget"]) == 15, "HQ estimate")
    objective = probe["objective_estimate"]
    check(objective["text"] == rows[5947], "Objective text")
    gaps = {}
    for case in objective["cases"]:
        free = objective["illustrative_name_and_deadline_budget"] - case["deadline_width"] - 6
        check(case["overflow"] and free == case["name_allowance"], "Deadline width")
        gaps[case["turn_example"]] = case["minimum_size_width"] - free
    check(gaps == {3: 61, 4: 61, 10: 71}, "Objective estimates")
    print("HQ estimated size 15. Objective deficits (px):", gaps)
    print("Offline record consistent. No runtime or live UI tested.")


if __name__ == "__main__":
    verify(load(HERE.parent / "probe-evidence.json"))
