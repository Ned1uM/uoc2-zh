"""Build or verify a versioned candidate without changing the stable package."""
import argparse
import csv
import hashlib
import json
import re
import zipfile

from prepare import W, P, base, read, sha
from preflight import check, parse, render


BUILD = 25892462
PACKAGE_PATH = "UoC2_ZH_Proofread/localization/chi/strings.yml"
BACKLOG = "后续版本待校对.csv"
DELTA = "相比稳定版的改动.csv"
BACKLOG_HEADER = ("序号", "模块", "键路径", "英文", "原版中文", "暂定译文", "采用来源", "存疑依据", "复核依据", "批次")
DELTA_HEADER = ("序号", "模块", "键路径", "英文", "稳定版译文", "候选译文", "复核依据")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def archive_yaml(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == [PACKAGE_PATH] and archive.testzip() is None
        return archive.read(PACKAGE_PATH)


def baseline(version):
    folder = W / "release" / version
    manifest = read(folder / "manifest.json")
    assert manifest["version"] == version and manifest["channel"] == "stable"
    assert manifest["build"] == BUILD and manifest["game_tested"]
    archive = folder / manifest["archive"]
    assert sha(archive) == manifest["zip_sha256"]
    data = archive_yaml(archive)
    assert digest(data) == manifest["yaml_sha256"]
    return manifest, parse(data, version)


def candidate_data(stable_version):
    base()
    steamapps = P.parents[2]
    acf = (steamapps / "appmanifest_809230.acf").read_text("utf8")
    assert re.search(r'"buildid"\s+"25892462"', acf), "Steam 版本变化"
    status_path = W / "translation_status.json"
    fingerprint = sha(status_path)
    rows, data, expected, _ = render()
    assert sha(status_path) == fingerprint, "构建期间状态变化"
    english = [r for r in rows if r["en"] is not None]
    assert len(english) == 16805 and len(rows) == 16841
    assert all(r["state"] in ("改译", "保留", "存疑") for r in english)
    assert all(r["text"].strip() or r["text"] == r["zh"] == r["en"] for r in rows)
    old_info, old = baseline(stable_version)
    assert set(old) == set(expected), "稳定版与候选键不一致"
    assert all(old[k][2] == expected[k][1] for k in old), "候选键型变化"
    pending = [r for r in english if r["state"] == "存疑"]
    backlog = [(r["n"], r["module"], r["k"], r["en"], r["zh"], r["text"],
                "沿用原译" if r["text"] == r["zh"] else "采用修订", r["note"], r.get("review_note", ""), r["batch"])
               for r in pending]
    changes = []
    for row in rows:
        previous = old[tuple(row["k"].split("/"))][0]
        if previous != row["text"]:
            changes.append((row["n"], row["module"], row["k"], row["en"], previous, row["text"], row.get("review_note") or row["note"]))
    assert changes, "候选必须与稳定版存在实际译文差异"
    info = dict(build=BUILD, entries=len(rows), english=len(english),
                changed=sum(r["text"] != r["zh"] for r in english), deferred=len(backlog),
                status_sha256=fingerprint, yaml_sha256=digest(data), source_version=stable_version,
                source_zip_sha256=old_info["zip_sha256"], source_yaml_sha256=old_info["yaml_sha256"],
                changed_since_stable=len(changes), game_tested=False)
    return data, expected, backlog, changes, info


def write_csv(path, header, records):
    with path.open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows([header, *records])


def verify_csv(path, header, records):
    with path.open(encoding="utf-8-sig", newline="") as file:
        actual = list(csv.reader(file))
    expected = [list(header), *[["" if value is None else str(value) for value in row] for row in records]]
    assert actual == expected, f"CSV 不一致：{path.name}"


def verify_files(folder, version, expected, backlog, changes, info):
    manifest = read(folder / "manifest.json")
    assert manifest["version"] == version and manifest["channel"] == "candidate"
    assert all(manifest[k] == v for k, v in info.items()), "候选清单与状态不一致"
    archive = folder / f"UoC2_ZH_Proofread-{version}.zip"
    assert manifest["archive"] == archive.name and sha(archive) == manifest["zip_sha256"]
    data = archive_yaml(archive)
    assert digest(data) == manifest["yaml_sha256"]
    check(data, expected)
    for name, hash_key, header, records in ((BACKLOG, "deferred_sha256", BACKLOG_HEADER, backlog),
                                            (DELTA, "delta_sha256", DELTA_HEADER, changes)):
        assert sha(folder / name) == manifest[hash_key]
        verify_csv(folder / name, header, records)


def run(version, stable_version, verify_only):
    assert __debug__, "禁止关闭断言"
    assert re.fullmatch(r"v\d+\.\d+\.\d+-rc\.\d+", version), "候选版本格式无效"
    assert re.fullmatch(r"v\d+\.\d+\.\d+", stable_version), "稳定版版本格式无效"
    folder = W / "release" / version
    data, expected, backlog, changes, info = candidate_data(stable_version)
    if not verify_only:
        if folder.exists():
            raise FileExistsError(f"版本目录已存在，拒绝覆盖：{folder}")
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
        verify_files(stage, version, expected, backlog, changes, info)
        stage.rename(folder)
    verify_files(folder, version, expected, backlog, changes, info)
    print("候选离线验收通过", version, "分支", info["entries"], "相对稳定版改动", len(changes), "暂定", len(backlog))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="候选版本，例如 v1.1.0-rc.1")
    parser.add_argument("--base", default="v1.0.0", help="对应稳定基线")
    parser.add_argument("--verify", action="store_true", help="只读核验现有候选")
    args = parser.parse_args()
    run(args.version, args.base, args.verify)
