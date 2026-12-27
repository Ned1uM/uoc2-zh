"""Deterministic D3 Alpha 3 trial archive. No installation or game process."""
import argparse
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
A2 = HERE.parent / "a2"
sys.path.insert(0, str(A2))
import a2_checks as inputs
import build_rc as rc
from build_rc import check, digest, pinned
import verify_rc

VERSION, TAG = "D3 Alpha 3", "enhanced-d3-alpha3"
FOLDER = rc.RELEASE / "d3-alpha3"
ARCHIVE = FOLDER / "UoC2-ZH-Enhanced-D3-Alpha3.zip"
A2_COMMIT = "6e41270336df886ac0774ec0b98c31d17d733767"
A2_SHA = "5484545bf318a9b29030b866ea8f234a8abfede5c8651f1fa38d358ff1ca416f"
NOTES_SHA = "8ae72b4fa8e9af81b650d6bcadecae5724afb1dceb34c2633de189dc1ff78434"
FONT = inputs.MEMBER.removeprefix(rc.ROOT + "/")
CSS = inputs.CSS_PATH.removeprefix(rc.ROOT + "/")
README = "README.txt"
DOCS = rc.DOCS + "d3/"
ZIP_SHA = "eadb969eec15dbc59365dc36dcaa8a3d5948856c0db3a03c26d3da24639b829e"


def references():
    trial = json.loads(pinned(A2 / "a2.json", A2_SHA))
    regression = json.loads(pinned(A2 / "regression.json", trial["artifacts_sha256"]["regression.json"]))
    check(trial["prototype"] == "D3 Alpha 2" and not trial["live_game_tested"]
          and trial["raster"]["targets"] == 35 and trial["raster"]["bonus"]["name_states"] == 5130
          and trial["raster"]["bonus"]["extra_padded"] == 48 and regression["withdrawn"]
          and regression["d3_withdrawn"] and regression["stable_zip_sha256"] == rc.ARCHIVE_SHA
          and regression["changed_files_sha256"] == {FONT: trial["font"]["derived_sha256"],
                                                     CSS: trial["css"]["css_sha256"]},
          "Inconsistent Alpha 2 evidence")
    return trial, regression


def instructions():
    return pinned(HERE / "package.txt", NOTES_SHA).decode("utf8").replace("\n", "\r\n").encode()


def payload(meta, trial):
    expected = dict(meta["files_sha256"])
    check(len(expected) == 10 and CSS not in expected and expected[FONT] == trial["font"]["source_sha256"],
          "Wrong stable payload")
    expected.update({README: digest(instructions()), FONT: trial["font"]["derived_sha256"],
                     CSS: trial["css"]["css_sha256"]})
    check(sum(expected[k] == v for k, v in meta["files_sha256"].items()) == 8,
          "Expected exactly two replacements and a single new CSS")
    return dict(sorted(expected.items()))


def read_archive(data, expected):
    # Validate the complete list, order and metadata before using member names.
    verify_rc.members(data, expected)
    with ZipFile(BytesIO(data)) as z:
        members = {k: z.read(rc.ROOT + "/" + k) for k in expected}
    check(rc.hashes(members) == expected and members[README] == instructions(), "Bad trial payload")
    inputs.check_rule(members[CSS])
    return members


def build(base, game, wheel):
    meta, _, stock = inputs.inputs(game, base, wheel)
    trial, regression = references()
    check(meta["files_sha256"] == regression["stable_files_sha256"], "Wrong v1.1.0 source")
    import a2_font
    widths = {name: plan["source_width_150"] for name, plan in trial["designs"].items()}
    font, designs = a2_font.build(stock, widths)
    check(designs == trial["designs"] and digest(font) == trial["font"]["derived_sha256"],
          "The rebuilt shared face differs from Alpha 2")
    with ZipFile(inputs.STABLE) as z:
        files = {k: z.read(rc.ROOT + "/" + k) for k in meta["files_sha256"]}
    check(rc.hashes(files) == meta["files_sha256"], "Wrong stable members")
    files.update({FONT: font, CSS: pinned(A2 / "hq_sheet_chi.css", trial["css"]["css_sha256"]),
                  README: instructions()})
    expected = payload(meta, trial)
    check(rc.hashes(files) == expected, "Extra or missing component")
    data = rc.archive(files)
    read_archive(data, expected)
    return data, files


def write_once(path, data):
    check(path.resolve() == path, "Unexpected evidence path")
    with path.open("xb") as stream:
        stream.write(data)


def audit(base):
    meta = inputs.verify_stable.audit(base)
    trial, regression = references()
    check(meta["files_sha256"] == regression["stable_files_sha256"], "Baseline drift")
    data = pinned(ARCHIVE, ZIP_SHA)
    files = read_archive(data, payload(meta, trial))
    for name in (README, "OFL.txt"):
        check(files[name] == (FOLDER / name).read_bytes(), "Trial text copy mismatch")
    return meta, files


def rebuild(base, game, wheel, create=False):
    data, files = build(base, game, wheel)
    check(digest(data) == ZIP_SHA, "Unexpected ZIP. Check the compression engine and input hashes.")
    if create:
        check(FOLDER.resolve() == FOLDER and FOLDER.parent == rc.RELEASE, "Unexpected release directory")
        FOLDER.mkdir()
        for name in (README, "OFL.txt"):
            write_once(FOLDER / name, files[name])
        write_once(ARCHIVE, data)
    check(ARCHIVE.read_bytes() == data, "Rebuilt ZIP differs")
    audit(base)
    print(ARCHIVE.name, len(data), digest(data))


def cli(description):
    p = argparse.ArgumentParser(description=description)
    for flag, default in (("game", inputs.GAME), ("base", inputs.BASE), ("wheel", inputs.WHEEL)):
        p.add_argument("--" + flag, type=Path, default=default)
    return p


if __name__ == "__main__":
    parser = cli(__doc__)
    parser.add_argument("--create", action="store_true", help="Create the trial folder once. Never install.")
    args = parser.parse_args()
    rebuild(args.base.resolve(), args.game.resolve(), args.wheel.resolve(), args.create)
