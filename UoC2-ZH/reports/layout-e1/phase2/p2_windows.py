"""Ordinary-window layout observations on stock Build 25892462."""

from collections import Counter, defaultdict
from pathlib import Path

import e1_css as e1
from p2_window_native import (MULTILINE, MULTILINE_SHA, RESEARCH_PINS, Runtime, Unmeasurable,
                              append, at_own_box, by_name, pad)


SCALES = (150, 100, 200)
LAYOUT = "lib/engine/ui/builder.pyc:283–300 + lib/tools/css/layout.pyc:1387 + lib/engine/ui/widgets/multiline.pyc:72–166"
MENU = "lib/engine/ui/menu.pyc:42–49,129–178 + lib/engine/ui/menu_ctrl.pyc:284–320 + lib/engine/ui/stub.pyc:105–197"
ENROUTE = "lib/uoc2/game_world/ctrl.pyc:4074–4169"
EXCLUDED = {"message", "hq_sheet", "tooltip_enroute_unit"}


def _record(control, scale, state, width, source, evidence, **extra):
    return {"control": control, "scale": scale, "state": state, "width": width,
            "source": source, "evidence": evidence, **extra}


def _sources(stem, observed, route=None):
    files = [e1.YML + stem + ".yml", e1.CSS + "shared.css", *observed]
    if route:
        files.append(route)
    return " + ".join(dict.fromkeys(files))


def _key_texts(env):
    return {r["key"]: r["text"] for r in env.rows.values()
            if not r.get("branch") and not r.get("params") and r.get("text")}


def _examples(env, texts):
    groups = defaultdict(set)
    for link in env.bindings:
        key, cid = link["key"], link["control"]
        info = env.controls[cid]
        stem = cid.split("#", 1)[0]
        if (stem not in EXCLUDED and info.get("wrap") == "native_multiline" and link["confidence"] == "确认"
                and key in texts and (env.game / e1.YML / (stem + ".yml")).is_file()):
            groups[cid].add(key)
    preferred = {
        "briefing#dispatch": "id_dispatch_s_wintergewitter_small_c_stalingrad_p_base",
        "briefing#situation": "id_situation_s_wintergewitter_small_c_stalingrad_p_base",
        "campaign_sidebar_game#situation": "id_situation_s_wintergewitter_small_c_stalingrad_p_base",
        "tutorial_scripted#main_text": "id_t_tutorial_6_turn_1_main_1_1",
    }
    return {cid: preferred[cid] if preferred.get(cid) in options else min(options, key=lambda key:
            (abs(len(texts[key]) - 48), key)) for cid, options in groups.items()}


def _routes(env, examples):
    windows = defaultdict(dict)
    for control, key in sorted(examples.items()):
        stem = control.split("#", 1)[0]
        suffix = "campaign" if control.endswith("@campaign") else ""
        info = env.controls[control]
        css_files = [Path(path).stem for path in info.get("css_files", []) if not path.endswith("/shared.css")]
        if css_files:
            windows[stem, suffix, css_files[0]][control] = key
    return windows


def _doc_template(rt, stem, suffix, route, cases, texts):
    record = rt.template(stem)
    if route:
        e1._synthetic(record, stem, route)
    ids = e1._control_keys(record, stem, suffix)
    for item in e1._walk(record):
        name = ids[item.address]
        if name in cases:
            item.raw["text"] = texts[cases[name]]
    return record


def _doc_values(rt, replay, actual):
    widget = replay.multiline[actual]
    metrics = rt.multiline_result(widget)
    box, root = at_own_box(widget), at_own_box(replay.window)
    left, _, right, _ = pad(widget.css_node)
    if box[2] != metrics["row_width"]:
        raise Unmeasurable("MultiLine widget and assigned row differ")
    inside = max(0, min(box[0] + box[2] - right, root[2]) - max(box[0] + left, 0))
    metrics.update(width=inside, reserved=box[2] - inside, row_width=box[2],
                   allocated_box=box, window_box=root, scale_applied=replay.scale)
    return metrics


def _initial(rt, stem, css, scale, record, suffix, cases, texts, route, reason):
    styles, applied = rt.styles(css, scale)
    root, entries = e1._tree(rt.rt, record, stem, suffix)
    root._ui_scale = applied or 100
    styles.apply_style(root)
    source = _sources(stem, [f.name for f in styles.filenames if f is not None], route) + " + " + LAYOUT
    for control, key in cases.items():
        entry = entries.get(control)
        node = entry.node if entry else None
        width = node.get_property("width", use_fallback=False) if node else None
        extra = {}
        if width is not None and node.element_type == "multiline":
            try:
                initial = rt.multi_row(node, texts[key], lines=entry.record.raw.get("lines"))
            except Unmeasurable:
                pass
            else:
                extra = dict(initial_net_width=initial["width"], line_limit=initial["line_limit"],
                             lines=initial["lines"], clipped_lines=initial["clipped_lines"])
        yield _record(control, scale, "仅初排或待定", None, source, "model", kind="initial_only",
                      natural_wrap_width=width, scale_applied=root._ui_scale, sample_key=key,
                      detail=f"{reason}。初排宽仅用于 MultiLine 自然尺寸，不能作为最终净宽。", **extra)


def _documents(rt, env, texts):
    for (stem, suffix, css), cases in _routes(env, _examples(env, texts)).items():
        route = next((env.controls[c].get("css_route_source") for c in cases if env.controls[c].get("css_route_source")), None)
        for scale in SCALES:
            record = _doc_template(rt, stem, suffix, route, cases, texts)
            try:
                replay = rt.replay(stem, css, scale, record)
            except Unmeasurable as exc:
                yield from _initial(rt, stem, css, scale, record, suffix, cases, texts, route, str(exc))
                continue
            source = _sources(stem, replay.css_files, route) + " + " + LAYOUT
            for control, key in cases.items():
                actual = control.removesuffix("@campaign") if suffix else control
                if actual not in replay.multiline:
                    yield from _initial(rt, stem, css, scale, record, suffix, {control: key}, texts, route,
                                        "动态节点未能纳入该窗口的构造回放")
                    continue
                try:
                    values = _doc_values(rt, replay, actual)
                except Unmeasurable as exc:
                    yield from _initial(rt, stem, css, scale, record, suffix, {control: key}, texts, route, str(exc))
                    continue
                known_route = route is not None
                detail = "原版 CSS/YML 加代表正文，未被替换的组件沿用模板初值。使用原生布局和 SDL 行高。运行时增删组件与屏幕裁切待查。"
                if not known_route:
                    detail += " 该 CSS 配对缺少实际调用证据。"
                yield _record(control, scale, "模板布局与代表正文", values.pop("width"), source,
                              "replay" if known_route else "model", kind="window_layout", sample_key=key,
                              detail=detail, **values)


def _range_cases(rt, env):
    stem = "tooltip_enroute_hq"
    control = stem + "#text_range"
    key = "id_range_trucks"
    if control not in env.controls:
        return
    from p2_range import inputs
    for scale in SCALES:
        for example in inputs(env):
            mp,trucks=example["mp"],example["trucks"]
            record = rt.template(stem)
            text = env.lookup(key, mp, trucks)
            by_name(record, "text_range").raw["text"] = text
            by_name(record, "text_cp").raw["text"] = env.lookup("id_command_points_turn",example["max_cp"])
            by_name(record, "tooltip_text").raw["text"] = env.lookup(example["name"]) if example["name"] else ""
            by_name(record, "tooltip_flag").raw["img"] = "nationality/"+example["nation"]+"/hq_menu_flag"
            replay = rt.replay(stem, stem, scale, record)
            values = _doc_values(rt, replay, control)
            yield _record(control, scale, f"指挥范围 {mp} MP／{trucks} 辆卡车", values.pop("width"),
                          example["ref"]+" → "+_sources(stem, replay.css_files, ENROUTE + ",4189–4229") + " + " + LAYOUT,
                          "replay", kind="window_layout", key=key, args=[mp, trucks],sample=text,
                          scene=example["scene"],occurrences=example["occurrences"],run_px=env.width(control,scale,False,text),
                          detail="每种初始范围与卡车组合取一个来源，按对应旗帜、指挥点和全名排版。未验证战役进度、屏幕边缘或实际可见性。",
                          **values)


def _menu_row(replay, stem, name):
    prefix = stem + "#" + name
    box = at_own_box(replay.objects[prefix])
    text = replay.objects[prefix + "/text"]
    x, _, w, _ = at_own_box(text)
    l, _, r, _ = pad(text.css_node)
    left, right = max(0, x + l), min(box[2], x + w - r)
    neighbors = {}
    for suffix in ("img", "shortcut"):
        part = replay.objects.get(prefix + "/" + suffix)
        if part:
            pos, _, width, _ = at_own_box(part)
            neighbors[suffix] = at_own_box(part)
            if pos >= x and width > 0:
                right = min(right, pos)
            elif pos + width > left:
                left = pos + width
    return dict(allocated_width=max(0, w-l-r), non_overlap_width=max(0, right-left),
                row_width=box[2], reserved=box[2]-max(0, right-left),
                row_box=box, text_box=at_own_box(text), adjacent_boxes=neighbors,
                window_box=at_own_box(replay.window), scale_applied=replay.scale)


def _menu_case(rt, stem, scale, items, caption=None):
    record = rt.template(stem)
    content = by_name(record, "content")
    if caption:
        append(content, {"type": "label", "name": "phase2_caption", "text": caption})
        append(content, {"type": "separator"})
    stock_fields = {name: None for name in ("img", "shortcut")
                    if stem == "game_main_menu" or any(item.get(name) for item in items)}
    for i, item in enumerate(items):
        append(content, {"type": "menu_item", "name": f"phase2_item_{i}"} | stock_fields | item)
    return rt.replay(stem, stem, scale, record)


def _shortcut_rows(rt,env,texts):
    import p2_shortcuts
    stem = "game_main_menu"
    source = ("lib/uoc2/game_world/ctrl.pyc:4634–4652,4749–4752,4988–4989 + "
              "lib/uoc2/settings.pyc:124–129 + lib/engine/ui/state.pyc:536–558")
    for key, default, stress in p2_shortcuts.samples(env):
        for case,shortcut in (("未绑定",None),("原版默认",default),("三个修饰键的条件模型",stress)):
            primary = {"text":texts[key]}
            if shortcut:
                primary["shortcut"] = shortcut
            for scale in SCALES:
                replay = _menu_case(rt,stem,scale,[primary,{"text":texts["id_track_score"],"img":"ui/menu_radio_selected"}])
                for i,term in enumerate((key,"id_track_score")):
                    row = _menu_row(replay,stem,"phase2_item_"+str(i))
                    yield _record("game_main_menu#menu_item",scale,case+" · "+texts[key],None,
                        _sources(stem,replay.css_files,source)+" + "+MENU, "model", kind="menu_fixture",key=term,
                        companion_key=key if i else "id_track_score",shortcut_sample=shortcut if not i else None,
                        image_sample="ui/menu_radio_selected" if i else None, sample=texts[term],
                        detail="两行菜单的条件布局。快捷键取设置模式默认值或标示的测试值，计分行使用单选图标。"
                               "不读取个人按键，文字槽与同列条目联动，不给通用净宽上限。",**row)


def _menus(rt, env, texts):
    yield from _shortcut_rows(rt,env,texts)
    dak = next((k for k, text in texts.items() if text == "德国非洲军" and k.startswith("id_hq_name_brief_")), None)
    enroute = "game_enroute_menu#enroute_item"
    companions = {r["key"] for r in env.bindings if r["control"] == enroute and r["key"] in texts
                  and r["key"].startswith("id_hq_name_brief_")}
    sample = max(companions, key=lambda key: (len(texts[key]), key), default=None)
    if dak and enroute in env.controls:
        base = {"text": texts[dak], "img": "nationality/german/hq_menu_flag"}
        conditional = [[base]]
        if sample:
            conditional.append([base, {"text": texts[sample], "img": "nationality/us/hq_menu_flag"}])
        for items in conditional:
            for scale in SCALES:
                replay = _menu_case(rt, "game_enroute_menu", scale, items, env.lookup("id_deploy_now"))
                row = _menu_row(replay, "game_enroute_menu", "phase2_item_0")
                detail = "用实际译文和原版旗帜像素尺寸走原生布局。净宽为文字槽扣除图像外框重合后的保守值，只适用于这一条目组合。"
                yield _record(enroute, scale, f"增援列表／{len(items)} 条样本", None,
                              _sources("game_enroute_menu", replay.css_files, ENROUTE) + " + " + MENU,
                              "model", kind="menu_fixture", key=dak, detail=detail,
                              companion_key=sample if len(items) > 1 else None, **row)
    for stem, control, first, second, fixtures, caller in (
        ("options_menu", "options_menu#setting_item", "id_chi", "id_eng", ((None, None),),
         "lib/uoc2/main_screen/opt_ctrl.pyc:175–194,195–303"),
        ("hq_menu", "hq_menu#force_pool_item", "id_cz_s_towed_at_dlc9_brief", "id_cz_s_eng_dlc9_brief",
         (("nationality/czechoslovak_s/hq_menu_flag", None), ("nationality/czechoslovak_s/hq_menu_flag", "¢24")),
         "lib/uoc2/game_world/hq_ctrl.pyc:438–467,799–865"),
    ):
        if control not in env.controls or first not in texts:
            continue
        for image, shortcut in fixtures:
            for scale in SCALES:
                first_item = {"text": texts[first]}
                second_item = {"text": texts.get(second, texts[first])}
                if image:
                    first_item["img"] = image
                if shortcut:
                    first_item["shortcut"] = shortcut
                items = [first_item, second_item]
                replay = _menu_case(rt, stem, scale, items)
                row = _menu_row(replay, stem, "phase2_item_0")
                detail = "代表文字输入原生布局。窗口可随条目增宽，当前分配不能作为通用净宽上限。"
                if stem == "hq_menu":
                    detail += " 司令部菜单的快捷列可显示价格，此处以 ¢24 为条件输入。"
                state = "含同排文字模型" if shortcut else "无同排文字模型"
                yield _record(control, scale, state, None, _sources(stem, replay.css_files, caller) + " + " + MENU,
                              "model", kind="menu_fixture", key=first, image_sample=image,
                              shortcut_sample=shortcut, detail=detail, **row)
    short = "id_unit_name_brief_100_dot__Leichte"
    long = "id_unit_name_brief_17_dot__SS_minus_PzGr__singlequote_GvB_singlequote_"
    if enroute in env.controls and short in texts and long in texts:
        for size, keys in (("单条短名", (short,)), ("短名与长名同列", (short, long))):
            items = [{"text": texts[key], "img": "nationality/german/hq_menu_flag"} for key in keys]
            for scale in SCALES:
                replay = _menu_case(rt, "game_enroute_menu", scale, items, env.lookup("id_deploy_now"))
                row = _menu_row(replay, "game_enroute_menu", "phase2_item_0")
                yield _record(enroute, scale, "部队增援列表／" + size, None,
                              _sources("game_enroute_menu", replay.css_files, ENROUTE) + " + " + MENU,
                              "model", kind="menu_fixture", key=short, companion_key=long if len(keys) > 1 else None,
                              detail="两条原版在途部队用同国旗构造条件样本。其实际出场与到达回合独立，固定列净宽不适用于其他条目组合。",
                              **row)


def collect(env):
    """Build original-window evidence in memory without accessing player state."""
    import p2_shortcuts
    runtime = Runtime(env)
    texts = _key_texts(env)
    records = [*_documents(runtime, env, texts), *_range_cases(runtime, env), *_menus(runtime, env, texts)]
    bound = {(r["key"], r["control"]) for r in env.bindings if r["confidence"] == "确认"}
    for row in records:
        if row.get("key") and (row["key"], row["control"]) not in bound:
            raise ValueError(f"Phase 2 fixture uses a key without confirmed Phase 1 binding: {row['key']}/{row['control']}")
    return records, {
        "controls": len({r["control"] for r in records}), "records": len(records),
        "by_evidence": dict(Counter(r["evidence"] for r in records)),
        "by_kind": dict(Counter(r["kind"] for r in records)),
        "scales": list(SCALES), "primary_scale": 150, "live_game_tested": False,
        "research_sha256": RESEARCH_PINS, "hotkey_defaults": p2_shortcuts.PINS,
        "original_bytecode_sha256": {MULTILINE: MULTILINE_SHA},
        "png_ihdr_sha256": dict(sorted(runtime.source_hashes.items())),
    }
