"""Build or verify a versioned candidate without changing the stable package."""
import argparse
import csv
import hashlib
import json
import re
import subprocess
import zipfile

from prepare import W, P, base, read, sha
from preflight import check, parse, render
from project_status import check_scope, load_project, require, scope_baseline
from candidate_checks import regression
from supplements import check_dictionary_keys, reviewed_supplements, supplement_fingerprint


PACKAGE_PATH = "UoC2_ZH_Proofread/localization/chi/strings.yml"
BACKLOG = "后续版本待校对.csv"
DELTA = "相比稳定版的改动.csv"
BACKLOG_HEADER = ("序号", "模块", "键路径", "英文", "原版中文", "暂定译文", "采用来源", "存疑依据", "复核依据", "批次")
DELTA_HEADER = ("序号", "模块", "键路径", "英文", "稳定版译文", "候选译文", "复核依据")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive_yaml(path):
    with zipfile.ZipFile(path) as archive:
        require(archive.namelist() == [PACKAGE_PATH], "ZIP 路径或条目数量不符")
        # Reading the sole member to EOF checks its CRC as well.
        return archive.read(PACKAGE_PATH)


def release_status(version):
    """Reopen the exact numbered snapshot after the working dictionary advances."""
    require(re.fullmatch(r"v\d+\.\d+\.\d+(?:-rc\.\d+)?", version), "发布版本号无效")
    manifest = read(W / "release" / version / "manifest.json")
    require(manifest["version"] == version, "发布版本与清单不符")
    fingerprint = manifest["status_sha256"]
    data = (W / "translation_status.json").read_bytes()
    if digest(data) != fingerprint:
        data = subprocess.check_output(["git", "show", f"{version}:UoC2-ZH/translation_status.json"], cwd=W)
    require(digest(data) == fingerprint, "历史工作稿与发布指纹不一致")
    return json.loads(data)


def baseline(version, build):
    folder = W / "release" / version
    manifest = read(folder / "manifest.json")
    require(manifest["version"] == version and manifest["channel"] == "stable", "稳定版清单版本或渠道不符")
    require(manifest["build"] == build and manifest["game_tested"], "稳定版未实测或 Build 不符")
    require(manifest["archive"] == f"UoC2_ZH_Proofread-{version}.zip", "稳定包名称不匹配")
    archive = folder / manifest["archive"]
    require(sha(archive) == manifest["zip_sha256"], "稳定版 ZIP 指纹不符")
    data = archive_yaml(archive)
    require(digest(data) == manifest["yaml_sha256"], "稳定版 YAML 指纹不符")
    return manifest, parse(data, version)


def candidate_data(stable_version, build, groups, *, scope=None):
    frozen, _, _ = base()
    old_info, old = baseline(stable_version, build)
    steamapps = P.parents[2]
    acf = (steamapps / "appmanifest_809230.acf").read_text("utf8")
    require(re.search(rf'"buildid"\s+"{build}"', acf), "Steam 版本变化")
    status_path = W / "translation_status.json"
    fingerprint = sha(status_path)
    status = read(status_path)
    scope = scope or {}
    inherited = old_info.get("supplements_sha256")
    approval = scope.get("supplements_sha256")
    supplements_sha256 = supplement_fingerprint(scope.get("version", ""), inherited, approval)
    require(status.get("supplements_sha256") == supplements_sha256, "工作稿补缺与冻结范围不一致")
    old_supplements = reviewed_supplements(build, inherited)
    supplements = reviewed_supplements(build, supplements_sha256)
    rows, data, expected, _ = render(status=status)
    require(sha(status_path) == fingerprint, "构建期间状态变化")
    english = [r for r in rows if r["en"] is not None]
    require(len(english) == old_info["english"] and len(rows) == old_info["entries"] == len(frozen),
            "分支数量与冻结基线不符")
    require(all(type(row["n"]) is int and row["n"] == n and frozen[n]["k"] == row["k"] for n, row in enumerate(rows, 1)),
            "序号与冻结键不匹配")
    require(all(r["state"] in ("改译", "保留", "存疑") for r in english), "存在未完成初审的英文分支")
    require(all(r["text"].strip() or r["text"] == r["zh"] == r["en"] for r in rows), "出现空白译文")
    keys = {r["n"]: tuple(r["k"].split("/")) for r in rows}
    original = set(keys.values())
    check_dictionary_keys(old, original, old_supplements)
    check_dictionary_keys({k: (text, 0, tag) for k, (text, tag) in expected.items()}, original, supplements)
    require(all(old[k][2] == expected[k][1] for k in old), "候选键型变化")
    pending = [r for r in english if r["state"] == "存疑"
               or r.get("review_note", "").startswith("暂译，待考。")]
    backlog = [(r["n"], r["module"], r["k"], r["en"], r["zh"], r["text"],
                "沿用原译" if r["text"] == r["zh"] else "采用修订", r["note"], r.get("review_note", ""), r["batch"])
               for r in pending]
    changes = []
    for row in rows:
        previous = old[tuple(row["k"].split("/"))][0]
        if previous != row["text"]:
            changes.append((row["n"], row["module"], row["k"], row["en"], previous, row["text"], row.get("review_note") or row["note"]))
    check_scope(groups, frozen, (r[0] for r in changes))
    if approval is not None:
        from review_cycle import edit_digest
        require(edit_digest((n, previous, text) for n, _, _, _, previous, text, _ in changes) == scope.get("edits_sha256"),
                "改译与已核准的旧项指纹不一致")
    require(changes, "候选必须与稳定版存在实际译文差异")
    info = dict(build=build, entries=len(rows), english=len(english),
                changed=sum(r["text"] != r["zh"] for r in english), deferred=len(backlog),
                status_sha256=fingerprint, yaml_sha256=digest(data), source_version=stable_version,
                source_zip_sha256=old_info["zip_sha256"], source_yaml_sha256=old_info["yaml_sha256"],
                changed_since_stable=len(changes), game_tested=False)
    if supplements:
        info.update(supplements_sha256=supplements_sha256, dictionary_entries=len(expected),
                    added_since_stable=len(supplements) - len(old_supplements))
    return data, expected, backlog, changes, info, keys


def write_csv(path, header, records):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows([header, *records])


def verify_csv(path, header, records):
    with path.open(encoding="utf-8-sig", newline="") as file:
        actual = list(csv.reader(file))
    expected = [list(header), *[["" if value is None else str(value) for value in row] for row in records]]
    require(actual == expected, f"CSV 不一致：{path.name}")


def verify_files(folder, version, expected, backlog, changes, info, keys):
    manifest = read(folder / "manifest.json")
    require(manifest["version"] == version and manifest["channel"] == "candidate", "候选清单版本或渠道不符")
    require(all(manifest[k] == v for k, v in info.items()), "候选清单与状态不一致")
    for field in ("supplements_sha256", "dictionary_entries", "added_since_stable"):
        require((field in manifest) == (field in info), "候选清单的补缺记录与状态不一致")
    archive = folder / f"UoC2_ZH_Proofread-{version}.zip"
    require(manifest["archive"] == archive.name and sha(archive) == manifest["zip_sha256"], "候选包名称或指纹不符")
    data = archive_yaml(archive)
    require(digest(data) == manifest["yaml_sha256"], "候选 YAML 指纹不符")
    decoded = check(data, expected)
    regression({n: decoded[k][0] for n, k in keys.items()}, revised_objectives="supplements_sha256" in info)
    for name, hash_key, header, records in ((BACKLOG, "deferred_sha256", BACKLOG_HEADER, backlog),
                                            (DELTA, "delta_sha256", DELTA_HEADER, changes)):
        require(sha(folder / name) == manifest[hash_key], "随包 CSV 指纹不符")
        verify_csv(folder / name, header, records)


def run(version, stable_version, verify_only):
    if not verify_only:
        from review_cycle import snapshot
        rows, _, added = snapshot()
        require(not added and not any(r["review"].startswith("待合并复核 ") for r in rows.values()), "存在未合并复核，禁止构建")
    if not __debug__:
        raise RuntimeError("依赖的源文件检查必须启用断言，禁止 -O")
    cfg, groups = load_project()
    require(cfg["stage"] != "planning", "当前为工作稿。请在对应标签下验证旧候选；工作稿不构建。")
    version = version or cfg["candidate"]
    base_version = scope_baseline(cfg)
    stable_version = stable_version or base_version
    require((version, stable_version) == (cfg["candidate"], base_version), "版本与冻结计划不一致")
    folder = W / "release" / version
    if not verify_only and folder.exists():
        raise FileExistsError(f"版本目录已存在，拒绝覆盖：{folder}")
    if not verify_only:
        require(cfg["stage"] == "building", "状态不允许构建")
    path = W / "reports" / cfg["scope"]
    scope = read(path)
    require(sha(path) == cfg["scope_sha256"], "范围指纹变化，请核对已批准清单")
    data, expected, backlog, changes, info, keys = candidate_data(stable_version, cfg["build"], groups, scope=scope)
    if not verify_only:
        # Keep an incomplete build for diagnosis; the published version directory
        # appears only after its contents have passed verification.
        stage = folder.with_name(version + ".building")
        stage.mkdir(exist_ok=False)
        archive = stage / f"UoC2_ZH_Proofread-{version}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr(PACKAGE_PATH, data)
        write_csv(stage / BACKLOG, BACKLOG_HEADER, backlog)
        write_csv(stage / DELTA, DELTA_HEADER, changes)
        manifest = dict(info, version=version, channel="candidate", archive=archive.name,
                        zip_sha256=sha(archive), deferred_sha256=sha(stage / BACKLOG), delta_sha256=sha(stage / DELTA))
        (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", "utf8")
        verify_files(stage, version, expected, backlog, changes, info, keys)
        require(sha(W / "translation_status.json") == info["status_sha256"] and load_project() == (cfg, groups),
                "构建时工作状态或范围已变化")
        stage.rename(folder)
    else:
        verify_files(folder, version, expected, backlog, changes, info, keys)
    print("候选离线验收通过", version, "分支", info["entries"], "相对稳定版改动", len(changes),
          "补缺", info.get("added_since_stable", 0), "暂定", len(backlog))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", nargs="?", help="候选版本，例如 v1.1.0-rc.1")
    parser.add_argument("--base", help="对应稳定基线")
    parser.add_argument("--verify", action="store_true", help="只读核验现有候选")
    args = parser.parse_args()
    if not args.version and not args.verify:
        parser.error("构建必须显式指定候选号")
    run(args.version, args.base, args.verify)
