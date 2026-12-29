"""Replay the controller's numbered MultiLine children in the stock tooltip hosts."""

from collections import Counter, defaultdict
from hashlib import sha256

from p3_shared import SCALES
from p2_window_native import Unmeasurable, append, by_name
from p3_multi_native import inserted_frames


TOOLTIPS = "lib/uoc2/common/tooltips.pyc"
HQ = "lib/uoc2/game_world/hq_ctrl.pyc"
THEATER = "lib/uoc2/game_world/theater_ctrl.pyc"
CONTROLLERS = {
    TOOLTIPS: "35ff21e5d04735722b006a86d89a0f506cece2540185d895ed03b5415eefb615",
    HQ: "d78e6320b34fcdf22e12ad3c3da18f4f25a285cf3aafa38ee657ee236b763a00",
    THEATER: "e177540706a4eb920db2b3931793462e057e6fa50707746c22a8bb2bf0fad5bd",
}
ROUTES = {
    "tooltip_legend#bullet": ("tooltip_legend", TOOLTIPS, "legend_sheet_super_tooltip:140–153"),
    "tooltip_sheet#bullet": ("tooltip_sheet", TOOLTIPS, "sheet_super_tooltip:188–200"),
    "tooltip_hq_action#bullet": ("tooltip_hq_action", HQ, "HQCtrl._hq_action_tooltip:1115–1124"),
    "tooltip_hq_menu_spec#bullet": ("tooltip_hq_menu_spec", TOOLTIPS, "spec_super_tooltip:326–337"),
    "tooltip_theater#bullet": ("tooltip_hq_action", THEATER, "TheaterCtrl._theater_tooltip:208–221"),
}
LEGEND = "tooltip_legend#bullet"
WIDTH_BASIS = "现有提示框模板插入原生项目符号后回放的正文净宽"
YML_HEAD = "_packages/base/config/ui/yml/"


def _route_key(control, key):
    prefix, marker, tail = key.rpartition("_bullet_")
    if not marker:
        raise ValueError("项目符号键缺少分节标记 " + key)
    slot, _, index = tail.partition("_") if control == LEGEND else ("", "", tail)
    if (control == LEGEND and slot not in {"1", "2", "3"}) or not index.isdecimal() or int(index) < 1:
        raise ValueError("项目符号键的序号不符合原版规则 " + key)
    return prefix, "bullet_" + slot + "_div" if slot else "bullet_div"


def _series(env, profile, prefix, slot):
    """Mirror has_str_id/get from index 1, preserving the real dictionary text."""
    key_stem = prefix + "_bullet_"
    if slot != "bullet_div":
        key_stem += slot.split("_")[1] + "_"
    index = 1
    while (body := env.tr(key_stem + str(index), profile)) is not None:
        if not isinstance(body, str):
            raise Unmeasurable("项目符号原值尚需分支或参数 " + key_stem + str(index))
        yield key_stem + str(index), body
        index += 1


def _fixture(rt, control, prefix, css, scale, profile):
    stem = control.split("#", 1)[0]
    record = rt.template(stem)
    hosts = [f"bullet_{index}_div" for index in (1, 2, 3)] if control == LEGEND else ["bullet_div"]
    content = by_name(record, "content")
    children = {}
    for slot in hosts:
        parent = by_name(record, slot)
        has_children = False
        for key, text in _series(rt.env, profile, prefix, slot):
            # The controllers use the same id "bullet" for every appended child.
            node = append(parent, dict(type="multiline", classes="bullet", name="bullet", text=text))
            children[node.address] = (key, text, slot, parent.line)
            has_children = True
        if not has_children:
            content.children.remove(parent)

    frames = inserted_frames(rt, stem, css, scale, profile, record, children, WIDTH_BASIS)
    return {key: frames[address] | dict(text=text, slot=slot, template_line=line)
            for address, (key, text, slot, line) in children.items() if address in frames}


def collect(native, binds, rows_by_key):
    """Rebuild each confirmed prefix, including sibling rows, at all three scales."""
    env = native.env
    for path, digest in CONTROLLERS.items():
        if sha256((env.game / path).read_bytes()).hexdigest() != digest:
            raise ValueError("原版项目符号控制器已变化 " + path)
    groups = defaultdict(dict)
    for key, links in binds.items():
        for control in links.keys() & ROUTES.keys():
            lex = rows_by_key[key]
            if len(lex) != 1 or lex[0][1]["params"] or lex[0][1]["branch"]:
                continue
            prefix, slot = _route_key(control, key)
            groups[control, prefix][key] = (lex[0][0], slot)
    records, gaps, profiles = {}, Counter(), Counter()
    sources = dict(CONTROLLERS)
    for (control, prefix), keys in sorted(groups.items()):
        css, controller, method = ROUTES[control]
        yml = YML_HEAD + control.split("#", 1)[0] + ".yml"
        if yml not in sources:
            sources[yml] = sha256((env.game / yml).read_bytes()).hexdigest()
        for scale in SCALES:
            frames = {}
            for profile, runtime in native.runtimes.items():
                try:
                    frames[profile] = _fixture(runtime, control, prefix, css, scale, profile)
                except Unmeasurable as exc:
                    frames[profile] = {}
                    gaps[str(exc)] += 1
            for key, (path, slot) in keys.items():
                own = {p: by_key[key] for p, by_key in frames.items() if key in by_key}
                if not own:
                    continue
                if {entry["slot"] for entry in own.values()} != {slot}:
                    raise ValueError("项目符号分节回放与原版键不符 " + key)
                for profile, entry in own.items():
                    for filename in entry["css_files"]:
                        if filename not in sources:
                            sources[filename] = sha256((env.game / filename).read_bytes()).hexdigest()
                    profiles[profile] += 1
                line = next(iter(own.values()))["template_line"]
                if "base" in own:
                    own["enhanced"] = own["base"]
                records[key, control, scale] = dict(
                    source=f"{controller} · {method} + {yml}:{line} · #{slot} > multiline.bullet",
                    path=path, profile_frames=own,
                    condition="连号键由控制器直接取词并生成项目符号；回放覆盖正文栏，同窗其他运行时内容与屏幕位置待核。",
                )
    stats = dict(instances=len(groups), replay_profiles=dict(profiles), fixture_gaps=dict(gaps),
                 source_sha256=sources, official_image_headers=native.official.source_hashes)
    return records, stats
