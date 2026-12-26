"""Build a single D1 + D2 candidate from pinned resources. No installed package access."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

HERE = Path(__file__).resolve().parent
A4 = HERE.parent / "d2/a4"
RELEASE = HERE.parents[2] / "release"
BASE = RELEASE.parents[2] / "uoc2-zh-repo/UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
D1 = RELEASE / "enhanced-v1.0.0"
VERSION = "v1.1.0-rc.1"
TAG = "enhanced-" + VERSION
ROOT = "UoC2-ZH-Enhanced"
FOLDER = RELEASE / TAG
ZIP = ROOT + "-" + VERSION + ".zip"
BASE_MEMBER = "UoC2_ZH_Proofread/localization/chi/strings.yml"
FONT_DIR = "assets/fonts/"
D1_MANIFEST = "d543986d8aee5b564755bb8a2086d5b7e82f2dd17b53addb103f26a8e4ad42fe"
A4_REPORT = "eb76ef3ce05b50f6c495fb0956d4dca7bc6fbbe5ec4b3d44d575ed6acb47a7ea"
A4_LIVE = "5aecb0bb99f2e8ccd462f1754319f9b5facc644d060db6b42a5d9ae957200388"
ARCHIVE_SHA = "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90"
REPLAY_SHA = "27e8823d4d833da714803fbda2887b336a589fba140bfc10583c7313f8c5f796"
DOCS = "../../reports/dynamic-font-feasibility/"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def pinned(path, expected):
    data = path.read_bytes()
    check(digest(data) == expected, "Fingerprint mismatch: " + path.name)
    return data


def sources(base):
    d1 = json.loads(pinned(D1 / "manifest.json", D1_MANIFEST))
    a4 = json.loads(pinned(A4 / "a4.json", A4_REPORT))
    pinned(A4 / "live-test.md", A4_LIVE)
    info = a4["isolation"]
    bm = json.loads(base.with_name("manifest.json").read_bytes())
    check(bm["version"] == d1["base_version"] == info["base_version"] == "v1.5.3"
          and bm["channel"] == d1["channel"] == "stable" and bm["game_tested"]
          and bm["build"] == d1["build"] == info["build"] == 25892462
          and bm["archive"] == d1["base_archive"] == base.name
          and bm["zip_sha256"] == d1["base_zip_sha256"] == info["base_zip_sha256"]
          and bm["yaml_sha256"] == d1["base_yaml_sha256"]
          and d1["zip_sha256"] == info["d1_zip_sha256"]
          and d1["version"] == info["d1_version"] == "v1.0.0"
          and d1["live_game_tested"] and d1["package"] == ROOT, "Unexpected pairing")
    with ZipFile(BytesIO(pinned(base, bm["zip_sha256"]))) as z:
        check(z.namelist() == [BASE_MEMBER] and digest(z.read(BASE_MEMBER)) == bm["yaml_sha256"],
              "Unexpected dictionary")
    with ZipFile(BytesIO(pinned(D1 / d1["archive"], d1["zip_sha256"]))) as z:
        check(sorted(z.namelist()) == sorted(ROOT + "/" + k for k in d1["files_sha256"]),
              "D1 file list changed")
        files = {k: z.read(ROOT + "/" + k) for k in d1["files_sha256"]}
    check(hashes(files) == d1["files_sha256"], "D1 payload changed")
    files["README.txt"] = (HERE / "package.txt").read_text(encoding="utf8").replace("\n", "\r\n").encode()
    extra = info["added_sha256"]
    check(len(extra) == 6 and not files.keys() & extra.keys(), "D2 must add six new resources")
    for name, h in extra.items():
        if not name.startswith(FONT_DIR):
            files[name] = pinned(A4 / Path(name).name, h)
    return d1, files, {k: h for k, h in extra.items() if k.startswith(FONT_DIR)}


def hashes(files):
    return {name: digest(files[name]) for name in sorted(files)}


def regenerate(base, wheel=None, reference_dir=None):
    """Rebuild from original fonts, optionally using SHA-verified Alpha 3 references."""
    sys.path.insert(0, str(A4))
    import a4_run as run
    one = run.one
    wheel = wheel or one.WHEEL
    one.corpus.pinned(wheel, one.WHEEL_SHA)
    for path, h in one.INPUTS.items():
        one.corpus.pinned(one.GAME / "_packages/base" / path, h)
    one.d1.load_fonttools(wheel)
    _, rows, extra, _ = one.samples(base)
    titles = run.a4_titles.titles(one.corpus.load_dictionary(base))
    with (one.d1.paint.scratch_space() as work,
          one.roster.isolated_runtime(work, one.roster.historical()),
          one.d1.paint.runtime() as rt):
        inputs = run.a4_baseline.reference_files(rt, work, rows, extra, reference_dir, wheel=wheel)
        fonts, _, _ = run.current.build(rt, inputs, rows, extra, titles)
    return {FONT_DIR + run.a4_mount.filename(k): b for k, b in fonts.items()}


def archive(files):
    out = BytesIO()
    with ZipFile(out, "w") as z:
        for name in sorted(files):
            info = ZipInfo(ROOT + "/" + name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name], compress_type=ZIP_DEFLATED, compresslevel=9)
    data = out.getvalue()
    check(len(data) < 100 * 1024**2, "Oversized candidate archive")
    return data


def manifest(d1, contents, data):
    base_keys = ("base_version", "base_tag", "base_archive", "base_zip_sha256", "base_yaml_sha256")
    return dict(version=VERSION, channel="candidate", tag=TAG, components=["D1", "D2"],
                build=25892462, language="chi", package=ROOT, archive=ZIP,
                zip_sha256=digest(data), zip_bytes=len(data), files_sha256=contents,
                **{k: d1[k] for k in base_keys},
                sources={
                    "D1": dict(version=d1["version"], tag=d1["tag"], zip_sha256=d1["zip_sha256"],
                               manifest="../enhanced-v1.0.0/manifest.json", manifest_sha256=D1_MANIFEST),
                    "D2": dict(version="D2 Alpha 4", report=DOCS+"d2/a4/a4.json", report_sha256=A4_REPORT,
                               live_report=DOCS+"d2/a4/live-test.md", live_report_sha256=A4_LIVE)},
                automatic_language_isolation=False, live_game_tested=False,
                source_resources_game_tested=True, reference_ui_scale=150,
                test_scope="D1 正式版和 D2 Alpha 4 的实测资源原样合包。候选 ZIP 通过离线联装及整体撤回验证，尚待实机单装、联装和整体撤回对照。",
                report=DOCS+"rc11/acceptance.json", report_sha256=REPLAY_SHA,
                evidence=DOCS+"rc11/README.md")


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def build(base, fonts=None, wheel=None, reference_dir=None):
    d1, files, expected = sources(base)
    added = ({k: pinned(fonts / Path(k).name, h) for k, h in expected.items()} if fonts
             else regenerate(base, wheel, reference_dir))
    check(len(expected) == 4 and hashes(added) == expected, "Different D2 fonts")
    files.update(added)
    data = archive(files)
    check(digest(data) == ARCHIVE_SHA, "Archive differs from the tested build. Check the zlib version.")
    return data, manifest(d1, hashes(files), data)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=BASE)
    cli.add_argument("--wheel", type=Path)
    cache = cli.add_mutually_exclusive_group()
    cache.add_argument("--fonts", type=Path, help="Directory containing verified Alpha 4 fonts")
    cache.add_argument("--reference-dir", type=Path, help="Directory containing verified Alpha 3 fonts")
    cli.add_argument("--create", action="store_true", help="First build only. Never overwrite an archive.")
    args = cli.parse_args()
    data, meta = build(args.base.resolve(), args.fonts, args.wheel, args.reference_dir)
    if args.create:
        FOLDER.mkdir()
        with (FOLDER / ZIP).open("xb") as f:
            f.write(data)
        with (FOLDER / "manifest.json").open("xb") as f:
            f.write(encoded(meta))
    check(data == (FOLDER / ZIP).read_bytes() and encoded(meta) == (FOLDER / "manifest.json").read_bytes(),
          "Candidate ZIP or manifest not reproducible")
    print(ZIP, len(data), meta["zip_sha256"])
