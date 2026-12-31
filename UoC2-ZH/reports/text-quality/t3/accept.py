"""Independent overlay, coverage and whole-string checks for T3. No installed mod is read or changed."""
import argparse
from collections import Counter
from pathlib import Path
import sys

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STATUS,WORK,PINS,STAGE,read,table,sha,require,outputs,js,parts,controls
from delta import parse
from t2.accept import identity


def validate():
    require(all(sha(p)==PINS[p] for p in (WORK,STATUS)),"工作底本变化")
    live={r["n"]:r for r in read(STATUS)["entries"]}
    labels={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["n"]}
    seen={}
    raw={k:v[0] for k,v in parse(WORK.read_bytes(),"work").items()}
    draft=raw.copy()
    changes={}
    samples={n for n,x in labels.items() if x["protected"]=="1"}
    for group in ("t1","t2","t3"):
        folder=D.parent/group
        seq=table(folder/"decisions.csv")
        for r in seq:
            n=int(r["n"])
            require(n not in seen and group.upper()==labels[n]["group"] and r["k"]==live[n]["k"],("跨组",n))
            seen[n]=r
        for x in table(folder/"proposals.csv")+(table(D/"linked.csv") if group=="t3" else []):
            n=int(x["n"])
            path=tuple(x["k"].split("/"))
            w=live[n]
            new=x["text"]
            require(n in seen and n not in changes and w["k"]==x["k"] and draft[path]==w["text"]==x["before"]
                    and new.strip() and new!=draft[path] and "\0" not in new and parts(new)==parts(w["en"])
                    and controls(new)==controls(w["en"]) and new.count("\n")==w["en"].count("\n")
                    and new.endswith("\n")==w["en"].endswith("\n"),("译文、格式或编号冲突",n))
            if x.get("linked_to"):
                require(seen[n]["decision"] in ("保留","沿用") and changes[int(x["linked_to"])] in new,("联动",n))
            changes[n]=draft[path]=new
    current={int(r["n"]) for p in ("proposals.csv","linked.csv") for r in table(D/p)}
    require(len(draft)==len(raw)==16852 and len(seen)==15559 and len(current)==61 and
            len(changes)==sum(v!=raw[k] for k,v in draft.items())==400,"合计")
    require(samples&changes.keys()=={8368,8641} and not samples&current,"确认样本")
    require({int(x["n"]) for x in table(D/"layout/entry.csv")}==current,"E1 入口")
    dates=table(D/"scenario_data/date-differences.csv")
    require(len(dates)==14 and len({x["date_n"] for x in dates})==11 and
            not current & {int(x["date_n"]) for x in dates},"日期差异")
    expected=read(D/"summary.json")
    require(Counter(r["decision"] for r in seq)==expected["totals"]
            and len(table(D/"sample.csv"))==301 and len(table(D/"expanded.csv"))==241,"抽检或判定")
    widths=read(D/"layout/widths.json")
    require(not widths["missing_glyphs"] and not widths["risks"] and not widths["confirmed_missing_cases"],"E1 风险")
    d1=read(D/"layout/d1.json")
    d2=read(D/"layout/d2.json")
    require(not d1["live_game"] and not d2["in_game"] and not d2["ui09_prototype"],"验证方式")
    units={n:v for n,v in changes.items() if live[n]["k"].startswith("id_unit_name_brief_")}
    clash=identity(units,live)
    require(not clash["new_same_scenario_names"],"同场异键重名")
    geo=read(D/"relations.json")
    require(not geo["open_pairs"] and geo["before_equal"]==784 and geo["after_equal"]==797
            and geo["associations"]==1530 and len(table(D/"map-objectives.csv"))==898,"地图与目标")
    masks=d2["bonus_masks"]
    require((masks["prior"],masks["draft"],masks["common"])==(855,853,845),"额外目标名")
    for scale in ("100","150","200"):
        risk=d1["scale"][scale]
        require(risk["new_title_ids"]==[15655] and risk["pairs"]==3,"D1 增量与风险")
        pairs=[r for r in table(D/"layout/d1-pairs.csv") if r["scale"]==scale]
        require({int(r["n"]) for r in pairs}=={14906,15655,16657} and
                all(r["title"]==changes[int(r["n"])] for r in pairs),"部队名称回放对象")
        for profile,views in d2["scales"][scale]["coverage"].items():
            require(all(not x["new_over"] and not x["worse"] for x in views.values())
                    and views["panel"]["checks"]==78402 and views["header"]["checks"]==561,"目标入口")
            if profile=="enhanced":
                require(not any(x["after_over"] for x in views.values()),"增强后仍超宽")
        m=masks["scales"][scale]["counts"]
        require(m["before"]==1710 and m["after"]==1706 and m["identical"]==1690
                and m["before_padded"]==m["after_padded"]==m["identical_padded"]==16,"像素范围")
    return {"acceptance.json":js(dict(entries_through_t3=len(seen),in_memory_dictionary=len(draft),
            proposed_total=len(changes),current=len(current),working_sha256=sha(WORK),
            linked=sorted(n for n in current if labels[n]["group"]!="T3"),reviewed_unit_names=clash,
            confirmed_sample_exceptions=sorted(samples&changes.keys()),date_conflicts=len(dates),
            d1_watch=d1["scale"]["150"]["new_title_ids"],panel_checks_per_profile=235206,
            e1_examples=widths["examples"],t3_in_game=False,applied=0,fonts_modified=False))}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,validate(),parser.parse_args().record)
