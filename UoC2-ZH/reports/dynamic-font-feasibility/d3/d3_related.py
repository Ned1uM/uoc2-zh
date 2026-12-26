"""Separate static probes for the selector and the reinforcement UI, not live hit tests."""
from collections import Counter
import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path

from d3_metrics import SCALES
from d3_roster import fingerprint, load_dictionary, pinned, yaml_file

DEPENDENCIES = {
    "lib/uoc2/game_world/ctrl.pyc": "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    "lib/engine/ui/custom/hq_selector.pyc": "a73885f3cd2f25ae4b1ee6db4e76ae5490f6a16ae9823f51cff858975ef597f4",
    "_packages/base/config/ui/css/tooltip_enroute_hq.css": "3c004af7bad6c0506cd0ff7574a2af1973cc57e4a83067d2daf3e1142e4aa3c0",
    "_packages/base/config/ui/css/game_enroute_menu.css": "8b23528a4a62ca05cf646cfdb4b553c4f65db087532d55e2f38e8f76a884575b",
    "_packages/base/config/ui/custom/hq_selector_button_bg/default.yml":
        "5316566c3e0762f608198ce592dfd1650bbfc63b5c410a9dca8119e665333974",
}
DOCS = "4b8997a918ee8bfa1e4218b4e0df142da3e30f0d75bb37965f63f6373c996f82"


def button(text, font):
    # HQ selector custom painter: only a natural-size hypothesis for the central label.
    shown, px = text[:3], 42 if len(text) <= 2 else 27
    w, _, a = font.mask(shown, px)
    ink = [i % w for i, v in enumerate(a) if v >= 128]
    return dict(text=shown, px=px, width=w, first_ink=min(ink), last_ink=max(ink))


def _measures(font, candidates, dictionary, scale):
    # These are advances before wrapping. An excess is not proof of a clipped tooltip.
    def widest(values, px, face="serif"):
        rows = [(font.size(t, px * scale // 100, face)[0], t) for t in values if t]
        width, text = max(rows)
        return dict(width=width, example=text)
    fmt = dictionary["id_range_trucks"]
    ranges = [fmt.format(mp, trucks) for mp, trucks in ((8, 2), (10, 3))]
    return dict(list_name=widest({x["brief"] for x in candidates}, 15),
                tooltip_name=widest({x["full"] for x in candidates}, 14, "serif_bold"),
                tooltip_cp=widest({dictionary["id_command_points_turn"].format(x["max_cp"])
                                   for x in candidates}, 14),
                tooltip_limit=170 * scale // 100,
                range_widths={s: font.size(s, 14 * scale // 100, "serif")[0] for s in ranges})


def verify(game, base_zip, font, rows, stats):
    for path, h in DEPENDENCIES.items():
        pinned(game / path, h)
    root = game / "_packages"
    docs = {r["document"]: root/r["document"]/"main.yml" for r in rows}
    if fingerprint(root, docs.values()) != DOCS:
        raise ValueError("Player-faction references changed")
    faction = {key: yaml_file(path, {}).get("player_faction") for key, path in docs.items()}
    matching = [r for r in rows if faction[r["document"]] and faction[r["document"]] == r["faction"]]
    raw = [r for r in rows if not r["inherited"]]
    queue = [r for r in rows if not r["on_map"]]
    player = [r for r in matching if not r["on_map"]]
    selector = {r["super_brief"] for r in matching}
    samples = {s: button(s, font) for s in ("NW", "WF", "2B", "5TA", "DAK")}
    details = {r["name"] for r in matching}
    over = {n for n in details if stats[150, 20]["hq_name"][n]["lost_ink_x"]}
    # Compare exact strings only. This cannot prove two font configurations interchangeable.
    pairs = Path(__file__).resolve().parents[1] / "stage2/d1-a7-candidate-pairs.csv"
    titles = {r["title"] for r in csv.DictReader(StringIO(pairs.read_text(encoding="utf-8-sig")))}
    if len(titles) != 5412 or sha256(pairs.read_bytes()).hexdigest() != (
            "fdd8f5d2e4d5b4f603f7adbb5447b0711adcf73aba03e6b1037c61daf265f8a3"):
        raise ValueError("Unexpected D1 reference population")
    words = load_dictionary(base_zip)
    cases = {}
    for scenario, brief in (("kasserine", "德国非洲军"), ("novorossiysk", "新罗西斯克海军基地"),
                            ("merkur", "第11航空军"), ("importer", "叙利亚特遣军")):
        match = next(r for r in player if r["scenario"] == scenario and r["brief"] == brief and not r["variant"])
        cases[scenario] = {k: match[k] for k in ("scene", "brief", "full", "super_brief", "general", "trucks",
                                                  "max_cp", "turn_disbanded", "on_map")}
    return dict(input_sha256=DEPENDENCIES | {"documents": DOCS, "d1_pairs": sha256(pairs.read_bytes()).hexdigest()},
                detail=dict(faction_matches=len(matching), distinct=len(details),
                            horizontal_ink_loss=len(over), affected_rows=sum(r["name"] in over for r in matching),
                            without_fixed_faction=sum(not faction[r["document"]] for r in rows),
                            with_coordinate=sum(r["on_map"] for r in matching)),
                raw_super_brief_keys=len({r["super_brief_key"] for r in raw}),
                selector=dict(matching_names=len(selector), over_three=sorted(s for s in selector if len(s)>3),
                              longest=max((button(s, font)["width"], s) for s in selector),
                              samples_150=samples, final_button_positions_verified=False),
                enroute=dict(raw_without_coordinates=sum(not r["on_map"] for r in raw),
                             rows=len(queue), missing_full=sum(not r["full"] for r in queue),
                             matching=len(player), matching_missing_full=sum(not r["full"] for r in player),
                             trucks=dict(sorted(Counter(str(r["trucks"]) for r in queue).items())),
                             initial_examples=cases, actual_eligibility_verified=False,
                             scales={str(s): _measures(font, queue, words, s) for s in SCALES}),
                d1_exact_overlap=sorted({r["name"] for r in rows} & titles),
                d1_overflow_overlap=sorted({r["name"] for r in rows if stats[150, 20]["hq_name"][r["name"]]["lost_ink_x"]}
                                           & titles))
