"""Recheck names, opening CP and the starting hexes used by the UI 150% checklist."""
from ast import literal_eval
from functools import lru_cache
from zipfile import ZipFile

import trial
import d3_a2
import d3_roster
from trial import check, digest

REPORT = trial.HERE / "routes.json"
CASES = {
    "leningrad_novgorod": ("2B", "LF", "VF"),
    "balaton": ("1JA", "1AB", "3Uk", "6SS"),
    "tallinn_cesis": ("1B", "2B", "3B"),
    "seydlitz": ("9", "LIX"),
    "kasserine": ("DAK",),
    "tikhvin_offensive": ("NW",),
    "demyansk_offensive": ("NW",),
}
MENU = ("id_new_scenario", "id_subgroup_campaign_scenario", "id_subgroup_standalone_scenario",
        "id_subgroup_test_play", "id_campaign_name_c_berlin_p_dlc9", "id_campaign_name_c_moscow_p_dlc3",
        "id_campaign_name_c_fox_p_dlc7", "id_ignore_system_ui_scaling", "id_ui_scaling",
        "id_opponent_computer", "id_opponent_hotseat", "id_track_objectives", "id_track_score")


def cell(path, uv):
    """Build 25892462 stores the world grids as uncompressed one-byte C-order values."""
    with ZipFile(path) as z:
        raw = z.read(path.stem + ".npy")
    check(raw[:8] == b"\x93NUMPY\x01\x00", "Expected an NPY version 1 file")
    start = 10 + int.from_bytes(raw[8:10], "little")
    schema = literal_eval(raw[10:start].decode("ascii"))
    cols, rows = schema["shape"]
    u, v = uv
    check(schema["descr"] == {"own": "|u1", "playable": "|b1"}[path.stem]
          and not schema["fortran_order"] and len(raw)-start == cols*rows
          and 0 <= u < cols and 0 <= v < rows, "Unexpected scenario grid or position")
    return raw[start + u*rows + v]


def verify(game, base):
    words = d3_roster.load_dictionary(base)
    roster, _ = d3_roster.collect(game, base)
    root = game / "_packages"
    sources, results = {}, {}

    @lru_cache(None)
    def table(file):
        sources[file] = digest((root / file).read_bytes())
        return d3_roster.yaml_file(root / file, {})

    for scenario, buttons in CASES.items():
        samples = [r for r in roster if r["kind"] == "scenario" and r["scenario"] == scenario]
        out = {}
        for button in buttons:
            row, = [r for r in samples if r["super_brief"] == button]
            player = table(row["document"] + "/main.yml")["player_faction"]
            opponent = row["faction"] != player
            check(opponent == (button == "6SS"), "Check the active side for " + button)
            file, key = row["source"].split("#")
            entry, = [e for e in table(file) if str(e["id"]) == key]
            pos = entry.get("uv")
            check((pos is None) == (button == "DAK"), "Unexpected starting status")
            cells = {}
            if pos is not None:
                for grid in ("own", "playable"):
                    path = (root / file).with_name(grid + ".npz")
                    sources[path.relative_to(root).as_posix()] = digest(path.read_bytes())
                    cells[grid] = cell(path, pos)
                check(cells == {"own": int(opponent), "playable": 1}, "Unusable start hex")
            out[button] = {k: row[k] for k in ("name", "brief", "full", "general", "cp", "max_cp",
                                               "faction", "source", "on_map")}
            out[button].update(uv=pos, initial_grid=cells, requires_other_side=opponent)
        results[scenario] = dict(scene=row["scene"], default_faction=player, samples=out)
    return dict(build=25892462, dictionary_version="v1.5.3", live_game_tested=False,
                menu={k: words[k] for k in MENU}, scenarios=results, sources_sha256=sources)


if __name__ == "__main__":
    parser = trial.cli(__doc__)
    parser.add_argument("--record", action="store_true", help="Save the static checklist evidence once")
    args = parser.parse_args()
    data = d3_a2.encoded(verify(args.game.resolve(), args.base.resolve()))
    if args.record:
        trial.write_once(REPORT, data)
    check(data == REPORT.read_bytes(), "Scene routes or player factions changed")
    print(REPORT.name, digest(data))
