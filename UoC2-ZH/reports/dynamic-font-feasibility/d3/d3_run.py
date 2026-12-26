"""D3 Alpha 1 reproducible offline experiments. No installation or game process."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import d3_board
import d3_carriers
import d3_cp
import d3_css
import d3_metrics
import d3_mount
import d3_related
import d3_roster
import d3_selective
import d3_wrap
import d2_cases
from d3_font import Fonts

HERE = Path(__file__).resolve().parent
WHEEL = HERE.parents[4] / "g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"
RC = HERE.parents[2] / "release/enhanced-v1.1.0-rc.1/UoC2-ZH-Enhanced-v1.1.0-rc.1.zip"
FONTS = "_packages/base/assets/fonts/"
INPUTS = {
    FONTS+"NotoSerifCJKsc-Bold.otf": "2dcb7dd34444afc79fce6c2f67afe018b6bbe87af98bf0918d7316c58416157b",
    FONTS+"NotoSerifCJKsc-Regular.otf": "efa5e49879a789c1ecad8f07e1813c7f9aa6c4b951fdbb5791d85d67345632d7",
    FONTS+"NotoSansCJKsc-Bold.otf": "9cd6c106d54cec938405ae19388cb4bc685ad2ff0270d03358bf61aa67e1ccb9",
    FONTS+"NotoSansCJKsc-Regular.otf": "1652500938055a232cfbfa321de6ebaadfc5635dd9f75e369bc991d14a6512dd",
    "bin/win64/SDL2_ttf.dll": "86febaf2ca137e417808a646b5920cdd10d7093b30a2071abde40b012c923c3d",
    "bin/win64/SDL2.dll": "b37740a72a7a9706216df9f0134894bb7a850b356fd149398c67d874cbcfacb4",
}


def _evidence(rows):
    selected = [r for r in rows if r["kind"] != "catalogue"]
    if len(selected) != 2028 or len({r["name"] for r in selected}) != 288:
        raise ValueError("Unexpected HQ population")
    examples = ("id_hq_name_brief_2nd_Baltic", "id_hq_name_brief_2_dot__Baltic_Front")
    where = {}
    for key in examples:
        hit = [r for r in rows if r["name_key"] == key]
        where[key] = dict(roster_sources=sorted({r["roster_source"] for r in hit}),
                          appearances=[{k: r[k] for k in ("scene", "variant", "general", "max_cp", "super_brief")}
                                       for r in hit if r["kind"] != "catalogue"])
    return selected, where


def verify(game, base, rc, wheel):
    for name, h in INPUTS.items():
        d3_roster.pinned(game / name, h)
    css = (HERE / "hq_sheet_chi.css").read_bytes()
    if css != d3_metrics.rule(14):
        raise ValueError("Unexpected CSS experiment")
    result = dict(prototype="D3 Alpha 1", reference_scale=150, live_game_tested=False,
                  released=False, input_sha256=INPUTS, selective_mounted=False)
    rows, result["roster"] = d3_roster.collect(game, base)
    deployment, result["references"] = _evidence(rows)
    result["cold_load"] = d3_mount.verify(game, base, rc, css)
    result["css"] = d3_css.verify(game, css)
    result["family_cascade"] = d3_css.probe_families(game)
    if result["cold_load"]["added_sha256"][d3_mount.CSS] != result["css"]["css_sha256"]:
        raise ValueError("Different CSS selected in mount and cascade")
    print("Verified the real paired archives, six cold loads and the language-specific CSS.")
    result["controller"] = d3_cp.verify(game, base)
    out = {}
    with Fonts(game) as font:
        result["scales"], stats = d3_metrics.measure(game, font, deployment, css)
        result["spacing"] = d3_metrics.spacing(game, font, deployment)
        out["d3-widths.csv"] = d3_metrics.table(deployment, stats)
        result["other_views"] = d3_related.verify(game, base, font, deployment, stats)
        result["tooltip_wrap"] = d3_wrap.verify(game, base, font)
    print("Measured detail names, commanders, CP labels and separate surfaces.")
    masks = {}
    result["selective"] = d3_selective.verify(game, wheel, on_masks=lambda k, a, b: masks.update({k: (a, b)}))
    bonus = {(r["name"], r["strike"]) for r in d2_cases.cases(game, d2_cases.load_dictionary(base))
             if r["panel"] == "bonus"}
    result["carriers"] = d3_carriers.verify(game, rc, wheel, sorted({r["name"] for r in deployment}),
                                            bonus_cases=bonus)
    combined = result["carriers"]["replacement_experiment"]
    if not combined["tested"] or not combined.get("bonus_replay"):
        raise ValueError("Missing shared font experiment")
    print("Replayed all D2 bonus names and both D3 selective rules in memory.")
    # The selective font experiment is separate from the size-only CSS probe.
    for scale in d3_metrics.SCALES:
        at = result["scales"][str(scale)]
        original_px = result["css"]["scales"][str(scale)]["before"]["hq_name"]
        for name, pair in result["selective"]["sizes"][str(original_px)]["titles"].items():
            if combined["sizes"][str(original_px)]["titles"][name]["selective"] != pair["selective"]:
                raise ValueError("Different ink in the two prototype fonts: " + name)
            if (stats[scale, 20]["hq_name"][name]["width"] != pair["original"]["width"]
                    or pair["selective"]["width"] > at["width"]):
                raise ValueError("Reconsider the selective sample: " + name)
    with Fonts(game) as font:
        out["d3-comparison.png"] = d3_board.board(game, font, css, deployment, masks)
    result["artifacts_sha256"] = {k: sha256(v).hexdigest() for k, v in out.items()}
    out["d3.json"] = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2)+"\n").encode()
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--game", type=Path, default=d3_roster.DEFAULT_GAME)
    p.add_argument("--base", type=Path, default=d3_roster.DEFAULT_ARCHIVE)
    p.add_argument("--candidate", type=Path, default=RC)
    p.add_argument("--wheel", type=Path, default=WHEEL)
    p.add_argument("--record", action="store_true", help="Refresh only the three D3 research artifacts")
    args = p.parse_args()
    for name, data in verify(*(x.resolve(strict=True) for x in
                               (args.game, args.base, args.candidate, args.wheel))).items():
        target = HERE / name
        if args.record:
            target.write_bytes(data)
        if target.read_bytes() != data:
            raise ValueError("Unreproduced evidence: " + name)
        print(name, sha256(data).hexdigest())
