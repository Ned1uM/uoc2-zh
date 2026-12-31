"""Cross-check the shared Baku order and the unused Werbomont order with effective scenario data."""
from pathlib import Path
from collections import Counter
import argparse,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STATUS,read,outputs,sheet,require
from t3.panel_probe import p
from p2_panels import _entries,_load,LEVELS

sys.path.insert(0,str(D/"dispatch"))
from replay_landing import replay


def results():
    w={x["n"]:x for x in read(STATUS)["entries"]}
    records=[]
    peiper=[]
    with p.open_env() as env:
        cfg=p.panel.inputs(env)
        rules=cfg.constants
        transport=replay(env.game)["7917"]
        root=env.game/"_packages/dlc4/data/campaigns/stalingrad.usc"
        for scene,variant,folder,tables in _entries(root):
            if scene!="baku_coup":
                continue
            raw=root/"scenarios"/scene
            m=_load(raw/"main.yml")
            if variant:
                m.update(_load(folder/"main.yml",{}))
            locale=_load(folder/"locale.yml")
            require(locale["dispatch"]==w[7917]["k"],"巴库命令分支")
            aircraft=transport[variant or "base"]
            require(len(aircraft)==2 and aircraft[0]["own_phase_turns"]==aircraft[1]["own_phase_turns"],"飞机配置")
            adjustable="no_length_modification" not in m.get("flags",[])
            q=[(a,b) for a,b in tables["objectives.yml"] if b["player_faction"]=="axis"]
            for level in LEVELS:
                extra=rules.extra_turns_on_objectives.get(level,0) if adjustable else 0
                length=m["base_num_turns"]+(rules.extra_turns_on_scenario_length.get(level,0) if adjustable else 0)
                for src,row,model,turns,deadline in cfg.d2.visible_models(q,extra,length):
                    k=row["name_brief"]
                    if k not in ("id_objective_name_brief_Baku","id_objective_name_brief_Refinery"):
                        continue
                    require(deadline==turns=={"classic":4,"normal":5,"easy":6,"hard":4}[level],"巴库计分时限变化")
                    records.append(dict(dispatch=7917,variant=variant or "base",level=level,objective=k,id=row["id"],
                                        primary=row["primary"],model=model.type,base=row["model"]["turns"],extra=extra,
                                        deadline=deadline,planes=" ".join(str(a["id"]) for a in aircraft),
                                        active_own_phase=" ".join(map(str,aircraft[0]["own_phase_turns"]))))
        ardennes=env.game/"_packages/dlc10/data/campaigns/ardennes.usc"
        require(ardennes.is_dir(),"阿登关卡路径")
        for scene,variant,folder,tables in _entries(ardennes):
            if scene!="race_to_the_meuse":
                continue
            locale=_load(folder/"locale.yml")
            require(locale["dispatch"]==w[7671]["k"]!=w[7672]["k"],"韦尔博蒙命令分支")
            loc=folder/"units.yml"
            item,=[r for r in _load(loc) if r["id"]==34]
            peiper.append(dict(scene=scene,variant=variant or "base",unit=item["id"],dispatch=7671,
                unused=7672,source=loc.relative_to(env.game).as_posix(),uv=str(item["uv"]),
                act_st=item["act_st"],sup_st=item["sup_st"],supply=item["supply"]))
    require(len(records)==16 and Counter(r["deadline"] for r in records)=={4:8,5:4,6:4},"巴库两关四档双目标")
    require({r["variant"] for r in peiper}=={"base","werbomont"} and
            {(r["act_st"],r["sup_st"],r["supply"]) for r in peiper}=={(1,3,3),(3,1,3)},"派普配置分歧")
    return {"baku.csv":sheet(records),"werbomont.csv":sheet(peiper)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,results(),parser.parse_args().record)
