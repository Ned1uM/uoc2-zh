"""Measure the HQ labels in the actual boxes. A resource occurrence is not a playthrough."""
from collections import Counter
from csv import writer
from io import StringIO

from d3_layout import layout

SCALES = (100, 150, 200)
POPOV = "波罗的海沿岸第2方面军"
LONG = "南斯拉夫人民解放军第1集团军"
GENERAL = "康斯坦丁内斯库·克拉普斯"
TITLE = "hq_name"
LEADER = "general_name"
GAP_STYLES = {TITLE: {"margin-bottom": -3}}


def rule(size):
    return f"#hq_name {{\n    font-size: {size}px;\n}}\n".encode("ascii")


def ink(font, frame, key):
    """Count only substantial ink outside the label or inside the divider, without shadows."""
    text = frame["paint_text"][key]
    if not text:
        return 0, 0, 0
    w, _, alpha = font.mask(text, frame["font_px"][key])
    ox, oy = frame["ink_origins"][key]
    x, y, width, height = frame["visible"][key]
    sx, sy, sw, sh = frame["separator_line"]
    horiz = vert = crossing = 0
    for i, a in enumerate(alpha):
        if a < 128:
            continue
        u, v = ox + i % w, oy + i // w
        outside_x, outside_y = not x <= u < x+width, not y <= v < y+height
        horiz += outside_x
        vert += outside_y
        if not (outside_x or outside_y) and sx <= u < sx+sw and sy <= v < sy+sh:
            crossing += 1
    return horiz, vert, crossing


def columns(game, font, scale, css, titles, generals):
    def build(**kwargs):
        return layout(game, font, scale, css=css, **kwargs)

    template = build()
    # The original window is sized using "VII US", "Patton", "4", "/6".
    # Updating its contents later does not change the flex calculation.
    checks = {}
    for label, names, arg in ((TITLE, titles, "title"), (LEADER, generals, "general")):
        stats = {}
        for name in sorted(names):
            frame = build(**{arg: name})
            if frame["rects"] != template["rects"]:
                raise ValueError("Unexpected relayout")
            w = frame["sprites"][label][2]
            diff = w - frame["visible"][label][2]
            lost_x, lost_y, crossing = ink(font, frame, label)
            stats[name] = dict(width=w, lost_width=diff, lost_ink_x=lost_x,
                               lost_ink_y=lost_y, separator_ink=crossing)
        checks[label] = stats
    return checks, template


def _cp(game, font, scale, css, original):
    states = [(str(n), f"/{k}") for k in range(1, 10) for n in range(k+1)] + [("0", "/-")]
    loss = Counter()
    for rem, total in states:
        frame = layout(game, font, scale, cp_remaining=rem, cp_total=total, css=css)
        for label in ("cp_remaining", "cp_total"):
            for key in ("rects", "font_px"):
                if frame[key][label] != original[key][label]:
                    raise ValueError("Changed CP label or hit box")
            if any(ink(font, frame, label)):
                loss[label] += 1
    return dict(display_pairs=len(states), ink_at_edge_or_separator=dict(loss))


def _summary(values, counts):
    active = {k for k, v in values.items() if v["lost_ink_x"]}
    return dict(distinct=len(values), horizontal_surface_loss=sum(bool(v["lost_width"]) for v in values.values()),
                horizontal_ink_loss=len(active), affected_rows=sum(counts[k] for k in active),
                vertical_ink_loss=sum(bool(v["lost_ink_y"]) for v in values.values()),
                intersect_separator=sum(bool(v["separator_ink"]) for v in values.values()),
                widest=max(v["width"] for v in values.values()))


def measure(game, font, deployment, css):
    if css != rule(14):
        raise ValueError("Expected the isolated 14 px experiment")
    titles = Counter(r["name"] for r in deployment)
    leaders = Counter(r["general"] for r in deployment if r["general"])
    if any(not n or n.startswith("ERR:") for n in (*titles, *leaders)):
        raise ValueError("Resolve missing field before measuring")
    evidence, records = {}, {}
    for s in SCALES:
        original = layout(game, font, s)
        sweep = {}
        for size in range(20, 10, -1):
            style = None if size == 20 else rule(size)
            frame = layout(game, font, s, css=style)
            if frame["title_width"] != original["title_width"] or frame["separator_line"] != original["separator_line"]:
                raise ValueError("Unexpected frame change")
            runs = {n: layout(game, font, s, title=n, css=style)["sprites"][TITLE][2] for n in titles}
            bad = [n for n in runs if runs[n] > frame["title_width"]]
            sweep[str(size)] = dict(physical_px=frame["font_px"][TITLE], wide_names=len(bad),
                                    wide_rows=sum(titles[n] for n in bad), max_width=max(runs.values()))
        details = {}
        for size, override in ((20, None), (14, css), (11, rule(11))):
            stats, frame = columns(game, font, s, override, titles, leaders)
            records[s, size] = stats
            info = details[str(size)] = dict(
                title=_summary(stats[TITLE], titles), general=_summary(stats[LEADER], leaders),
                title_rect=frame["rects"][TITLE], general_rect=frame["rects"][LEADER],
                separator=frame["separator_line"], cp=_cp(game, font, s, override, original),
                examples={n: stats[TITLE][n] for n in (POPOV, LONG, "第16集团军")},
                general_examples={n: stats[LEADER][n] for n in ("波波夫", GENERAL, "安德森")})
            if info["title"]["horizontal_surface_loss"] != sweep[str(size)]["wide_names"]:
                raise ValueError("Width and clipped sprite disagree")
        evidence[str(s)] = dict(width=original["title_width"], sweep=sweep, labels=details)
    return evidence, records


def table(deployment, records):
    """One line per distinct name in a detail label, including one concrete source."""
    out = StringIO(newline="")
    csv = writer(out, lineterminator="\n")
    csv.writerow(["控件", "显示名", "关卡及变体次数", "示例关卡", "示例来源", "原样100%宽", "原样150%宽",
                  "原样200%宽", "原样150%水平裁去宽", "实验150%宽", "实验150%水平裁去宽",
                  "原样150%分隔线相交像素", "实验150%分隔线相交像素"])
    for label, key, text in ((TITLE, "name", "司令部"), (LEADER, "general", "将领")):
        counts = Counter(r[key] for r in deployment if r[key])
        stock = records[150, 20][label]
        for name in sorted(counts, key=lambda n: (-stock[n]["width"], n)):
            first = next(r for r in deployment if r[key] == name)
            after, before = records[150, 14][label][name], stock[name]
            csv.writerow([text, name, counts[name], first["scene"], first["source"],
                          *(records[s, 20][label][name]["width"] for s in SCALES),
                          before["lost_width"], after["width"], after["lost_width"],
                          before["separator_ink"], after["separator_ink"]])
    return out.getvalue().encode("utf-8-sig")


def spacing(game, font, deployment):
    """Isolate the effect of spacing. Use stock ink, before shadow or paint order."""
    from d3_css import _Replay
    replay = _Replay(game)
    trial = b"#hq_name { font-family: UoC2D3Title1; margin-bottom: -3px; }"
    pairs = sorted({(r["name"], r["general"]) for r in deployment if r["general"]})
    result = {}
    for scale in SCALES:
        nodes, _, _ = replay._cascade(trial, scale, "chi")
        delta = nodes[TITLE].get_property("margin-bottom")
        if nodes[TITLE+"/text"].get_property("font-family") != "UoC2D3Title1":
            raise ValueError("Different title family")
        measurements = {}
        for styles, key in ((None, "stock"), (GAP_STYLES, "adjusted")):
            prototype = layout(game, font, scale, styles=styles)
            if not styles:
                old = prototype["rects"]
            elif (prototype["rects"][LEADER][1] - old[LEADER][1] != delta
                  or any(prototype["rects"][k] != old[k] for k in
                         (TITLE, "cp_total", "cp_remaining", "separator_h"))):
                raise ValueError("Unexpected title or CP displacement")
            spans = {}
            for title, general in pairs:
                f = layout(game, font, scale, styles=styles, title=title, general=general)
                for label, name in ((TITLE, title), (LEADER, general)):
                    if (label, name) in spans:
                        continue
                    width, height, alpha = font.mask(f["paint_text"][label], f["font_px"][label])
                    y = f["ink_origins"][label][1]
                    ys = [i+y for i in range(height) if max(alpha[i*width:(i+1)*width]) >= 128]
                    spans[label, name] = min(ys), max(ys)
            measurements[key] = dict(
                general_y=prototype["rects"][LEADER][1],
                min_ink_row_gap=min(spans[LEADER, g][0] - spans[TITLE, t][1] - 1 for t, g in pairs),
                min_divider_gap=prototype["separator_line"][1] - max(spans[LEADER, g][1] for _, g in pairs) - 1)
        result[str(scale)] = dict(shift=delta, **measurements)
    return dict(pairs=len(pairs), family_and_margin_css=trial.decode(), scales=result,
                vertical_reference="stock masks before horizontal clip, alpha >= 128")
