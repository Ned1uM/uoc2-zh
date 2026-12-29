"""Rebuild reminder notifications with the real group and complete locale call."""

from hashlib import sha256

from p3_shared import SCALES
from p2_window_native import Unmeasurable, append, by_name
from p3_multi_native import inserted_frames


CONTROL = "reminder#item_notification"
STANDALONE = {"id_enroute_notification", "id_pp_assets_notification",
              "id_theater_assets_notification", "id_trucks_notification"}
ENGINEERING = "id_hq_engineering_level_3_notification"
WORLD = "lib/uoc2/game_world/ctrl.pyc"
CAMPAIGN = "lib/uoc2/main_screen/campaign_ctrl.pyc"
CONTROLLERS = {
    WORLD: "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    CAMPAIGN: "9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
}
YML = "_packages/base/config/ui/yml/reminder.yml"


def _names(case):
    return case.get("joined_keys", {}).get("0", [])


def _fixture(rt, key, text, scale, profile):
    rname = key.removeprefix("id_").removesuffix("_notification")
    record = rt.template("reminder")
    content = by_name(record, "content")
    if key == ENGINEERING:
        by_name(record, "scenario_name").raw["text"] = "id_reminder_dialog_campaign_title"
        by_name(record, "end_turn").raw.update(name="end_conference", text="id_reminder_dialog_campaign_end_conference")
    group = append(content, dict(type="div", classes="reminder_superdiv", name=rname + "_superdiv"))
    bottom_index = content.children.index(by_name(record, "bottom"))
    content.children.insert(bottom_index, content.children.pop())
    append(group, dict(type="label", classes="label_subgroup", text=f"id_{rname}_title"))
    append(group, dict(type="separator"))
    body = append(group, dict(type="multiline", text=text))
    append(group, dict(type="checkbox", name=rname, text=rt.locale(f"id_{rname}_checkbox")))
    frames = inserted_frames(rt, "reminder", "reminder", scale, profile, record, {body.address},
                             "原版提醒分组插在 #bottom 前所得的通知净宽")
    if body.address not in frames:
        return None
    return frames[body.address] | dict(text=text, template_line=content.line)


def _complete(env, key, profile, case):
    if case is None:
        return env.tr(key, profile)
    names = [env.tr(name, profile) for name in _names(case)]
    if not all(names):
        return None
    text = env.tr(key, profile, ", ".join(names))
    lang = "text" if profile == "base" else profile
    if text != case["translations"][lang]["result"]:
        raise ValueError("三级工程完整通知重算与 E1-2 已锁定的分语言样本不一致")
    return text


def collect(native, binds, rows_by_key, cases):
    env = native.env
    for path, expected in CONTROLLERS.items():
        if sha256((env.game / path).read_bytes()).hexdigest() != expected:
            raise ValueError("原版提醒控制器已变化 " + path)
    source_hashes = dict(CONTROLLERS)
    source_hashes[YML] = sha256((env.game / YML).read_bytes()).hexdigest()
    complete_cases = [case for case in cases[ENGINEERING] if _names(case)]
    subjects = {key: None for key in STANDALONE if CONTROL in binds.get(key, {})}
    if complete_cases and CONTROL in binds.get(ENGINEERING, {}):
        subjects[ENGINEERING] = max(complete_cases, key=lambda case: len(_names(case)))

    records = {}
    gaps = {}
    for key, case in sorted(subjects.items()):
        path = case["path"] if case else next(
            (p for p, row in rows_by_key[key] if not row["params"] and not row["branch"]), None)
        if not path:
            continue
        for scale in SCALES:
            profiles = {}
            for profile, runtime in native.runtimes.items():
                text = _complete(env, key, profile, case)
                if not text:
                    continue
                try:
                    frame = _fixture(runtime, key, text, scale, profile)
                except Unmeasurable as exc:
                    gaps.setdefault(key, {})[profile] = str(exc)
                    continue
                if frame:
                    profiles[profile] = frame
                    for filename in frame["css_files"]:
                        if filename not in source_hashes:
                            source_hashes[filename] = sha256((env.game / filename).read_bytes()).hexdigest()
            if not profiles:
                continue
            line = next(iter(profiles.values()))["template_line"]
            if "base" in profiles:
                profiles["enhanced"] = profiles["base"]
            caller = f"{CAMPAIGN}:607–632 + " if case else f"{WORLD}:5427–5436 + "
            source = f"{caller}{WORLD}:5464–5480 + {YML}:{line} · #content > div.reminder_superdiv > multiline"
            condition = "完整通知分组在底部按钮前插入；回放覆盖通知栏，实际提醒组合及屏幕位置待核。"
            if case:
                condition += "会前名单沿用第二阶段代表状态，并按各语言独立取短名后重组。"
            records[key, CONTROL, scale] = dict(source=source, path=path, profile_frames=profiles,
                                                condition=condition, case=case)
    return records, dict(records=len(records), fixture_gaps=gaps, source_sha256=source_hashes)
