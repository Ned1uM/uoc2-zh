"""Rebuild the E1 crosswalk off-line. Default: byte-verify only. Use --write for this directory."""
import argparse
from collections import Counter, defaultdict
import csv
from io import StringIO
import json
from pathlib import Path
import re
from string import Formatter
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from e1_inputs import (HERE, GAME, PINS, RESEARCH_PINS, check_environment, load_packages, records, read_trace,
                       require, sha)
import e1_css
import e1_context
import e1_dynamic
import e1_sheets
import e1_events
import e1_reference
import e1_menus

VIEW = "排版索引.html"
ROUTE_HEADER = ("key", "control", "source", "condition", "confidence")
ROW_HEADER = ("n", "key", "branch", "line", "kind", "module", "state", "confirmed", "candidates", "references",
              "params", "newlines", "reason", "text", "en", "official", "origin", "origin_line")
SUBSTITUTION = {"Courier": "NotoSansMonoCJKsc", "LiberationMono": "NotoSansMonoCJKsc",
                "LiberationSans": "NotoSansCJKsc", "LiberationSerif": "NotoSerifCJKsc"}


def font_file(style, enhanced):
    """chi substitution and normal style, lib/engine/gl/scratch.pyc:38–44,238–249."""
    family = style.get("family")
    if not family:
        return None
    weight = style.get("weight", "normal")
    require(weight in ("normal", "bold"), "未核对的字重 "+str(weight))
    suffix = "-Bold" if weight=="bold" else "-Regular"
    if family in SUBSTITUTION:
        name = "assets/fonts/"+SUBSTITUTION[family]+suffix+".otf"
        require((GAME/"_packages/base"/name).is_file(), "缺少原版字体 "+name)
    else:
        name = "assets/fonts/"+family+suffix+".ttf"
        require(name in enhanced, "缺少增强字体 "+name)
    return name


def describe(ctrl, enhanced, controls):
    parent = ctrl.get("parent")
    seen = set()
    while parent:
        require(parent in controls and parent not in seen, "父控件引用异常 "+parent)
        seen.add(parent)
        box = controls[parent]
        if box.get("width") is not None:
            ctrl["enclosing"] = dict(id=parent, width=box["width"])
            break
        parent = box.get("parent")
    if isinstance(ctrl.get("wrap"), bool):
        ctrl["wrap"] = "native_multiline" if ctrl["wrap"] else "single_line"
    if "type" not in ctrl and "scales" not in ctrl:
        ctrl["type"] = "generated"
        ctrl["available_width"] = None
        if ctrl["wrap"]=="native_multiline":
            ctrl["natural_wrap_width"] = ctrl["width"]
    ctrl["font_file"] = font_file(ctrl, enhanced)
    delta = ctrl.get("enhanced")
    if delta:
        delta["font_file"] = font_file(ctrl | delta, enhanced)
    if "css_route_source" in ctrl:
        ctrl["style_evidence"] = "调用可追溯" if ctrl["css_route_source"] else "同名候选"
    elif not ctrl.get("family"):
        ctrl["style_evidence"] = "缺样式路由"
    else:
        ctrl["style_evidence"] = "绘制或生成规则"
    # Keep the true effective state, including a parent / text stub, for font-changing states.
    for state in ctrl.get("states", {}).values():
        if {"family", "weight", "font_style"} & state.keys():
            state["font_file"] = font_file(ctrl | state, enhanced)
    if ctrl.get("available_width") is not None:
        ctrl["width_basis"] = "已知净宽"
    elif ctrl.get("natural_wrap_width") is not None:
        ctrl["width_basis"] = "多行初排"
    elif ctrl.get("layout_width") is not None:
        ctrl["width_basis"] = "参考框"
    elif ctrl.get("width") is not None:
        ctrl["width_basis"] = "声明或共享行"
    elif "enclosing" in ctrl:
        ctrl["width_basis"] = "上级声明宽"
    elif ctrl.get("type")=="billboard" or ctrl.get("paired_key") or ctrl.get("formula"):
        ctrl["width_basis"] = "按内容或视野生成"
    else:
        ctrl["width_basis"] = "运行时或未知"


def params(text):
    items = []
    for _, field, spec, conversion in Formatter().parse(text):
        if field is not None:
            items.append("{"+field+("!"+conversion if conversion else "")+(":"+spec if spec else "")+"}")
    return " ".join(items)


def reason(key, state, module, candidates):
    if state == "已定位":
        return ""
    if state == "候选":
        return next((note for _,_,note,_ in candidates if "未" in note or "仅" in note),
                    "有条件调用或模板，缺具体触发或赋值证据")
    if module=="hqs" and state=="仅引用":
        return "有司令部资料，未在当前追踪的显示分支中取到该键，不按译文同名推断"
    if key.startswith("id_unit_name_full_"):
        return "名册全名没有直接显示证据，不借用部队短名面板"
    if "designer_notes" in key:
        return "场景设计者备注，未见实际取文控件"
    if state == "仅引用":
        return "资源或程序中有引用，未闭合至绘制位置"
    if module in ("tooltips","menus","ui"):
        return "未找到可核实的触发入口或拼键调用"
    return "当前 Build 未找到可靠的调用证据，保留待查"


def crosswalk(recs, idx, controls, routes):
    grouped = defaultdict(list)
    roots = idx["keys"]
    for row in sorted(set(routes)):
        key, cid, source, condition, *opt = row
        require(key in roots and cid in controls and source and condition and opt in ([],["candidate"]),
                "悬空或无证据映射 "+str(row))
        grouped[key].append([cid, source, condition, "候选" if opt else "确认"])
    hits = {k:v["hits"] for k,v in roots.items() if v["hits"]}
    refs = dict(files=idx["files"], hits=hits, manual={k:v["call"] for k,v in roots.items() if v.get("call")})
    require(all(0 <= i < len(refs["files"]) and line>0 for items in hits.values() for i,line,*_ in items),
            "资源证据文件指针越界")
    require(len(hits)==15643 and sum(map(len,hits.values()))==46430, "历史证据丢失")
    for item in recs.values():
        key = item["key"]
        uses = grouped.get(key, [])
        exact = {r[0] for r in uses if r[-1]=="确认"}
        tentative = {r[0] for r in uses if r[-1]=="候选"} - exact
        state = ("已定位" if exact else "候选" if tentative else
                 "仅引用" if key in hits or key in refs["manual"] else "未定位")
        item.update(state=state, reason=reason(key,state,item["module"],uses), params=params(item["text"]),
                    newlines=item["text"].count("\n"), references=len(hits.get(key,[])),
                    confirmed=len(exact), candidates=len(tentative))
    return dict(rows=list(recs.values()), controls=controls, bindings=dict(grouped), refs=refs)


def summarize(data):
    rows, controls, bindings = data["rows"], data["controls"], data["bindings"]
    unique = {r["key"]:r for r in rows}
    confirmed = {(k,c) for k,v in bindings.items() for c,*_,tag in v if tag=="确认"}
    used = {c for _,c in confirmed}
    per_key = defaultdict(set)
    for k,c in confirmed:
        per_key[k].add(c)
    need = lambda r: per_key[r["key"]]
    usable = lambda c: controls[c]["style_evidence"] not in ("同名候选","缺样式路由") and bool(controls[c]["font_file"])
    width = lambda c: usable(c) and controls[c]["width_basis"]=="已知净宽"
    module = defaultdict(Counter)
    for r in rows:
        module[r["module"]][r["state"]] += 1
    return dict(build=25892462, language="chi", base="v1.5.3", enhanced="v1.1.0", components=["D1","D2"],
        stage="E1-1", reference_ui_scale=150, auxiliary_scales=[100,200], ignore_system_ui_scaling=True,
        live_game_tested=False, full_text_measured=False, shipped_changes=False,
        branches=len(rows), keys=len(unique), kinds=Counter(r["kind"] for r in rows),
        by_branch=Counter(r["state"] for r in rows), by_key=Counter(r["state"] for r in unique.values()),
        by_module=module, all_controls=len(controls), confirmed_controls=len(used),
        controls_by_width=Counter(controls[c]["width_basis"] for c in used),
        controls_by_style=Counter(controls[c]["style_evidence"] for c in used),
        confirmed_styles=sum(usable(c) for c in used),
        confirmed_pairs=len(confirmed), links=Counter(r[3] for v in bindings.values() for r in v),
        confirmed_branch_pairs=sum(r["confirmed"] for r in rows),
        only_edit_routes=sum(bool(need(r)) and all(c.startswith(("edit_","map:editor#","add_menu#")) for c in need(r))
                             for r in rows),
        multi_control_branches=sum(r["confirmed"]>1 for r in rows),
        branches_with_also_candidates=sum(r["confirmed"]>0 and r["candidates"]>0 for r in rows),
        branches_with_verified_font=sum(any(map(usable,need(r))) for r in rows),
        branches_with_known_net_width=sum(any(map(width,need(r))) for r in rows),
        branches_with_all_confirmed_widths=sum(bool(need(r)) and all(map(width,need(r))) for r in rows),
        no_trace_by_key=Counter(r["state"] for r in unique.values() if not r["references"]),
        format_branches=sum(bool(r["params"]) for r in rows), multiline_branches=sum(bool(r["newlines"]) for r in rows),
        plural_keys=len({r["key"] for r in rows if r["branch"]}), plural_branches=sum(bool(r["branch"]) for r in rows))


def collect():
    raw, enhanced = load_packages()
    idx, evidence = read_trace()
    recs = records(raw, idx)
    keys = set(idx["keys"])
    controls, routes, css = e1_css.collect(GAME,keys)
    coverage = dict(css=css)
    def add(name, entry):
        extra, links, coverage[name] = entry
        require(extra.keys().isdisjoint(controls), "重复控件 "+name)
        controls.update(extra)
        routes.extend(links)
    add("dynamic",e1_dynamic.collect(GAME,keys,controls))
    add("context",e1_context.collect(GAME,keys,controls,idx,evidence))
    add("events",e1_events.collect(GAME,keys,controls))
    add("menus",e1_menus.collect(GAME,keys,controls))
    add("sheets",e1_sheets.collect(GAME,keys,enhanced))
    for c in controls.values():
        describe(c, enhanced, controls)
    data = crosswalk(recs,idx,controls,routes)
    data["summary"] = summarize(data)
    e1_reference.prior_data(data)
    return data, coverage


def dump(obj, indent=None):
    return json.dumps(obj, ensure_ascii=False, indent=indent, sort_keys=True, allow_nan=False,
                      separators=None if indent else (",",":"))


def csv_bytes(header, rows):
    f = StringIO(newline="")
    out = csv.writer(f, lineterminator="\r\n")
    out.writerow(header)
    out.writerows(rows)
    return f.getvalue().encode("utf-8-sig")


def flat_branch(row):
    # Preserve spaces around hard breaks but keep each CSV record on one physical line.
    for col in ROW_HEADER:
        value = row[col]
        if isinstance(value,str):
            require("\\" not in value, "分支含反斜线，须升级换行转义格式")
            value = value.replace("\r",r"\r").replace("\n",r"\n")
        yield value


def render(data, coverage, scope):
    files = {}
    def emit(name, obj, indent=2):
        files[name]=(dump(obj,indent)+"\n").encode()
    emit("summary.json",data["summary"])
    emit("controls.json",data["controls"],None)
    emit("profiles.json",{"d1_by_key":data["profiles"],"d2_panel_examples":data["examples"]},None)
    emit("references.json",data["refs"],None)
    emit("evidence.json", dict(game=scope, pins=PINS, research=RESEARCH_PINS, sources=coverage))
    files["bindings.csv"]=csv_bytes(ROUTE_HEADER,((k,*r) for k,links in data["bindings"].items() for r in links))
    style_header = ("type", "style_evidence", "family", "weight", "size", "px", "font_file", "wrap",
                    "width_basis", "width", "natural_wrap_width", "layout_width", "available_width")
    delta = ("font_file","width","available_width")
    def flat():
        for cid,c in sorted(data["controls"].items()):
            active = c | c.get("enhanced",{})
            yield [cid, *(c.get(k) for k in style_header), *(active.get(k) for k in delta),
                   c.get("parent"), c.get("source"), c.get("note")]
    fields = ("control", *style_header, *("v110_"+k for k in delta),"parent","source","note")
    files["controls.csv"] = csv_bytes(fields, flat())
    for stem, rows in (("branches",data["rows"]), ("unresolved",(r for r in data["rows"] if r["state"]!="已定位"))):
        files[stem+".csv"]=csv_bytes(ROW_HEADER, (flat_branch(r) for r in rows))
    html = (HERE/"index.template.html").read_text("utf8")
    require(html.count("/*E1_DATA*/")==1, "索引页模板占位符不唯一")
    safe = dump(data).replace("<",r"\u003c").replace("\u2028",r"\u2028").replace("\u2029",r"\u2029")
    files[VIEW]=html.replace("/*E1_DATA*/",safe).encode()
    for name, raw in files.items():
        require(not re.search(rb"(?i)(?:(?<![A-Z])[A-Z]:[\\/]([\\/]|Users|Steam|UOC2ZH)|file:///|0x[0-9a-f]{12,16}>)",raw),
                "出现机器路径或运行时地址 "+name)
    emit("sha256.json",{k:sha(v) for k,v in files.items()})
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--write", action="store_true")
    modes.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    scope = check_environment()
    data, coverage = collect()
    files = render(data, coverage,scope)
    if args.write:
        for name,raw in files.items():
            (HERE/name).write_bytes(raw)
    for name,raw in files.items():
        require((HERE/name).read_bytes()==raw, "产物不可复现 "+name)
    s = data["summary"]
    print("E1-1",s["branches"],s["by_branch"],"文件逐字节相同",len(files))


if __name__=="__main__":
    main()
