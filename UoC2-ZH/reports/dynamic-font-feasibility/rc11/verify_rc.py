"""Check the release files, then load the actual pair in a private package tree."""
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import build_rc as rc
from build_rc import check, digest

EVIDENCE = rc.HERE / "acceptance.json"


def members(blob, expected):
    names = [rc.ROOT + "/" + k for k in sorted(expected)]
    with ZipFile(BytesIO(blob)) as z:
        check(not z.comment and z.namelist() == names, "Duplicate, missing, reordered or unexpected member")
        for e, name in zip(z.infolist(), sorted(expected)):
            check(e.compress_type == ZIP_DEFLATED and e.create_system == 3
                  and e.external_attr == 0o100644 << 16 and not (e.extra or e.comment or e.flag_bits)
                  and e.date_time == (1980, 1, 1, 0, 0, 0), "Unexpected ZIP metadata: " + name)
            check(digest(z.read(e)) == expected[name], "Unexpected bytes: " + name)


def audit(base):
    d1, static, fonts = rc.sources(base)
    payload = rc.hashes(static) | fonts
    check(len(payload) == 10 and len(fonts) == 4 and len(static) == 6, "Wrong payload size")
    data = rc.pinned(rc.FOLDER / rc.ZIP, rc.ARCHIVE_SHA)
    members(data, payload)
    meta = rc.manifest(d1, dict(sorted(payload.items())), data)
    check(rc.encoded(meta) == (rc.FOLDER / "manifest.json").read_bytes(), "Manifest mismatch")
    return meta


def verify(base, wheel):
    meta = audit(base)
    print("Verified ZIP, metadata, D1, D2, license, instructions and paired dictionary.", flush=True)
    import replay_rc
    replay = replay_rc.verify(base, rc.FOLDER / rc.ZIP, wheel or replay_rc.a1.WHEEL)
    check(replay["candidate_zip_sha256"] == meta["zip_sha256"]
          and replay["base_zip_sha256"] == meta["base_zip_sha256"]
          and replay["a4_report_sha256"] == rc.A4_REPORT and replay["withdrawn"]
          and not replay["live_game_tested"], "Wrong archive replayed")
    check(meta == audit(base), "Inputs changed")
    return rc.encoded(dict(version=rc.VERSION, components=meta["components"],
                           zip_bytes=meta["zip_bytes"], compression="DEFLATE",
                           files_sha256=meta["files_sha256"], **replay))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base", type=Path, default=rc.BASE)
    cli.add_argument("--wheel", type=Path)
    cli.add_argument("--record", action="store_true", help="Create offline record once, never overwrite")
    args = cli.parse_args()
    result = verify(args.base.resolve(), args.wheel)
    check(digest(result) == rc.REPLAY_SHA, "Unexpected replay digest")
    if args.record:
        with EVIDENCE.open("xb") as f:
            f.write(result)
    check(EVIDENCE.read_bytes() == result, "Unexpected acceptance record")
    print("Verified actual archives and complete withdrawal.", digest(result))
