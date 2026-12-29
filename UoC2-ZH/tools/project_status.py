"""Read-only handoff and scope checks. Never grants permission to act."""
import re
from prepare import W, read, sha


def require(ok, message):
    if not ok:
        raise ValueError(message)


def scope_baseline(cfg):
    promoted = cfg["candidate"].rsplit("-rc.", 1)[0] == cfg["stable"]
    if cfg["stage"] == "stable" or (cfg["stage"] == "planning" and promoted):
        stable = read(W / "release" / cfg["stable"] / "manifest.json")
        require(cfg["candidate"].rsplit("-rc.", 1)[0] == cfg["stable"]
                and stable["source_candidate"] == cfg["candidate"], "正式版与来源候选不符")
        return stable["source_version"]
    return cfg["stable"]


def load_project():
    cfg = read(W.parent / "PROJECT_STATUS.json")
    require(cfg["stage"] in {"planning", "building", "awaiting_game_test", "game_tested", "stable"},
            "未知项目阶段")
    require(re.fullmatch(r"v\d+\.\d+\.\d+", cfg["stable"]), "稳定版号无效")
    require(re.fullmatch(r"v\d+\.\d+\.\d+-rc\.\d+", cfg["candidate"]), "候选号无效")
    require(re.fullmatch(r"[\w.-]+\.json", cfg["scope"]), "范围文件名无效")
    file = W / "reports" / cfg["scope"]
    require(sha(file) == cfg["scope_sha256"], "范围指纹变化，请核对已批准清单")
    scope = read(file)
    require(scope["version"] == cfg["candidate"] and scope["base_tag"] == scope_baseline(cfg)
            and str(scope["build"]) == str(cfg["build"]), "范围版本或 Build 不匹配")
    groups = scope["scope"]
    require(isinstance(groups, dict) and groups and all(isinstance(v, list) for v in groups.values()),
            "无有效分组")
    ids = [n for group in groups.values() for n in group]
    require(ids and all(type(n) is int and n > 0 for n in ids) and len(ids) == len(set(ids)),
            "冻结范围序号无效或重复")
    require(set(cfg["completed_groups"]) <= groups.keys(), "完成记录与范围冲突")
    return cfg, groups


def check_scope(groups, available, changed):
    allowed = {n for group in groups.values() for n in group}
    missing = allowed - set(available)
    outside = set(changed) - allowed
    require(not missing, f"冻结序号不存在 {sorted(missing)[:10]}")
    require(not outside, f"越界改译 {sorted(outside)[:10]}")


def summary():
    cfg, groups = load_project()
    stable = read(W / "release" / cfg["stable"] / "manifest.json")
    require(stable["build"] == cfg["build"] and stable["version"] == cfg["stable"]
            and stable["game_tested"] == cfg["stable_game_tested"], "稳定版状态不符")
    print("稳定", cfg["stable"], "候选", cfg["candidate"], "Build", cfg["build"], cfg["stage"])
    if cfg["stage"] == "planning":
        # The previous release is immutable. A draft has its own changing fingerprint.
        rc = read(W / "release" / cfg["candidate"] / "manifest.json")
        require(rc["version"] == cfg["candidate"] and rc["channel"] == "candidate"
                and rc["source_version"] == scope_baseline(cfg) and rc["build"] == cfg["build"]
                and (W / "reports" / cfg["evidence"]).is_file(), "工作稿的历史候选引用不符")
        if rc["source_version"] == cfg["stable"]:
            require(rc["source_zip_sha256"] == stable["zip_sha256"], "工作稿基线错误")
        else:
            require(rc["zip_sha256"] == stable["zip_sha256"], "来源候选与稳定版不一致")
        path = W / "translation_status.json"
        draft = read(path)
        require(str(draft["build"]) == str(cfg["build"]) and len(draft["entries"]) == rc["entries"],
                "工作稿 Build 或分支数异常")
        pending = sum(r["review"] == "待独立复核" for r in draft["entries"])
        held = sum(r["review"] == "待裁决" for r in draft["entries"])
        print("工作稿", "状态有变化" if sha(path) != rc["status_sha256"] else "尚无变化",
              "待独立复核", pending, "待裁决", held, "（两项独立统计）")
        working = cfg.get("working_translation")
        if working:
            scope_id = working["scope_id"]
            require(re.fullmatch(r"[a-z][a-z0-9-]*", scope_id), "未编号工作稿标识无效")
            scope_file = W / "reports" / (scope_id + "-scope.json")
            require(sha(scope_file) == working["scope_sha256"], "工作稿范围指纹异常")
            scope = read(scope_file)
            require(scope["version"] == scope_id and scope["purpose"] == "working_translation"
                    and scope["base_tag"] == cfg["stable"] and scope["build"] == cfg["build"],
                    "工作稿来源有变化")
            if working.get("merged"):
                from supplements import supplement_fingerprint, reviewed_supplements
                marker = supplement_fingerprint(scope_id, stable.get("supplements_sha256"),
                                                scope.get("supplements_sha256"))
                require(sha(path) == working["status_sha256"] and draft["supplements_sha256"] == marker
                        and sha(W / "working/localization/chi/strings.yml") == working["yaml_sha256"],
                        "工作稿或主文件指纹不符")
                print("已合并专项", scope_id, "旧项分支", sum(map(len, scope["scope"].values())),
                      "累计补缺", len(reviewed_supplements(cfg["build"], marker)))
    elif cfg["stage"] == "stable":
        rc = read(W / "release" / cfg["candidate"] / "manifest.json")
        require(stable["channel"] == "stable" and cfg["stable_game_tested"] and cfg["candidate_game_tested"]
                and rc["version"] == cfg["candidate"] and rc["channel"] == "candidate"
                and rc["source_version"] == scope_baseline(cfg) and rc["build"] == cfg["build"]
                and all(stable[key] == rc[key] for key in ("zip_sha256", "yaml_sha256", "status_sha256",
                                                          "deferred_sha256", "delta_sha256"))
                and stable["status_sha256"] == sha(W / "translation_status.json")
                and set(cfg["completed_groups"]) == groups.keys()
                and (W / "reports" / cfg["evidence"]).is_file(), "正式版状态漂移，请核对验收记录")
        print("已验收", ",".join(cfg["completed_groups"]), "范围", sum(map(len, groups.values())),
              "改译", stable["changed_since_stable"], "暂定", stable["deferred"])
    elif cfg["stage"] in ("awaiting_game_test", "game_tested"):
        rc = read(W / "release" / cfg["candidate"] / "manifest.json")
        require(rc["version"] == cfg["candidate"] and rc["source_version"] == cfg["stable"]
                and rc["build"] == cfg["build"] and rc["source_zip_sha256"] == stable["zip_sha256"]
                and rc["status_sha256"] == sha(W / "translation_status.json")
                and cfg["candidate_game_tested"] == (cfg["stage"] == "game_tested")
                and set(cfg["completed_groups"]) == groups.keys()
                and (W / "reports" / cfg["evidence"]).is_file(), "候选状态漂移，请核对验收记录")
        print("已完成", ",".join(cfg["completed_groups"]), "范围", sum(map(len, groups.values())),
              "改译", rc["changed_since_stable"], "暂定", rc["deferred"])
        if "supplements_sha256" in rc:
            from supplements import reviewed_supplements, supplement_fingerprint
            marker = rc["supplements_sha256"]
            count = len(reviewed_supplements(cfg["build"], marker))
            inherited = stable.get("supplements_sha256")
            approval = read(W / "reports" / cfg["scope"]).get("supplements_sha256")
            added = count - len(reviewed_supplements(cfg["build"], inherited))
            require(marker == supplement_fingerprint(cfg["candidate"], inherited, approval)
                    and marker == read(W / "translation_status.json").get("supplements_sha256")
                    and rc["dictionary_entries"] == rc["entries"] + count
                    and rc["added_since_stable"] == added, "补缺状态漂移")
            print("独立补缺", count, "本版新增", rc["added_since_stable"], "词典分支", rc["dictionary_entries"])
    print("暂停", "、".join(cfg["paused"]))
    print(cfg["next_action"])


if __name__ == "__main__":
    from review_cycle import progress
    summary()
    progress()
