"""Verify v1.1.0 against the tested RC and replay the actual stable ZIP offline."""
import argparse
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "rc11"))
import build_rc as rc
import verify_rc

VERSION = "v1.1.0"
STABLE = rc.RELEASE / ("enhanced-" + VERSION)
ARCHIVE = STABLE / (rc.ROOT + "-" + VERSION + ".zip")
STABLE_MANIFEST = "e44fe4e83065b420486a01140689403130728b2cd3e3db5b3d4cdebd61d9f2ee"
SOURCE_MANIFEST = "d089e7b7103e499794a380308b0adbdcd6d6a39e2c49a923a0a8dbc6ae680456"


def audit(base):
    candidate = verify_rc.audit(base)
    rc.pinned(rc.FOLDER / "manifest.json", SOURCE_MANIFEST)
    proof = json.loads(rc.pinned(verify_rc.EVIDENCE, rc.REPLAY_SHA))
    meta = json.loads(rc.pinned(STABLE / "manifest.json", STABLE_MANIFEST))
    expected = dict(candidate, version=VERSION, tag=STABLE.name, channel="stable",
                    archive=ARCHIVE.name, source_candidate=rc.VERSION, source_candidate_tag=rc.TAG,
                    source_candidate_zip_sha256=rc.ARCHIVE_SHA, live_game_tested=True,
                    source_candidate_manifest_sha256=SOURCE_MANIFEST, release_date="2026-12-27",
                    evidence="../../reports/dynamic-font-feasibility/v110/README.md",
                    test_scope=meta["test_scope"])
    rc.check(meta == expected and meta["test_scope"] and "20/20" in meta["test_scope"]
             and (STABLE / meta["evidence"]).resolve(strict=True) == HERE / "README.md"
             and (STABLE / meta["report"]).resolve(strict=True) == verify_rc.EVIDENCE,
             "Unexpected stable manifest or evidence")
    rc.check(proof["candidate_zip_sha256"] == meta["zip_sha256"] == rc.ARCHIVE_SHA
             and proof["files_sha256"] == meta["files_sha256"]
             and proof["base_zip_sha256"] == meta["base_zip_sha256"]
             and not candidate["live_game_tested"] and not proof["live_game_tested"],
             "Frozen candidate or offline record differs")
    data = rc.pinned(ARCHIVE, rc.ARCHIVE_SHA)
    rc.check(data == (rc.FOLDER / rc.ZIP).read_bytes(), "ZIP bytes differ")
    verify_rc.members(data, meta["files_sha256"])
    with ZipFile(ARCHIVE) as z:
        for name in ("README.txt", "OFL.txt"):
            rc.check(z.read(rc.ROOT + "/" + name) == (STABLE / name).read_bytes(), "Different " + name)
    rc.check({p.name for p in STABLE.iterdir()} == {ARCHIVE.name, "manifest.json", "README.txt", "OFL.txt"},
             "Unexpected files in stable release")
    return meta


def verify(base, wheel=None):
    meta = audit(base)
    print("Identical ZIP and all ten files verified.", flush=True)
    import replay_rc
    result = replay_rc.verify(base, ARCHIVE, wheel or replay_rc.a1.WHEEL)
    reference = json.loads(verify_rc.EVIDENCE.read_bytes())
    rc.check(result == {k: v for k, v in reference.items()
                        if k not in {"version", "components", "zip_bytes", "compression", "files_sha256"}},
             "The stable replay differs from the tested candidate")
    rc.check(meta == audit(base), "File changed during verification")
    print("Stable pair and complete withdrawal verified.", meta["zip_sha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=rc.BASE)
    parser.add_argument("--wheel", type=Path)
    args = parser.parse_args()
    verify(args.base.resolve(), args.wheel)
