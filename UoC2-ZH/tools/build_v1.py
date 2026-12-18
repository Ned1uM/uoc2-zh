"""Build a local, versioned release candidate. Never install or edit reviews."""
import csv
import hashlib
import json
import zipfile
from prepare import W, base, sha
from preflight import render, check


def build():
    if not __debug__:
        raise RuntimeError("请勿关闭断言")
    base()
    source = W / "translation_status.json"
    fingerprint = sha(source)
    rows, data, expected, _ = render()
    assert sha(source) == fingerprint, "构建期间状态变化"
    eng = [r for r in rows if r["en"] is not None]
    assert len(eng) == 16805 and len(rows) == 16841
    assert all(r["state"] in ("改译", "保留", "存疑") for r in eng)
    assert all(r["text"].strip() or r["text"] == r["zh"] == r["en"] for r in rows)
    deferred = [r for r in eng if r["state"] == "存疑"]
    out = W / "release" / ("v1-rc-" + fingerprint[:10])
    out.mkdir(parents=True, exist_ok=True)
    path = "UoC2_ZH_Proofread/localization/chi/strings.yml"
    archive = out / "UoC2_ZH_Proofread-v1-rc.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(path, data)
    with zipfile.ZipFile(archive) as z:
        assert z.namelist() == [path] and z.testzip() is None
        check(z.read(path), expected)
    backlog = out / "后续版本待校对.csv"
    with backlog.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["序号","模块","键路径","英文","原版中文","首版暂定译文","采用来源","存疑依据","复核依据","批次"])
        for r in deferred:
            writer.writerow([r["n"], r["module"], r["k"], r["en"], r["zh"], r["text"],
                             "沿用原译" if r["text"] == r["zh"] else "采用修订",
                             r["note"], r.get("review_note",""), r["batch"]])
    with backlog.open(encoding="utf-8-sig", newline="") as f:
        assert [(int(r["序号"]),r["首版暂定译文"]) for r in csv.DictReader(f)] == [
            (r["n"],r["text"]) for r in deferred]
    info = dict(build=25892462, entries=len(rows), english=len(eng),
                changed=sum(r["text"] != r["zh"] for r in eng),
                deferred=len(deferred), status_sha256=fingerprint, zip_sha256=sha(archive),
                yaml_sha256=hashlib.sha256(data).hexdigest(), game_tested=False)
    (out / "manifest.json").write_text(json.dumps(info,indent=2),encoding="utf8")
    print(out,info)


if __name__ == "__main__":
    build()
