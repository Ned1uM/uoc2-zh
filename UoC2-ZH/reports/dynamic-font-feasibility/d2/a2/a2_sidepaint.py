"""Native side runs in D2 Alpha 2. No edits to the game or the installed packages."""
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
for directory in (HERE, HERE.parent, HERE.parents[1] / "stage2"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

import a2_mount
import d1_langguard as guard
import d1_paint as paint
import d2_cases as corpus
from d1_paint import require
from d2_metrics import Raster, pixels


# Build 25892462. Objective lines 160–163, 188–191, 250–265; score lines
# 144–157, 188–199, 224–228 and 243–246. The score suffix and value share a face.
PRIMARY = "objective.subtitle_font"
REWARD = "objective.objective_font"
SCORE = "score.objective_font_turns"
LABEL = "score.objective_font"
SIDES = (PRIMARY, REWARD, SCORE, LABEL)


def _inputs(rt, paths):
    # Schema defaults matter: the score YAML omits normal font_weight.
    with (patch.dict(sys.modules), patch.object(guard, "probe", rt.p, create=True),
          patch.object(guard, "d1", rt.iso, create=True)):
        guard.fingerprint()
        schema = guard.isolated("uoc2/constants", {
            "tools.data_validation": guard.validation_module(),
            "tools.yaml_": NS(yaml_load=guard.unexpected), "os.path": NS(join=os.path.join)})
        stock, active = {}, {}
        for sheet in ("objective", "score"):
            corpus.pinned(rt.p.LIB / "uoc2/common/sheets" / f"{sheet}_sheet.pyc",
                          corpus.CODE_HASHES[f"common/sheets/{sheet}_sheet"])
            parse = getattr(schema, sheet + "_sheet_schema")
            filename = sheet + ".yml"
            raw = (rt.p.BASE / "config/ui/sheets" / filename).read_bytes()
            stock[sheet] = parse(rt.p.yaml.safe_load(raw))
            active[sheet] = parse(rt.iso.load_style(paths, filename)[1])
    files, styles = {}, {}
    for key in SIDES:
        sheet, name = key.split(".")
        before = getattr(stock[sheet], name)
        after = getattr(active[sheet], name)
        family = a2_mount.D2[key]
        require(after == dict(before, font_family=family), f"Non-family side style change: {key}")
        weight = "Regular" if before["font_weight"] == "normal" else "Bold"
        files[weight] = rt.p.FONT_DIR / f"NotoSerifCJKsc-{weight}.otf"
        files[key] = Path(paths.font_dir_abs(a2_mount.filename(family)))
        styles[key] = before, after, weight
    lang = Path(paths.join_abs("localization", "chi", "strings.yml", package=None))
    words = rt.p.yaml.load(corpus.pinned(lang, corpus.YAML_SHA256), Loader=rt.p.yaml.CSafeLoader)
    constants = rt.p.yaml.safe_load(corpus.pinned(rt.p.BASE / "config/game.yml", corpus.GAME_CONFIG_SHA256))
    return active["objective"], active["score"], styles, files, words, constants


def _groups(rows, obj, score, words, cfg):
    # Separate actual strings from additional numeric probes. No assertion about
    # winning a scenario or the attainability of a particular score is made here.
    turns = {"primary": set(), "score": set()}
    expiry, values = set(), set()
    for row in rows:
        panel = row["panel"]
        if panel not in turns:
            continue
        require(not row["strike_suffix"] and not row["strike_value"], "Unexpected side strikethrough")
        suffix = row["suffix"]
        if panel == "score":
            values.add(row["value"])
        if suffix:
            if suffix == words["id_sheet_turn"].format(row["deadline"]):
                turns[panel].add(suffix)
            else:
                require(panel == "score" and suffix.startswith(" (") and suffix.endswith(")")
                        and suffix[2:-1].isdigit(), f"Unexpected side text {suffix!r}")
                expiry.add(suffix)
    require((len(turns["primary"]), len(turns["score"]), len(expiry), len(values)) == (17, 22, 2, 5),
            "Incomplete stock deadline or points corpus")
    primary = cfg["primary_prestige_table"]
    bonus = cfg["bonus_objective_prestige"]
    rewards = set(primary) | {bonus, bonus + cfg["prestige_objective_value"]}
    remaining = {0, *primary, cfg["bonus_objective_score"]}
    full = {f"{p}/{primary[0]}" for p in [0, *primary]}
    brackets = {f" ({p})" for p in remaining}
    results = {words["id_sheet_result_" + k] for k in ("enemy_kia", "prisoners", "casualties", "destruction")}
    mod = {0, *cfg["score_modifier_for_play_level"].values()}
    track = {0, *cfg["score_modifier_for_track_level"].values()}
    additions = {f"+{a+b}%" for a in mod for b in track if a+b}
    yield "primary_turn", PRIMARY, obj.objective_color_dark, turns["primary"]
    yield "score_turn", SCORE, score.objective_color_dark, turns["score"]
    yield "score_current", SCORE, score.objective_color_dark, expiry
    yield "score_earned", SCORE, score.objective_color, values
    yield "extra_current", SCORE, score.objective_color_dark, brackets - expiry
    yield "extra_earned", SCORE, score.objective_color, full - values
    yield "reward", REWARD, obj.subtitle_font["color"], set(map(str, rewards))
    yield "captured_reward", REWARD, obj.objective_color_green, set(map(str, rewards))
    yield "result_names", LABEL, score.objective_color, results
    yield "result_counts", SCORE, score.objective_color, {"-", "135", "9999"}
    yield "result_losses", SCORE, score.objective_color_red, {"-2", "-125"}
    yield "modifier", LABEL, obj.objective_color_green, additions
    yield "campaign", SCORE, score.objective_color_dark, {
        words["id_sheet_campaign_total"].format(i) for i in (-123, 0, 3456)}
    yield "objective_tab", PRIMARY, obj.subtitle_font["color"], {words["id_sheet_objectives"]}
    for group, key, color, strings in (("near_primary", PRIMARY, obj.objective_color_dark, turns["primary"]),
                                      ("near_score", SCORE, score.objective_color_dark, turns["score"])):
        near = {t for text in strings for t in (text.lstrip(), text + " ", "甲" + text, text + "乙")}
        yield group, key, color, near


def _draw(draw, raster, face, style, text, scale, color):
    px = pixels(style["font_size"], scale)
    rec, _ = draw(style, text, scale, (800, 64), color)
    why = f"{face}/{scale} {text!r}"
    require(rec["font"] == raster.files[face].name and rec["px"] == px
            and not rec["prefixed_space"] and not rec["missing"], f"Unexpected side draw at {why}")
    mask = raster.bitmap(face, px, text)
    size = [len(mask[0]), len(mask)]
    require(rec["raw_size"] == size == rec["painted_rect"][2:] == [rec["rect"]["w"], rec["rect"]["h"]],
            f"Scratch cropped or resized a side run at {why}")
    plain = rec
    if any(style["text_shadow"][:3]):
        plain, _ = draw(paint.without_shadow(style), text, scale, (800, 64), color)
    require(plain["ink"]["pixels"] == sum(len(row)-row.count(0) for row in mask),
            f"Side ink lost at {why}")
    # Keep every antialiased column and its vertical position. Only empty
    # columns may disappear, including the edges of full-width parentheses.
    columns = tuple(bytes(col) for col in zip(*mask, strict=True) if any(col))
    return rec, columns


def verify(rt, paths, rows):
    """Use the mounted sheet styles for all actual deadline strings and controls."""
    obj, score, styles, files, words, cfg = _inputs(rt, paths)
    report = dict(scales={}, controls={}, live_game_tested=False)
    groups = list(_groups(rows, obj, score, words, cfg))
    with paint.painter(rt, paths) as draw, Raster(rt, files) as raster:
        for group, key, color, texts in groups:
            before, after, weight = styles[key]
            deadline = group in ("primary_turn", "score_turn")
            report["controls"][group] = dict(style=key, count=len(texts))
            for scale in (100, 150, 200):
                measured = report["scales"].setdefault(str(scale), dict(
                    deadlines=0, same_pixels=0, clipped_runs=0, spacing={}))
                savings = []
                for text in sorted(texts):
                    old, original = _draw(draw, raster, weight, before, text, scale, color)
                    new, current = _draw(draw, raster, key, after, text, scale, color)
                    why = f"{group}/{scale} {text!r}"
                    require(original == current, f"Nonblank columns changed at {why}")
                    if deadline:
                        gain = old["rect"]["w"] - new["rect"]["w"]
                        require(gain > 0, f"Deadline not tightened at {why}")
                        savings.append(gain)
                        measured["deadlines"] += 1
                    else:
                        require(old == dict(new, font=old["font"]), f"Shared font control changed at {why}")
                        measured["same_pixels"] += 1
                if savings:
                    measured["spacing"][group] = dict(
                        count=len(savings), min_saved_px=min(savings), max_saved_px=max(savings))
    return report
