"""Offline SDL_ttf strikethrough checks for score rows and the ten focus titles."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import sys

D2 = Path(__file__).resolve().parents[1]
for directory in (D2, D2 / "a3"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from a3_extremes import LOCKED
from a4_mount import PADDINGS
from d2_metrics import FIELDS, SCALES, budget, pixels
from d2_vertical import _metrics

BASE = {key: field.base for key, field in FIELDS.items()} | {"turn": 12, "time": 15}


def _frame(panel, scale):
    # row_h is an alignment box. Use the full pitch between row centers as
    # the vertical lane, in coordinates local to the native Row origin.
    height = pixels(10 if panel == "score" else 30, scale)
    pitch = pixels({"score": 20, "primary": 34, "bonus": 40}[panel], scale)
    top = -((pitch - height) // 2)
    pad = PADDINGS["score" if panel == "score" else "objective"]
    width = budget(panel, scale) + 2 * (pixels(12, scale) - pixels(pad, scale))
    return [width, top, top + pitch]


def _render(raster, field, style, scale, text, strike):
    px = pixels(BASE[field], scale)
    font = raster._font(style, px, strike)
    ttf = raster.rt.ttf
    ascent = ttf.TTF_FontAscent(font)
    cap = _metrics(ttf, font, "A")[1]
    # tools.draw.Row.render / align_with_font. Only the primary rows use
    # pixel_align=True. Score centers include the half-pixel at UI 150%.
    if field in ("score", "time"):
        baseline = (pixels(10, scale) + cap) / 2
    elif field in ("primary", "turn"):
        baseline = pixels(30, scale) // 2 + cap / 2
    elif field == "bonus":
        baseline = pixels(3, scale) + cap
    else:
        baseline = pixels(30, scale) - pixels(3, scale)

    # Scratch._render_text translates a prefixed mask left and reduces the
    # surface by exactly the same amount. Row advances by the unprefixed size.
    advance = raster.width(style, px, text, strike)
    bearing = _metrics(ttf, font, text[0])[0]
    skip = 0
    if bearing < 0:
        skip = _metrics(ttf, font, " ")[2] + bearing
        text = " " + text
    mask = raster.bitmap(style, px, text, strike)
    if skip < 0 or (not strike and skip and any(any(line[:skip]) for line in mask)):
        raise ValueError(f"Scratch clips plain glyphs on {style} at {scale}%: {text!r}")
    return advance, round(baseline - ascent), skip, tuple(line[skip:] for line in mask) if skip else mask


def _bounds(mask, y0):
    ink = [(y, row) for y, row in enumerate(mask, y0) if any(row)]
    if not ink:
        raise ValueError("Empty text mask")
    return [min(len(row) - len(row.lstrip(b"\0")) for _, row in ink), ink[0][0],
            max(len(row.rstrip(b"\0")) for _, row in ink), ink[-1][0] + 1]


def _line(plain, struck):
    advance, top, skip, body = plain
    after = struck[3]
    if (plain[:3] != struck[:3] or not body or not body[0]
            or len(body) != len(after) or len(body[0]) != len(after[0])):
        raise ValueError("Strike changed text geometry")
    diff = [i for i, (a, b) in enumerate(zip(body, after)) if a != b]
    # The pinned renderer draws one opaque scanline in every size under test.
    # Compare complete rows so even one altered fringe pixel elsewhere fails.
    if len(diff) != 1 or after[diff[0]] != b"\xff" * len(body[0]):
        raise ValueError("Missing or broken strike, or pixels changed outside the line")
    y = diff[0]
    above, below = sum(map(sum, body[:y])), sum(map(sum, body[y+1:]))
    if not (above and below and any(body[y])):
        raise ValueError("Strike does not cross the glyph body")
    return dict(advance=advance, line_width=len(body[0]), line_y=top+y, prefix_skip=skip,
                body_bounds=_bounds(body, top), alpha_above=above, alpha_below=below,
                alpha_under_line=sum(body[y]))


def _pair(raster, field, scale, text):
    def render(style):
        return tuple(_render(raster, field, style, scale, text, on) for on in (False, True))

    original, active = render(FIELDS[field].weight), render(field)
    before, now = _line(*original), _line(*active)
    if before["line_y"] != now["line_y"]:
        raise ValueError("Vertical position differs from the original strike")
    # In the stock face, some negative-bearing initials leave a single blank
    # column at the END of the advance. It must be the identical stock pair.
    tail = now["advance"] - now["line_width"]
    if tail and not (tail == 1 and now["prefix_skip"] and original == active):
        raise ValueError("Strike length differs from advance without a matching stock exception")
    return now


def _state(row):
    panel, phase = row["panel"], row["phase"]
    done = phase in ("captured", "failed")
    if (phase not in ("opening", "deadline", "near_limit", "captured", "failed")
            or (panel == "primary" and phase == "failed")
            or row["strike"] != done or row["strike_suffix"] or row["strike_value"]
            or row["strike_description"] != (panel == "bonus" and done)):
        raise ValueError("Unexpected native strike state")
    deadline = row["deadline"]
    suffix = row["suffix"]
    due = ""
    if panel == "score":
        earned, total = row["value"].split("/")
        expected = {"captured": total, "failed": "0"}.get(phase, "-")
        if earned != expected or total not in ("20", "50"):
            raise ValueError("Unexpected score value")
        # In this corpus the at-deadline score is still the full amount.
        due = f" ({total})"
    elif row["value"]:
        raise ValueError("Unexpected score value on an objective row")
    if done or deadline is None or panel == "bonus":
        expected_suffix = ""
    elif row["turn"] < deadline:
        expected_suffix = f" （第 {deadline} 回合）"
    else:
        expected_suffix = due
    if suffix != expected_suffix:
        raise ValueError("Unexpected native deadline or points suffix")


def _inventory(rows):
    groups = defaultdict(list)
    phases = Counter()
    for row in rows:
        key = row["panel"], row["name"]
        if key[0] == "score" or key in LOCKED:
            _state(row)
            groups[key].append(row)
            if key[0] == "score":
                phases[row["phase"]] += 1
    score = sum(panel == "score" for panel, _ in groups)
    focus = sum(len(groups.get(key, [])) for key in LOCKED)
    if (score != 1323 or focus != 82 or not LOCKED.keys() <= groups.keys()
            or phases != dict(opening=6861, deadline=6146, near_limit=64, captured=2287, failed=1206)
            or any(not {"opening", "captured"} <= {r["phase"] for r in samples} for samples in groups.values())):
        raise ValueError("Incomplete stock states or missing focus titles")
    return groups, dict(score_titles=score, score_rows=phases.total(), score_phases=dict(sorted(phases.items())),
                        focus_titles=len(LOCKED), focus_rows=focus)


def _fit(frame, width, bounds):
    room, top, bottom = frame
    left, first, right, last = bounds
    if not (0 <= left < right <= width <= room and top <= first < last <= bottom):
        raise ValueError(f"Ink outside row: {bounds}, advance {width}, frame {frame}")


def _minimum(record, key, gap):
    if gap < 1:
        raise ValueError(f"{key} has only {gap} clear pixels")
    record[key] = min(record.get(key, gap), gap)


def _place(row, frame, title, side, on, record):
    room = frame[0]
    right = title["line_width"] if on else title["body_bounds"][2]
    advance = title["advance"]
    panel, suffix = row["panel"], row["suffix"]
    record["rows"] = record.get("rows", 0) + 1
    if panel == "bonus":
        desc = side("description", row["description"])
        _minimum(record, "name_description_y", desc["body_bounds"][1] - title["body_bounds"][3])
        return
    if panel == "primary":
        if suffix:
            width, bounds = side("turn", suffix)
            _minimum(record, "name_turn", room - width + bounds[0] - right)
            if advance + width > room:
                raise ValueError("Primary advances exceed row width")
        return
    width, bounds = side("time", row["value"])
    value_x = room - width + bounds[0]
    if suffix:
        kind = "points" if suffix.startswith(" (") else "turn"
        sw, sb = side("time", suffix)
        _minimum(record, "name_" + kind, advance + sb[0] - right)
        _minimum(record, kind + "_value", value_x - advance - sb[2])
        advance += sw
    else:
        _minimum(record, "name_value", value_x - right)
    if advance + width > room:
        raise ValueError("Score advances exceed row width")


def _scale(raster, groups, scale):
    frames = {p: _frame(p, scale) for p in ("score", "primary", "bonus")}
    score_bounds = []
    for panel in frames:
        chars = set("".join(name for key, name in groups if key == panel))
        missing = raster.missing(panel, pixels(BASE[panel], scale), chars)
        if missing:
            raise ValueError(f"Missing glyphs on {panel} at {scale}%: {missing!r}")

    @lru_cache(None)
    def side(field, text):
        if raster.missing(field, pixels(BASE[field], scale), set(text)):
            raise ValueError(f"Missing side glyphs on {field}: {text!r}")
        if field == "description":
            data = _pair(raster, field, scale, text)
            _fit(frames["bonus"], data["advance"], data["body_bounds"])
            return data
        source = "old_" + field if text.startswith(" （第 ") else "Regular"
        active = _render(raster, field, field, scale, text, False)
        if active != _render(raster, field, source, scale, text, False):
            raise ValueError(f"Side text pixels changed for {field}: {text!r}")
        advance, y, _, mask = active
        bounds = _bounds(mask, y)
        _fit(frames["score" if field == "time" else "primary"], advance, bounds)
        if field == "time":
            score_bounds.append(bounds)
        return advance, bounds

    sampled, stress, focus, short = defaultdict(dict), {}, [], []
    line_y = defaultdict(set)
    for (panel, name), items in sorted(groups.items()):
        try:
            title = _pair(raster, panel, scale, name)
            _fit(frames[panel], title["advance"], title["body_bounds"])
            line_y[panel].add(title["line_y"])
            if panel == "score":
                score_bounds.append(title["body_bounds"])
            if title["line_width"] < title["advance"]:
                short.append(name)
            states = defaultdict(dict)
            for row in items:
                phase = row["phase"]
                if panel == "score":
                    _place(row, frames[panel], title, side, row["strike"], sampled[phase])
                    if not row["strike"]:
                        _place(row, frames[panel], title, side, True, stress)
                if (panel, name) in LOCKED:
                    _place(row, frames[panel], title, side, row["strike"], states[phase])
            if states:
                sample = dict(panel=panel, name=name, mask=title, states=dict(sorted(states.items())))
                if panel == "bonus":
                    sample["description"] = side("description", items[0]["description"])
                focus.append(sample)
        except ValueError as exc:
            raise ValueError(f"{panel} {scale}% {name!r}: {exc}") from exc
    score_y = [min(b[1] for b in score_bounds), max(b[3] for b in score_bounds)]
    return dict(frames=frames, score_ink_y=score_y, title_pairs=len(groups),
                line_y={k: sorted(v) for k, v in line_y.items()}, stock_one_column_tail=short,
                sampled_score=dict(sorted(sampled.items())), forced_score=stress, focus=focus)


def verify(raster, rows):
    """Run against the mounted faces. All states are offline layout samples."""
    groups, coverage = _inventory(rows)
    return dict(live_game_tested=False, coverage=coverage,
                sampled="Stock presenter samples including synthetic full-score and failure outcomes.",
                forced="Strike every unfinished score title while retaining its actual suffix and value.",
                geometry="Frames give width, top and bottom relative to Row. Bounds are half open. Gaps are minima in clear pixels.",
                sides="Turn labels match Alpha 3. Score values and parenthesized points match the original Regular face.",
                strike="One opaque row across the placed surface. All other alpha bytes match the plain body.",
                scales={str(k): _scale(raster, groups, k) for k in SCALES})
