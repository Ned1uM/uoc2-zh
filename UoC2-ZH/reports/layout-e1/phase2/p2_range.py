"""Derive the en-route range and truck arguments from the current deployment and actual property."""
from collections import defaultdict
from types import FunctionType, SimpleNamespace as NS
import sys

from p2_shared import STUDY,probe,yaml,pinned,require
from e1_inputs import BASE


def inputs(env):
    if hasattr(env,"range_inputs"):
        return env.range_inputs
    paths=sys.path[:]
    try:
        sys.path.insert(0,str(STUDY/"d3"))
        import d3_roster
    finally:
        sys.path[:]=paths
    rows,_=d3_roster.collect(env.game,BASE)
    mod="uoc2/state/entities/hq.pyc"
    raw=pinned(env.game/"lib"/mod,d3_roster.CODE[mod])
    getter,=[c for c in probe.codes(probe.read_code(raw)) if c.co_qualname=="HQState.mp_range"]
    mp_range=FunctionType(getter,{"__builtins__":{}})
    root=env.game/"_packages"
    tables={file.stem:file for file in root.glob("*/data/entity_types/hq_types/*.yml")}
    ranges=yaml.safe_load((root/"base/config/game.yml").read_bytes())["supply_hubs_ranges"]
    game=NS(_constants=NS(supply_hubs_ranges=ranges))
    sources=defaultdict(list)
    for row in rows:
        if row["on_map"] is not False:
            continue
        f=tables[row["template"]]
        fixed=yaml.safe_load(f.read_bytes()).get("fixed_range")
        state=NS(_references_campaing=False,_gamelike=game,_template=NS(fixed_range=fixed),trucks=row["trucks"])
        value=mp_range(state)
        sources[value,row["trucks"]].append(dict(source=row["source"],template=f.relative_to(root).as_posix(),
            fixed=fixed,scene=row["scene"],variant=row["variant"],nation=row["nationality"],
            max_cp=row["max_cp"],name=row["full_key"]))
    cases=[]
    for (mp,trucks),choices in sorted(sources.items()):
        example=min(choices,key=lambda r:("/kasserine/" not in r["source"],not r["name"],r["source"]))
        ref=example["source"]+" + "+example["template"]+" + base/config/game.yml:63 → lib/"+mod+":280-286"
        cases.append(dict(mp=mp,trucks=trucks,ref=ref,occurrences=len(choices),**example))
    require(sum(r["occurrences"] for r in cases)==72,"初始无坐标的司令部范围变化")
    env.range_inputs=cases
    return cases
