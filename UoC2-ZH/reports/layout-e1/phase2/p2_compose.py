"""重放一次查词以外的连接步骤。多行控件用最终整串计算初排和实际分行。"""
from collections import Counter
from types import SimpleNamespace as NS, FunctionType

from p2_shared import LANG, SCALES, probe, yaml, pinned, require

WORLD="lib/uoc2/game_world/ctrl.pyc"
THEATER="lib/uoc2/game_world/theater_ctrl.pyc"
PINS={WORLD:"627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
      THEATER:"e177540706a4eb920db2b3931793462e057e6fa50707746c22a8bb2bf0fad5bd"}
TURN="idp_super_tooltip_theater_uses_turn"
TOTAL="idp_super_tooltip_theater_uses_total"


def method(env,module,qname,lang,keys):
    raw=pinned(env.game/module,PINS[module])
    func,=[c for c in probe.codes(probe.read_code(raw)) if c.co_qualname==qname]
    def get(key,*args):
        keys.append(key)
        return env.getters[lang](key,*args)
    scope=NS(locale=NS(get=get,has_str_id=env.values[lang].__contains__))
    return FunctionType(func,dict(app=scope,__builtins__={"list":list}))


def inputs(env):
    root=env.game/"_packages"
    groups={}
    for f in sorted(root.glob("*/data/*/*.usc/scenarios/**/main.yml")):
        d=yaml.load(f.read_bytes(),Loader=yaml.CSafeLoader)
        for side in d.get("theater_assets",[]):
            for item in side:
                turn,total=item.get("uses_turn"),item.get("uses_total")
                if type(turn) is int and turn>0 and (total is None or total>0):
                    groups.setdefault((turn,total),(f.relative_to(root).as_posix(),item["asset"]))
    for (turn,total),(path,asset) in groups.items():
        yield dict(stem="tooltip_theater",role="details_2_text",css="tooltip_hq_action",values=[turn,total],
                   state=f"{asset} · 本回合 {turn} / 总计 "+("无限" if total is None else str(total)),
                   source=path+"#theater_assets → "+THEATER+":223,242,254-268")
    bags={}
    for f in sorted(root.glob("*/data/campaigns/*.usc/restart_scenario.yml")):
        for item in yaml.safe_load(f.read_bytes()) or []:
            bags.setdefault(tuple(item.items()),f.relative_to(root).as_posix())
    for pairs,path in bags.items():
        d=dict(pairs)
        yield dict(stem="briefing",role="goodies",css="briefing",values=d,
                   state=f"重新开始 · {path.split('/')[3]} / {d['level']}",
                   source=path+" → "+WORLD+":3040-3043,3074-3087")


def assemble(env,lang,group):
    keys=[]
    if group["stem"]=="briefing":
        fn=method(env,WORLD,"GameWorldCtrl._goodie_bag_str",lang,keys)
        return fn(group["values"]),keys
    fn=method(env,THEATER,"TheaterCtrl._uses_node",lang,keys)
    node=NS(text=None)
    window=NS(find=lambda name:node if name=="details_2_text" else None)
    parent=NS(children=[node])
    turn,total=group["values"]
    fn(window,parent,"details_2",NS(remaining_uses_total=total,remaining_uses_turn=turn))
    return node.text if node in parent.children else None,keys


def collect(env):
    from p2_window_native import Runtime,by_name
    from p2_windows import _doc_values
    rt=Runtime(env)
    records=[]
    for entry in inputs(env):
        stem=entry["stem"]
        cid=stem+"#"+entry["role"]
        text,keys=assemble(env,"text",entry)
        if not text:
            continue
        versions={lang:assemble(env,lang,entry)[0] for lang in ("en","official")}
        require("ERR:" not in text and keys,"整段拼接未闭合")
        for scale in SCALES:
            record=rt.template(stem)
            by_name(record,entry["role"]).raw["text"]=text
            trial=rt.replay(stem,entry["css"],scale,record)
            metrics=_doc_values(rt,trial,cid)
            # One physical layout, shared by all constituent keys; no character-count extrapolation.
            records.append(dict(control=cid,scale=scale,keys=keys,state=entry["state"],source=entry["source"],
                                sample=text,assembled=versions,args=entry["values"],evidence="replay",
                                input_kind="resource",run_px=env.width(cid,scale,False,text),
                                detail="使用资源值作为输入，原生取文拼接后整段试排。未推定某一回合的剩余次数或已触发补偿。",
                                **metrics))
    return records,dict(layouts=len(records),cases=len(records)//len(SCALES),pins=PINS,
                        combinations=Counter(r["control"] for r in records if r["scale"]==150))
