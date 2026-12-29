"""Assemble two conditional adjustment notices with the original, hash-checked string helper."""
from types import FunctionType, SimpleNamespace as NS

from p3_shared import PROFILES, SCALES, LANG, pinned, probe, require, yaml

WORLD="lib/uoc2/game_world/ctrl.pyc"
ROOT="_packages/dlc9/data/campaigns/berlin.usc/scenarios/leningrad_novgorod/"
PINS={
    WORLD:"627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    ROOT+"main.yml":"f160daea3ba1b2b028f92815a48c9591c830786e43a8a9b67be0e79d2957f72f",
    ROOT+"units.yml":"1310133a5c78734db047fa6a8fd86d1c5f47b4d0e14df738d733a6fcf94b8a57",
}


def inputs(env,templates,cases):
    raw={name:pinned(env.game/name,sha) for name,sha in PINS.items()}
    authority=yaml.safe_load(raw[ROOT+"main.yml"])["command_authority"]
    units={x["id"]:x["name_brief"] for x in yaml.safe_load(raw[ROOT+"units.yml"]) if x["id"] in (505,506)}
    code,=[c for c in probe.codes(probe.read_code(raw[WORLD])) if c.co_qualname=="GameWorldCtrl._adjustment_str"]
    owner=NS(game_proxy=NS(command_authority=authority))
    control_key="id_"+authority[0]
    for kia,key,cid in ((False,"id_adjustment_landings","briefing#adjustment"),(True,"id_adjustment_kia","briefing#kia")):
        sample,=cases[key]
        require(sample["inner_keys"]=={"0":control_key} and sample["evidence"]=="model","调整通告样本已变化")
        for ids in ((505,),(505,506)):
            members=[units[i] for i in ids]
            values={}
            for p in PROFILES:
                get=env.getters[LANG[p]]
                fn=FunctionType(code,{"__builtins__":{},"app":NS(locale=NS(get=get))})
                values[p]=fn(owner,members,kia)
                prefix=sample["translations"][LANG[p]]["result"]
                require(values[p]==prefix+" "+", ".join(map(get,members))+".","调整名单或命令来源不符")
            for scale in SCALES:
                layout=templates[cid,scale]
                yield key,cid,scale,layout,values,dict(case=sample,keys=[key,control_key],members=members,
                    state=("重建" if kia else "增援")+"调整通知 · 名单 "+"、".join(map(str,ids)),
                    condition="使用同一关卡的真实指挥机关和部队短名举例。没有回放战役损失、补偿触发或真实名单。",
                    source=sample["source"]+" · "+ROOT+"units.yml#"+",".join(map(str,ids))+" · "+WORLD+":3013–3038")
