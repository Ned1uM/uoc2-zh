"""Read-only verification of the current local release candidate."""
import argparse
import csv
import hashlib
import os
import re
import zipfile
from pathlib import Path
from prepare import W, P, base, read, sha
from preflight import check, render


def verify(stable=False):
    if not __debug__:
        raise RuntimeError("禁止关闭断言")
    base()
    steamapps = P.parents[2]
    acf = (steamapps / "appmanifest_809230.acf").read_text("utf8")
    assert re.search(r'"buildid"\s+"25892462"', acf), "Steam 版本变化"
    source = W / "translation_status.json"
    fingerprint = sha(source)
    folder = W / "release" / ("v1-rc-" + fingerprint[:10])
    candidate = folder
    if stable:
        folder = W / "release/v1.0.0"
    info = read(folder / "manifest.json")
    if stable:
        assert info["version"] == "v1.0.0" and info["channel"] == "stable"
        assert info["source_candidate"] == candidate.name
        assert info["game_tested"] and info["yaml_sha256"] in (folder / info["evidence"]).read_text("utf8")
        assert info["deferred_sha256"] == sha(folder / "后续版本待校对.csv")
        assert info["deferred_sha256"] == sha(candidate / "后续版本待校对.csv")
        assert info["zip_sha256"] == sha(candidate / "UoC2_ZH_Proofread-v1-rc.zip")
    assert info["build"] == 25892462 and info["status_sha256"] == fingerprint
    rows, _, expected, _ = render()
    eng = [r for r in rows if r["en"] is not None]
    assert len(rows) == info["entries"] == 16841 and len(eng) == info["english"] == 16805
    assert all(r["state"] in ("保留", "改译", "存疑") for r in eng)
    assert info["changed"] == sum(r["text"] != r["zh"] for r in eng)
    pending = {r["n"]: (r["k"], r["text"]) for r in eng if r["state"] == "存疑"}
    with (folder / "后续版本待校对.csv").open(encoding="utf-8-sig", newline="") as f:
        records = list(csv.DictReader(f))
    assert len(records) == info["deferred"] == len(pending)
    assert pending == {int(r["序号"]): (r["键路径"], r["首版暂定译文"]) for r in records}
    name = "UoC2_ZH_Proofread-v1.0.0.zip" if stable else "UoC2_ZH_Proofread-v1-rc.zip"
    if stable:
        assert info["archive"] == name
    archive = folder / name
    assert sha(archive) == info["zip_sha256"], "ZIP 指纹不符"
    path = "UoC2_ZH_Proofread/localization/chi/strings.yml"
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == [path] and z.testzip() is None
        data = z.read(path)
    assert hashlib.sha256(data).hexdigest() == info["yaml_sha256"]
    check(data, expected)
    assert sha(source) == fingerprint
    print("稳定版离线通过" if stable else "候选离线通过", folder, "分支", len(rows), "暂定", len(records))
    local = Path(os.environ["LOCALAPPDATA"]) / ".uoc2" / "_packages"
    print("目标文件", local / path, "包目录已存在", (local / path.split("/")[0]).exists())
    for root in (local, steamapps / "workshop/content/809230"):
        print("检查", root, "存在" if root.is_dir() else "目录缺失，需核实")
        if root.is_dir():
            for f in root.rglob("*"):
                if f.is_file() and f.suffix.lower() in (".yml", ".yaml") and f.parent.name.lower() == "chi":
                    print("本包" if f == local / path and sha(f) == info["yaml_sha256"] else "可能冲突", f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--stable", action="store_true", help="核对已验收的 v1.0.0 稳定版")
    verify(parser.parse_args().stable)
