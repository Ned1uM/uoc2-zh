"""Tutorial data and controlled movement, HQ and supply examples. No saves or application UI."""
import argparse
import ast
from pathlib import Path
import re
import sys
from types import SimpleNamespace as NS, FunctionType

sys.path.insert(0,str(Path(__file__).resolve().parent))
import events
from events import HERE, ZH, P, WORK, PINS, sha, require, read, js, outputs, yaml, pick, call

MORE = {
    "state/entities/hq": "f1953576281ac6003341450793c8c47e5bbbe144915572c2d4182bb9df5940ef",
    "state/entities/unit": "b821468cfa15fe666a2179ac9d834d28b0f2e139ef7172b3cfdaf687bc8eb8fa",
    "state/game/actions/move": "573218e96875e8c158746904dc2e5ea9bcd19305b5ac624e3a164a58e2f97648",
    "state/game/actions/data_changes/ownership_changes": "c4d4935586ab71789f6f44ff04486fc303f664c564b2c88189a785a732b5dcc5",
    "state/game/actions/supply_hubs": "9b1a5c59ea1584d5f13882eb6006eeca589b5590a547d31d012564a237ec42af",
    "state/game/actions/hq_action": "b533fd7b15d0a83ac66ee0fee0233c0bde7cc2e5ed68fcf7947a14613347d9da"
}


def audit_scenarios():
    episodes, sources = {}, {}
    for n in (5,6,7,8,91,92):
        folder=P/f"base/data/scenarios/tutorial_{n}.usc/scenarios/tutorial_{n}"
        def file(name):
            path=folder/(name+".yml")
            sources[path.relative_to(P).as_posix()] = sha(path)
            return yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader)
        episodes[n] = dict(main=file("main"), objectives=file("objectives"),
                           hqs={r["id"]:r for r in file("hqs")},
                           units={r["id"]:r for r in file("units")})
    rows = {r["n"]:r for r in read(ZH/"translation_status.json")["entries"]}
    master = yaml.load(WORK.read_bytes(),Loader=yaml.CSafeLoader)
    text = lambda n:master[rows[n]["k"]]
    # Read the two existing link tables as literals. The original tool also writes a report.
    script = ZH/"tools/check_tutorial.py"
    refs = {s.targets[0].id:ast.literal_eval(s.value) for s in ast.parse(script.read_bytes()).body
            if isinstance(s,ast.Assign) and isinstance(s.targets[0],ast.Name)
            and s.targets[0].id in ("links","widgets")}
    require(len(refs["links"]) == len(refs["widgets"]) == 25, "reference count")
    for n, target in (refs["links"]|refs["widgets"]).items():
        require(text(target) in text(n), f"lost caption {n}")
        if n in refs["links"]:
            chapter = int(re.search("tutorial_([0-9]+)",rows[n]["k"])[1])
            require(rows[target]["k"] in [o["name_brief"] for o in episodes[chapter]["objectives"]],
                    f"wrong scenario {n}")
    checks = []
    for n, episode in episodes.items():
        checks.append(dict(tutorial=n,turns=episode["main"]["base_num_turns"],
                           objectives=[(master.get(t["name_brief"]),t["primary"]) for t in episode["objectives"]],
                           units=[(k,master.get(t.get("name_brief")),t["act_st"],t["sup_st"],t["xp"])
                                  for k,t in episode["units"].items()]))
    require(checks[0]["turns"]==5 and [o[1] for o in checks[0]["objectives"]]==[True,False,False], "9357/9373")
    hq = episodes[7]["hqs"][1]
    costs = {s["action"]:s["cost"] for b in hq["branches"].values() for s in b}
    require(hq["max_cp"] == 8 and costs["supply_emergency"] == 3 and costs["deploy"] == 0
            and hq["branch_levels"]["force_pool"]["level"]==2 and hq["force_pool"][0]["quantity"]==4,
            "HQ tutorial")
    require(episodes[6]["units"][2]["xp"] == 100 and episodes[6]["units"][2]["sup_st"] == 6,"9432")
    require(episodes[92]["objectives"][0]["reward"]["type"] == "supply", "9671")
    return dict(files=sources, chapter_data=checks, existing_references=refs,
                hq_max_cp=hq["max_cp"], actions=costs, extra_step_cost=costs["deploy"])


def examples():
    class Move:
        undo=call("state/game/actions/move","Move.undo_possible")
    class Changes:
        undo_possible=call("state/game/actions/data_changes/ownership_changes","OwnershipChanges.undo_possible")
    undo=[]
    for name in ("clear","marker","explore","intel","objective","hq"):
        move=Move()
        move._intel_markers_by_prisoners=name=="intel"
        move.objective_changes=NS(undo_possible=lambda:name!="objective")
        move.hq_changes=NS(has_changes=lambda:name=="hq")
        own = move.ownership_changes=Changes()
        own.fow_changes=[NS(intel_positions_uvs=NS(added=False,removed=False), marker_uvs=NS(added=name=="marker",removed=False),
                            fow=[(2,1)] if name=="explore" else [])]
        own._game=NS(is_uv_positionable=lambda _:True)
        allowed=move.undo(0)
        require(allowed==(name=="clear"),name)
        undo.append(dict(condition=name,allowed=allowed))
    delay=call("state/gamelike/gamelike","Gamelike.hub_reorg_basic_delay")
    delays=[]
    for supplied in (True,False):
        state=NS(get_supply_hub_at=lambda uv:NS(in_supply=supplied))
        turns=delay(state,(1,1),0,False)
        require(turns==(1 if supplied else 2),"truck delay")
        delays.append(dict(in_supply=supplied,turns=turns))
    move_hq = call("state/entities/hq","HQState.move")
    hq = NS(cp=8, moved=False, _gamelike=NS(move_hq=lambda hq,uv:None))
    move_hq(hq,(1,1),[])
    require(hq.moved and hq.cp==0, "HQ cp")
    gain = call("state/entities/hq","HQState.add_xp",divmod=divmod)
    upgrades = []
    for start in (97,98,99):
        hq=NS(uv=(1,1), xp=start, xp_target=100, create_hq_upgrade_data=lambda:"offer")
        outcome=gain(hq,1)
        require((outcome=="offer")== (start>=99),"upgrade threshold")
        upgrades.append(dict(xp_before=start,delta=1,assumed_target=100,offer=outcome))
    level, = [x for x in events.CODES["state/entities/unit"]
              if x.co_qualname=="UnitState.<lambda>" and x.co_firstlineno==131]
    exp = FunctionType(level,{"__builtins__":{}})
    profile = [[x,exp(NS(xp=x))] for x in (0,99,100,199,200,299,300,399)]
    require([v for x,v in profile]==[0,0,1,1,2,2,3,3], "XP levels")
    return dict(undo=undo,trucks=delays,hq_move_cp=[8,0],hq_upgrade_events=upgrades,experience=profile)


def run():
    require(sha(WORK)==PINS[WORK],"working dictionary")
    events.FILES.update(MORE)
    events.load()
    return dict(build=25892462, dictionary=sha(WORK), engine=events.FILES, live_game_tested=False,
                data=audit_scenarios(), examples=examples())


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    args=p.parse_args()
    outputs(HERE,{"lessons.json":js(run())},args.record)
