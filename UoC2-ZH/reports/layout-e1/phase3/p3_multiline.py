"""Three-scale replay of complete text in the original MultiLine controls."""

from collections import Counter, defaultdict

from p3_shared import PROFILES, SCALES
from p2_window_native import MULTILINE, MULTILINE_SHA, RESEARCH_PINS
from p3_multi_native import Native
import p3_multi_bullets as bullets
import p3_multi_reminder as reminders
import p3_adjustment


COMPOSE_ONLY = {"briefing#adjustment", "briefing#kia", "briefing#goodies", "tooltip_theater#details_2_text",
                "reminder#item_notification"}
LANG = {"en": "en", "official": "official", "base": "text", "enhanced": "text"}
NATIVE = "lib/engine/ui/widgets/multiline.pyc:72–166"
OK = {"ok", "unused"}


def _stock_text(env, key, branch, profile):
    value = env.values[LANG[profile]].get(key)
    if isinstance(value, dict):
        return value.get(branch)
    return value if not branch else None


def _texts(case):
    translations = case.get("translations", {})
    return {profile: translations[lang].get("result") if translations.get(lang, {}).get("status") in OK else None
            for profile, lang in LANG.items()}


def _valid_layout(row, controls):
    return (row.get("control") in controls and row.get("scale") in SCALES and row.get("evidence") == "replay"
            and type(row.get("width")) is int and row["width"] > 0 and type(row.get("row_width")) is int)


def _index(env):
    controls = {cid for cid, value in env.controls.items() if value.get("wrap") == "native_multiline"}
    binds = defaultdict(dict)
    for link in env.bindings:
        if link["control"] in controls and link["confidence"] == "确认":
            binds[link["key"]].setdefault(link["control"], link)
    templates, composed, exact = {}, [], {}
    for row in env.layouts:
        if not _valid_layout(row, controls):
            continue
        if row.get("group") == "combined" and row.get("keys") and row.get("sample"):
            composed.append(row)
        elif row.get("key") and isinstance(row.get("args"), list):
            exact[row["key"], row["control"], row["scale"], _tuple_args(row["args"])] = row
        elif not row.get("key") and row.get("enhanced") is None and "initial_width" in row:
            target = row["control"], row["scale"]
            if target in templates and templates[target]["width"] != row["width"]:
                raise ValueError(f"Two incompatible E1-2 MultiLine templates {target}")
            templates[target] = row
    rows_by_key = defaultdict(list)
    for path, row in env.rows.items():
        if row["key"] in binds:
            rows_by_key[row["key"]].append((path, row))
    cases = defaultdict(list)
    for case in env.cases:
        if case["key"] in binds and case.get("args") is not None and case.get("evidence") != "probe":
            cases[case["key"]].append(case)
    return binds, templates, composed, exact, rows_by_key, cases


def _tuple_args(args):
    return tuple(tuple(value) if isinstance(value, list) else value for value in args)


def _shape_samples(env, binds, templates, composed, exact, rows_by_key):
    """One English representative per frame, using its own dictionary and overlay."""
    by_control = defaultdict(list)
    for key, uses in binds.items():
        sample = next((_stock_text(env, key, row["branch"], "en") for _, row in rows_by_key[key]
                       if not row["params"] and not row["branch"]), None)
        if isinstance(sample, str) and sample.strip():
            for cid in uses:
                by_control[cid].append(sample)
    out = {}
    for (cid, scale), layout in templates.items():
        key = layout.get("sample_key")
        known = _stock_text(env, key, "", "en") if key else None
        options = by_control.get(cid, [])
        out[cid, scale] = known or (max(options, key=len) if options else "")
    for row in composed:
        cid, scale = row["control"], row["scale"]
        out.setdefault((cid, scale), row.get("assembled", {}).get("en") or "")
    for key, cid, scale, args in exact:
        out.setdefault((cid, scale), env.tr(key, "en", *args) or "")
    return out


def _font_match(env, control, scale, profile, style):
    file, px = env.face(control, scale, profile)
    if profile == "en" and style.get("font") != (file, px):
        # The CSS interpreter is the source of truth when a genuine language
        # overlay differs from the indexed 150% defaults.
        file, px = style.get("font", (None, None))
    return file, px


def _profile(native, env, frames, control, scale, profile, text, layout, kind):
    if "profile_frames" in layout:
        style = layout["profile_frames"].get(profile)
        if style is None:
            return None, "此语言的完整动态文本或布局宽度未闭合"
        text = style["text"]
    else:
        lang = "eng" if profile == "en" else "chi"
        style = frames[lang].get((control, scale))
    if not isinstance(text, str) or not text.strip():
        return None, "此语言版本无完整可试排原值"
    if style is None:
        return None, "缺此语言的原版 CSS 节点或布局参数"
    if profile == "en" or "profile_frames" in layout:
        if style.get("limit") is None:
            return None, style.get("gap") or "仅知英文声明宽，尚未证实窗口净宽"
        limit, width = style["limit"], style["row_width"]
        basis = style["width_basis"]
    else:
        limit, width = layout["width"], layout["row_width"]
        l, _, r, _ = style["padding"]
        if width - l - r != limit:
            return None, "P2 回放文字槽与本轮简中 CSS 内边距无法闭合"
        basis = "E1-2 中文窗口原生净宽"
    if profile == "enhanced" and env.controls[control].get("enhanced", {}).get("width") is not None:
        if env.style(control, scale, True).get("width") != style["initial"]:
            return None, "增强组合在此处另改宽度，缺相应全窗复验"
    file, px = _font_match(env, control, scale, profile, style)
    if "profile_frames" in layout and (file, px) != style["font"]:
        return None, "动态节点的 E1 字库或字号与实际样式不一致"
    if not (file and px):
        return None, "无可复核的正文物理字号和字体"
    metric = native.calculate(text, file, px, style["padding"], width, limit, style["hard_lines"],
                              style["fixed_height"], style["max_height"])
    return metric | dict(font_file=file, px=px, width_basis=basis, row_width=width, evidence=kind,
                         css_files=style["css_files"], scale_applied=style["scale_applied"]), None


def _sample(native, env, frames, key, control, scale, layout, values, *, state, path=None, case=None,
            keys=None, source=None, condition=None, members=None):
    level = "model" if case and case.get("evidence") == "model" else "replay"
    metrics, missing = {}, {}
    for profile in PROFILES:
        result, gap = _profile(native, env, frames, control, scale, profile, values.get(profile), layout, level)
        if result:
            metrics[profile] = result
        else:
            missing[profile] = gap
    if not metrics:
        return None, missing
    provenance = list(dict.fromkeys(s for s in (source, layout.get("source"), NATIVE) if s))
    row = dict(key=key, control=control, scale=scale, state=state, evidence=level, metrics=metrics,
               source=" + ".join(provenance), missing_profiles=missing)
    if path:
        row["path"] = path
    if keys:
        row["keys"] = list(dict.fromkeys(keys))
    if members:
        row["member_keys"] = members
    if condition:
        row["condition"] = condition
    if case:
        row.update(case_id=case["id"], args=case["args"])
    elif "args" in layout:
        row["args"] = layout["args"]
    return row, missing


def _inputs(env, binds, templates, composed, exact, rows_by_key, cases, inserted, denied):
    yield from p3_adjustment.inputs(env, templates, cases)
    for key, uses in sorted(binds.items()):
        for cid, link in sorted(uses.items()):
            if cid in bullets.ROUTES or (cid == reminders.CONTROL and key in reminders.STANDALONE | {reminders.ENGINEERING}):
                state = "动态项目符号 · 原文试排" if cid in bullets.ROUTES else "动态提醒 · 完整通知试排"
                for scale in SCALES:
                    layout = inserted.get((key, cid, scale))
                    if not layout:
                        denied["动态正文或窗口净宽未闭合"].add((key, cid))
                        continue
                    condition = " ".join(part for part in (link["condition"], layout["condition"]) if part)
                    case = layout.get("case")
                    source = (case["source"] + " + " if case else "") + link["source"]
                    yield key, cid, scale, layout, {}, dict(
                        state=state, path=layout["path"], source=source, condition=condition, case=case)
                continue
            if cid in COMPOSE_ONLY:
                denied["片段需完整组句"].add((key, cid))
                continue
            for scale in SCALES:
                template = templates.get((cid, scale))
                for path, raw in rows_by_key[key]:
                    if raw.get("params"):
                        continue
                    if not template:
                        denied["无已确认窗口净宽"].add((key, cid))
                        continue
                    values = {profile: _stock_text(env, key, raw["branch"], profile) for profile in PROFILES}
                    yield key, cid, scale, template, values, dict(state="确认控件 · 原文试排", path=path,
                                                                   source=link["source"], condition=link["condition"])
                for case in cases[key]:
                    layout = exact.get((key, cid, scale, _tuple_args(case["args"])), template)
                    if not layout:
                        denied["参数样本缺已确认窗口净宽"].add((key, cid))
                        continue
                    yield key, cid, scale, layout, _texts(case), dict(state=case["state"], path=case.get("path"),
                                                                      case=case, source=case["source"], condition=link["condition"])
                if not cases[key] and any(raw.get("params") for _, raw in rows_by_key[key]):
                    denied["缺完整参数展开"].add((key, cid))
    for layout in composed:
        keys = list(dict.fromkeys(layout["keys"]))
        values = {"base": layout["sample"], "enhanced": layout["sample"], **layout.get("assembled", {})}
        yield keys[0], layout["control"], layout["scale"], layout, values, dict(
            state="组合整句 · " + layout["state"], keys=keys, condition=layout.get("detail"))


def collect(env):
    """Use E1-2 widths, complete native arguments, and per-language native folding."""
    binds, templates, composed, exact, rows_by_key, cases = _index(env)
    native = Native(env)
    frames = native.frames(_shape_samples(env, binds, templates, composed, exact, rows_by_key))
    dynamic_bullets, bullet_stats = bullets.collect(native, binds, rows_by_key)
    dynamic_reminders, reminder_stats = reminders.collect(native, binds, rows_by_key, cases)
    records, counts, gaps, denied = [], Counter(), Counter(), defaultdict(set)
    measured = set()
    for key, cid, scale, layout, values, details in _inputs(
            env, binds, templates, composed, exact, rows_by_key, cases, dynamic_bullets | dynamic_reminders, denied):
        item, missing = _sample(native, env, frames, key, cid, scale, layout, values, **details)
        gaps.update((profile, reason) for profile, reason in missing.items())
        if item is None:
            denied["四组均未试排"].add((key, cid))
            continue
        records.append(item)
        counts.update((profile, "尾标点") for profile, metric in item["metrics"].items() if metric["tail"])
        counts.update((profile, "裁切") for profile, metric in item["metrics"].items() if metric["clipped"])
        counts.update((profile, "非空文字超宽") for profile, metric in item["metrics"].items() if metric["advance_overrun"])
        counts.update((profile, "原生尾空白超宽") for profile, metric in item["metrics"].items() if metric["trailing_space_overrun"])
        counts.update((profile, "样本") for profile in item["metrics"])
        measured.update((name, cid) for name in item.get("keys", [key]))
    native.calculate.cache_clear()
    return records, dict(
        records=len(records), keys=len({k for k, _ in measured}), controls=len({r["control"] for r in records}),
        by_profile={p: {k: counts[p, k] for k in ("样本", "尾标点", "裁切", "非空文字超宽", "原生尾空白超宽")}
                    for p in PROFILES},
        unmeasured={reason: [list(pair) for pair in sorted(pairs - measured)] for reason, pairs in sorted(denied.items())},
        missing_profiles={p: {reason: count for (profile, reason), count in gaps.items() if profile == p} for p in PROFILES},
        resolved_english=sum("limit" in f for f in frames["eng"].values()),
        resolved_chinese=len(frames["chi"]), english_image_headers=native.layout_pins,
        layout_source_sha256={**RESEARCH_PINS, MULTILINE: MULTILINE_SHA, **bullet_stats.pop("source_sha256"),
                              **reminder_stats.pop("source_sha256"), **p3_adjustment.PINS},
        bullet_replay=bullet_stats, reminder_replay=reminder_stats,
        live_game_tested=False, profile_scope="口径为原生分词与窗口本地宽度，屏幕边缘、渲染图层及整页实际位置待核。",
    )
