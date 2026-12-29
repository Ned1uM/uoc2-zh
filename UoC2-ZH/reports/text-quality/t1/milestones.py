"""Cross-check the unlock wording against scenario data and a bounded campaign-state transition."""
import argparse
from pathlib import Path
import sys
from types import FunctionType, SimpleNamespace as NS
sys.path.insert(0,str(Path(__file__).resolve().parent))
from events import P, HERE, ZH, CODES, WORK, PINS, load, pick, require, read, yaml, sha, outputs, js
from baseline import sheet

PREFIX = "id_super_tooltip_milestone_"
TARGET = HERE / "milestones"


class EndOfCheck(Exception):
    pass


def stop(*args):
    raise EndOfCheck


def simulate(test, doc, ident, item, original, success, already=False, separate=False):
    # End the call before any state persistence, UI, or Steam module access.
    current = NS(outcome_status=success, objectives={
        i:NS(description=label, captured=cap) for i,(label,cap) in enumerate(original)})
    state = NS(scenario=item["scenario_name"],completed=False)
    model = NS(is_standalone=lambda:separate, _current_game=current, in_state=state,
               _save_current_game=stop, get_saved_games=stop, milestones=[ident] if already else [],
               campaign_doc=NS(milestones={ident:NS(**item)}), campaign_id=doc)
    try:
        test(model)
    except EndOfCheck:
        pass
    return len(model.milestones) - int(already)


def isolate_goals(ident, item, original, test, end, extra_goal):
    # A pre-resolved outcome model only. Do not evaluate individual objective deadlines.
    goals={o["id"]:o for o in original}
    require(extra_goal in goals, ident)
    results=[]
    for all_primary in (False,True):
        for captured in (False, True):
            live={i:NS(primary=o["primary"],description=o.get("description"),
                       captured=(captured if i==extra_goal else all_primary and o["primary"]),
                       set_state_end_game=lambda:None)
                  for i,o in goals.items()}
            game=NS(objectives=live, turn_seq=["viewer"], outcome_status=None,
                    get_primary_objectives=lambda _: [o for o in live.values() if o.primary],
                    _end_this_game_standard=stop)
            try:
                end(game,False)
            except EndOfCheck:
                pass
            else:
                raise ValueError("missing state barrier")
            matched = simulate(test,None,ident,item,
                               [(o.description,o.captured) for o in live.values()], game.outcome_status)
            require(bool(matched)==(all_primary and (captured or not goals[extra_goal]["primary"])),ident)
            results.append(dict(other_primaries=all_primary,named_target=captured,
                                outcome=game.outcome_status,unlocked=bool(matched)))
    return dict(named_id=extra_goal,primary=goals[extra_goal]["primary"],
                primary_ids=[i for i,o in goals.items() if o["primary"]],cases=results)


def verify():
    def mock(name, glb, loc, fields, level):
        require((name,fields,level)==("uoc2.globals",("app",),0),"unexpected external access")
        return NS(app=NS(steam_api=None))
    load()
    func = FunctionType(pick("state/campaign/campaign","Campaign.game_finished"),
                        {"__builtins__":dict(any=any,__import__=mock)})
    require(sha(WORK)==PINS[WORK],"work drift")
    tr = yaml.load(WORK.read_bytes(),Loader=yaml.CSafeLoader)
    entries = [r for r in read(ZH/"translation_status.json")["entries"] if r["k"].startswith(PREFIX)]
    ids = {x["k"]:x["n"] for x in entries}
    require(len(ids)==300,"milestone scope")
    ledger, covered, pins = [], set(), {}
    contrasts = {}
    end = FunctionType(pick("state/game/game","Game.end_this_game"),
                       {"__builtins__":dict(all=all,list=list)})
    def data(p):
        pins[p.relative_to(P).as_posix()] = sha(p)
        return yaml.load(p.read_bytes(),Loader=yaml.CSafeLoader)
    for doc in sorted(P.glob("*/data/campaigns/*.usc/main.yml")):
        for ident, item in data(doc).get("milestones",{}).items():
            name = doc.parent.stem
            base = doc.parent / "scenarios" / item["scenario_name"]
            scene = data(base/"locale.yml")["scenario_name"]
            label = PREFIX + name + "_" + ident
            detail = label + "_details"
            covered.add(ids[label])
            if detail in ids:
                covered.add(ids[detail])
            cond, exclude = item["objective"], item["do_not_take"]
            matches = [o for o in data(base/"objectives.yml") if o.get("description")==cond] if cond else []
            if ids[label] in (8902,8956,9088):
                goal = {8902:2,8956:1,9088:6}[ids[label]]
                contrasts[str(ids[label])] = isolate_goals(ident,item,data(base/"objectives.yml"),func,end,goal)
            obj = [str(tr.get(o["name_brief"],o["name_brief"])) for o in matches]
            model = [o["model"]["type"] for o in matches]
            outcomes = []
            for captured in (False,True):
                # Supply a synthetic result flag. Do not simulate turns, score, or victory conditions.
                observations = [("different",not captured)]
                if cond:
                    observations.append((cond,captured))
                expected = int(not cond or captured != bool(exclude))
                got = simulate(func,name,ident,item,observations,True)
                require(got==expected and simulate(func,name,ident,item,observations,False)==0
                        and simulate(func,name,ident,item,observations,True,already=True)==0
                        and simulate(func,name,ident,item,observations,True,separate=True)==0, ident)
                outcomes.append(got)
            ledger.append(dict(n=ids[label], details=ids.get(detail,""), campaign=name,
                source=doc.relative_to(P).as_posix(), scene=item["scenario_name"], name=tr[scene],
                prompt=tr[label].rstrip(), objective=cond or "", exclude=bool(exclude),
                ids=",".join(str(o["id"]) for o in matches), goal=" / ".join(obj), models=" / ".join(model),
                ok_without=outcomes[0], ok_with=outcomes[1]))
    require(len(ledger)==152 and covered==set(range(8889,9188)), "unmapped milestone")
    require(ids[PREFIX+"first_time"]==9188,"first-time flag")
    return {"triggers.csv":sheet(sorted(ledger,key=lambda x:x["n"])),
            "evidence.json":js(dict(pins=pins, build=25892462,working_sha256=PINS[WORK],
              scenarios=len({(r["campaign"],r["scene"]) for r in ledger}),
              entries=len(ledger), contrasts=contrasts, game_sha256=sha(P.parent/"lib/uoc2/state/game/game.pyc"),
              conditional=sum(bool(r["objective"]) for r in ledger),
              exclusions=sum(r["exclude"] for r in ledger), calls=len(ledger)*8,
              source="lib/uoc2/state/campaign/campaign.pyc:1347–1383",
              native_sha256=sha(P.parent/"lib/uoc2/state/campaign/campaign.pyc"),
              unmapped=[r["n"] for r in ledger if r["objective"] and not r["ids"]],
              saved_progress_used=False,live_game_tested=False))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    outputs(TARGET, verify(), args.record)
