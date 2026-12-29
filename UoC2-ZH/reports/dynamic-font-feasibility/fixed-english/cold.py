"""Cold-load base, released pair, trial, exact rollback and base again in isolated test directories."""
from copy import deepcopy
from pathlib import Path
import argparse
import json
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from fixed_inputs import BASE, STABLE, STUDY, WHEEL, GAME, ROLES, build, resources, sha, js, write_or_verify, require
sys.path.insert(0,str(STUDY/'rc11'))
import replay_rc as rc

def replay():
    a1=rc.a1
    engine=rc.ENGINE
    require(GAME==a1.GAME.resolve(),"D1/D2 harness expects its reference Steam location")
    original=resources()
    reference=json.loads(a1.corpus.pinned(rc.A4_REPORT,rc.A4_SHA256))
    base,enhanced,files,zip_hash=rc._archives(BASE,STABLE,reference)
    require(enhanced==original,"archive inventory")
    a1.corpus.pinned(WHEEL,reference['wheel_sha256'])
    for path,digest in a1.INPUTS.items():
        a1.corpus.pinned(GAME/'_packages/base'/path,digest)
    a1.d1.load_fonttools(WHEEL)
    trial=build(enhanced)
    changed={name:sha(trial[name]) for name in ROLES.values()}
    expect=reference['isolation']['states']
    states={}
    with engine._scratch() as mount:
        loader=engine._runtime(GAME,mount)
        require(loader.iso.policy_check([n for n in enhanced if n.startswith(('config/','assets/'))]),"override policy")
        (mount/'mods').mkdir()
        user=mount/'user'
        active=user/engine.ENHANCED
        engine._write(user/engine.BASE,base)
        dictionary=base[engine.STRINGS]
        base_only={engine.BASE+'/'+engine.STRINGS:sha(dictionary)}
        def tree(data):
            return base_only | {engine.ENHANCED+'/'+n:sha(v)for n,v in data.items()}
        def park(dirname):
            dest=mount/dirname
            require(not dest.exists() and active.resolve()==active and dest.resolve()==dest
                    and mount.resolve()==mount and dest.parent==mount and active.is_relative_to(mount),
                    "unexpected isolation path")
            active.rename(dest)
            return dest
        with engine._ttf(loader.p) as ttf:
            states['base'],_,raw,bounds=engine._state(loader,ttf,mount,{},base_only,None,None)
            rc._check(states['base'],expect['base'],'base')
            def load(name,blobs):
                res,paths,sheets,_=engine._state(loader,ttf,mount,engine.D1|rc.a4_mount.D2,tree(blobs),raw,bounds)
                states[name]=res
                expected=deepcopy(expect['d1_d2'])
                for entry in expected['opened'].values():
                    member=entry['path'].removeprefix(engine.ENHANCED+'/')
                    if member in changed:
                        entry['sha256']=sha(blobs[member])
                rc._check(res,expected,name)
                return paths,sheets
            engine._write(active,enhanced)
            load('released',enhanced)
            parked=park('released')
            engine._write(active,trial)
            paths,sheets=load('trial',trial)
            changed_roles={k for k,v in states['trial']['opened'].items() if v!=states['released']['opened'][k]}
            require(changed_roles=={'objective.bonus_name_font','objective.title_font','score.objective_font',
                                    'score.title_font'},str(changed_roles))
            print("Isolated styles verified. Replaying D1, D2 and headers.",flush=True)
            with (a1.d1.paint.scratch_space() as work,
                  a1.roster.isolated_runtime(work,a1.roster.historical()),a1.d1.paint.runtime() as rt):
                # The old A4 fixture deliberately renders the full English-prefixed Tallinn line.
                # Only its clearance to 20/20 may change. Lock both sides before the replay.
                expected=deepcopy(reference)
                gaps={'100':[4,36],'150':[12,61],'200':[6,71]}
                for scale,(old,new) in gaps.items():
                    score=expected['geometry']['scales'][scale]['score']
                    require(score['nordland_gap']==old,"unexpected released Tallinn gap")
                    score['nordland_gap']=new
                scales=rc._replay(rt,work,BASE,paths,sheets['unit'],dictionary,expected)
            gone=park('removed-trial')
            require({f.relative_to(gone).as_posix():sha(f.read_bytes())for f in gone.rglob('*')if f.is_file()}
                    ==files|changed,"trial bytes changed during replay")
            require(parked.resolve()==parked and not active.exists(),"isolated restore path changed")
            parked.rename(active)
            load('restored_pair',enhanced)
            require(states['restored_pair']==states['released'],"trial rollback")
            park('removed-pair')
            states['restored_base'],*_=engine._state(loader,ttf,mount,{},base_only,raw,bounds)
            require(states['restored_base']==states['base'],"whole rollback")
        engine._check_inputs(loader.iso,loader.guard)
    require(resources()==enhanced and sha(STABLE.read_bytes())==zip_hash,"archive changed")
    return dict(build=25892462,installed=False,live_game_tested=False,history_reference=rc.A4_SHA256,
                scales=scales,tallinn_gaps_stable_trial=gaps,changed_roles=sorted(changed_roles),states=states,
                original_members=files,trial_overrides=changed,trial_withdrawn=True,full_withdrawal=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    args=parser.parse_args()
    write_or_verify({"mount.json":js(replay())},args.record)
