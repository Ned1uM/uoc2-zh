"""从本地汉化工程及对应游戏 Build 重建词条引用索引。无联网和游戏目录写入。"""
from pathlib import Path
import argparse
import csv
import io
import os
import dis
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict

sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import (GAME, HERE, MEMBER, REPO, codes, experiment, read_code,
                   release_bytes, release_strings, decode_strings, require_build, sha)
from dynamic_refs import collect

REPORTS = REPO / "UoC2-ZH/reports"
# 固定归档的四个增强包成员，仅在 --installed 时对照本机。
D1_FILES = {
    "OFL.txt": "5fd1420c454b105caeb8a3773d2a636aca3101d12f3f04421930db81eb6867dd",
    "README.txt": "6e9918b69efd05b4c54a7ea2a52ba618ffc7381a53beb0aaede127e51bafef2c",
    "assets/fonts/UoC2D1Serif6-Bold.ttf": "296caa9d3224276800358fe968595758d0694b2b70ab97a71ceeb5142608a950",
    "config/ui/sheets/unit.patch.yml": "93f3bdd8d11e2a81dde9d8ba4888c12e5b7dd01c788fdda1666fc66de159216e"
}
# 这五个调用点按当前 Build 人工复核，单独显示，不计入自动定位数。
CALLS = {
    "id_super_tooltip_sheet_items_shift_naval_guns": "common/tooltips.pyc 101、118、186 · 海军炮火修正由战斗面板据控件名拼出详细提示。",
    "id_equipment_armor": "game_world/hq_ctrl.pyc 829–840 · 兵力池装备菜单按 equipment 拼键，传入国籍短名和数量。",
    "id_equipment_type_armor": "game_world/ctrl.pyc 1903–1919 · 重组通知按 equipment 取装备类别，再填入消息。",
    "id_combat_sheet_no_hq_attacks_while_hq_is_disbanded": "state/game/combat.pyc 142 → common/sheets/combat_sheet.pyc 621 · 司令部解散时的攻击条件。",
    "id_combat_sheet_no_attacks_across_impassable": "state/game/combat.pyc 113、1019 → common/sheets/combat_sheet.pyc 621 · 不可通行格边的攻击条件。",
}

TOKEN = re.compile(rb"(?<![A-Za-z0-9_])idp?_[a-zA-Z0-9_]+")
TOP = re.compile(rb"""(?m)^['"]?(idp?_\w+)['"]?\s*:""")
def required(ok, note):
    if not ok:
        raise ValueError(note)

def read_csv(path):
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        return list(csv.reader(f))[1:]

def get_refs(names):
    # 只收集汉化所需的标识和定位信息，不导出原始字节码、原生库、游戏资源或存档。
    files=[]
    refs=defaultdict(list)
    totals=Counter()
    roots=GAME/"_packages"
    wanted={key.encode() for key in names}
    for pkg in sorted(roots.iterdir()):
        for d in ("data","config"):
            for f in sorted((pkg/d).rglob("*.yml")):
                totals["yml_scanned"]+=1
                blob=f.read_bytes()
                if b"id_" not in blob and b"idp_" not in blob:
                    continue
                idx=len(files)
                for i,line in enumerate(blob.splitlines(),1):
                    # 仅是词法命中。可能包含行内注释、未激活分支或重复名册。
                    if line.lstrip().startswith(b"#"):
                        continue
                    for token in sorted(set(TOKEN.findall(line)) & wanted):
                        if idx==len(files):
                            files.append(f.relative_to(roots).as_posix())
                        refs[token.decode()].append([idx,i])
                        totals["yml_lines_per_key"]+=1
    for root in ("uoc2","engine","tools"):
        for f in sorted((GAME/"lib"/root).rglob("*.pyc")):
            rel=f.relative_to(GAME/"lib")
            if "prep" in rel.parts or "tests" in rel.parts:
                continue
            blob=f.read_bytes()
            if b"id_" not in blob and b"idp_" not in blob:
                continue
            idx=len(files)
            for c in codes(read_code(blob)):
                hits=set()
                for ins in dis.get_instructions(c):
                    if ins.opname!="LOAD_CONST":
                        continue
                    values=ins.argval if isinstance(ins.argval,tuple) else (ins.argval,)
                    for v in values:
                        if isinstance(v,str) and v in names:
                            hits.add((v,ins.line_number or c.co_firstlineno))
                for key,line in sorted(hits):
                    if idx==len(files):
                        files.append("lib/"+rel.as_posix())
                    refs[key].append([idx,line,c.co_qualname])
                    totals["pyc_lines_per_key"]+=1
    totals["keys_with_any_literal"]=len(refs)
    totals["files_with_literals"]=len(files)
    return files,refs,totals

def provenance():
    build = require_build()
    with zipfile.ZipFile(GAME/"lib/library.zip") as z:
        raw=z.read("BUILD_CONSTANTS.pyc")
        ins=list(dis.get_instructions(read_code(raw)))
        flags=[ins[i-1].argval for i,j in enumerate(ins)
               if j.opname=="STORE_NAME" and j.argval=="PRODUCTION_MODE" and ins[i-1].opname=="LOAD_CONST"]
        required(flags==[False],"生产模式常量与此份研究记录不同")
    requested = ("uoc2/main","uoc2/settings","uoc2/globals","uoc2/constants","uoc2/game_world/ctrl",
        "uoc2/game_world/hq_ctrl","uoc2/main_screen/campaign_ctrl","uoc2/scenario_editor/edit_ctrl",
        "uoc2/common/sheet","uoc2/common/sheets/unit_sheet","uoc2/common/sheets/combat_sheet",
        "uoc2/common/sheets/objective_sheet","uoc2/state/game/combat","tools/draw","engine/ui/stub",
        "tools/css/css","tools/css/css_node","engine/ui/tooltips","uoc2/main_screen/tooltips",
        "uoc2/state/campaign/campaign_info","uoc2/state/campaign/campaign","uoc2/state/campaign/campaign_doc",
        "uoc2/state/entities/objective","uoc2/state/entities_view/objective","uoc2/state/entities/objective_models",
        "uoc2/state/game/game","uoc2/common/tooltips","uoc2/common/hex_object","uoc2/main_screen/cinematic",
        "uoc2/state/entities/unit","uoc2/state/entities_view/unit","uoc2/main_screen/opt_ctrl",
        "uoc2/common/animations/objective_captured")
    configs = ("game.yml", "ui_scaling.yml", "tooltips.yml", "ui/css/shared.css", "ui/css/sheet.css",
               "ui/css/hq_sheet.css", "ui/css/briefing.css", "ui/css/campaign_sidebar_game.css",
               "ui/sheets/common.yml", "ui/sheets/score.yml", "ui/sheets/objective.yml", "ui/sheets/unit.yml")
    return {"build":build, "production_in_library_zip":flags[0], "build_constants_sha256":sha(raw),
            "release_yaml_sha256":sha(release_bytes()), "d1_alpha6_files_sha256":D1_FILES,
            "other_modules":{f:sha((GAME/"lib"/(f+".pyc")).read_bytes()) for f in requested},
            "config_sha256":{f:sha((GAME/"_packages/base/config"/f).read_bytes()) for f in configs}}


def check_source(source):
    # 自动定位以外的调用说明也依赖这些模块与配置。即使 Build 未变，写入前也要复查变动。
    digest = sha(json.dumps(source, sort_keys=True).encode("utf-8"))
    required(digest == "f9749fcecd2d70cd69df26a67e4f3fc86ff53b1d0774954295c8306ba58f3f0e",
             "来源指纹变化，请逐项核对离线证据中的 source、调用说明及面板配置")


def check_installed():
    mods = Path(os.environ["LOCALAPPDATA"]) / ".uoc2/_packages"
    for name, digest in {MEMBER: sha(release_bytes()),
                         **{"UoC2-ZH-D1-Alpha6/" + k: v for k, v in D1_FILES.items()}}.items():
        local = (mods/name).resolve()
        required(local.is_relative_to(mods.resolve()) and local.is_file() and sha(local.read_bytes()) == digest,
                 "本机包与 v1.5.2 / D1 Alpha 6 不符 " + name)
    print("已核对本机基础词典和增强包四个文件。")


def candidate_bytes():
    folder = REPORTS.parent / "release/v1.5.3-rc.1"
    meta = json.loads((folder / "manifest.json").read_bytes())
    path = folder / "UoC2_ZH_Proofread-v1.5.3-rc.1.zip"
    required(meta["version"] == folder.name and meta["source_version"] == "v1.5.2"
             and meta["archive"] == path.name and sha(path.read_bytes()) == meta["zip_sha256"],
             "候选包或来源变化")
    with zipfile.ZipFile(path) as archive:
        required(archive.namelist() == [MEMBER], "候选 ZIP 目录异常")
        data = archive.read(MEMBER)
    required(sha(data) == meta["yaml_sha256"] ==
             "01b97d45ed1a0b8a4522fa87e75c200dd3c19beaf01dc75818d554757e93389e",
             "候选词典变化，须重审引用及改译")
    return data


def attach_changes(keys, values, candidate, line_numbers):
    initial = read_csv(REPORTS / "recheck-152/changes.csv")
    military = read_csv(REPORTS / "v1.5.3-military.csv")
    required((len(initial), len(military)) == (118, 179), "候选改译表行数变化")
    edits = [(*row[:6], row[-1]) for row in initial]
    edits.extend((row[0], "units", *row[1:5], "") for row in military)
    for key, call in CALLS.items():
        keys[key]["call"] = call
    for n, module, name, _, before, after, fit in edits:
        rec = keys[name]
        required(rec["n"] == [[int(n), ""]] and rec["module"] == module and "draft" not in rec
                 and values[name] == before.replace("↵", "\n")
                 and candidate[name] == after.replace("↵", "\n") and before != after,
                 "修订序号、键或译文不符 " + n)
        required(rec["hits"] or rec.get("call"), "修订中有未核对的调用位置 " + n)
        rec["draft"] = candidate[name]
        rec["candidate_line"] = line_numbers[name]
        if fit:
            rec["fit"] = fit
    required({k for k, v in values.items() if candidate[k] != v} == {r[2] for r in edits},
             "候选与两份改译清单的差异不符")
    return len(edits)


def build():
    prov = provenance()
    check_source(prov)
    values = release_strings()
    released = release_bytes().decode("utf-8-sig")
    released_at={m[1]:line for line,s in enumerate(released.splitlines(),1)
                  if (m:=re.match(r'^"(idp?_\w+)":',s))}
    payload = candidate_bytes()
    candidate = decode_strings(payload)
    lines = {m[1]: i for i, line in enumerate(payload.decode("utf-8-sig").splitlines(), 1)
             if (m := re.match(r'^"(idp?_\w+)":', line))}
    rows=read_csv(REPORTS/"comparison.csv")
    required([int(r[0]) for r in rows] == list(range(1, 16842)) and {r[2] for r in rows} == values.keys() and
             all(candidate[r[2]] == r[5] for r in rows), "序号表与两版词典不符")
    keys={}
    for r in rows:
        n,category,name,_,_,text=r[:6]
        root,_,branch=name.partition("/")
        preview=" ".join(values[name].split())
        key=keys.setdefault(root,dict(module=category,n=[],preview=preview[:32],truncated=len(preview)>32,
                                      src=r[11],line=r[12],chi=released_at[root]))
        key["n"].append([int(n),branch])
    supp=read_csv(REPORTS/"recheck-152/supplements.csv")
    by_lang={}
    for lang in ("chi","eng"):
        found=set()
        for f in (GAME/"_packages").glob("*/localization/"+lang+"/*.yml"):
            found.update(t.decode() for t in TOP.findall(f.read_bytes()))
        by_lang[lang]=found
    required(len(supp)==len({r[0] for r in supp})==10 and
             sha((REPORTS/"recheck-152/supplements.csv").read_bytes()) ==
             "b538cbcb713794b18baed509e17b96e69e53fcd7a22d3916507d872d3e0d24ef" and not {r[0] for r in supp}.intersection(set(keys)|by_lang["chi"]|by_lang["eng"]),
             "补缺清单或原版词典已有变化")
    required(set(candidate) == set(values) | {r[0] for r in supp} and
             all(candidate[r[0]] == r[1] for r in supp), "候选补缺不符")
    for r in supp:
        keys[r[0]]=dict(module="候选补缺",n=[],preview=r[1],src="",line="",context=r[3],candidate_line=lines[r[0]])
    files,refs,totals=get_refs(keys)
    evidence=experiment()
    indices={f:i for i,f in enumerate(files)}
    for key,path,line,turn,page,token in evidence["tutorial_bindings"]:
        if path not in indices:
            indices[path]=len(files)
            files.append(path)
        refs[key].append([indices[path],line," / ".join([turn,page,token]),"tutorial"])
    totals["tutorial_lines"]=len(evidence["tutorial_bindings"])
    totals["before_dynamic"] = len(refs)
    dynamic = collect(GAME, set(keys) - set(refs))
    for key, items in dynamic.items():
        for path, line, reason in items:
            if path not in indices:
                indices[path] = len(files)
                files.append(path)
            refs[key].append([indices[path], line, reason, "dynamic"])
    totals["dynamic_keys"] = len(dynamic)
    totals["dynamic_locations"] = sum(map(len, dynamic.values()))
    totals["keys_with_references"] = len(refs)
    totals["unlocated"] = len(keys) - len(refs)
    required((totals["before_dynamic"], len(dynamic), totals["dynamic_locations"],
              len(refs), totals["unlocated"]) == (14845, 798, 854, 15643, 1153),
             "引用范围有变化，先复核动态拼键、词典及游戏资源")
    for k,rec in keys.items():
        rec["hits"]=refs.get(k,[])
    totals["candidate_edits"] = attach_changes(keys, values, candidate, lines)
    evidence["candidate_yaml_sha256"] = sha(payload)
    totals["manual_calls"] = len(CALLS)
    scores=evidence["score_labels"]
    for row in scores:
        row["n"]=keys[row["key"]]["n"][0][0]
        row["line"]=next(num for idx,num,*rest in keys[row["key"]]["hits"] if files[idx]==row["file"])
        keys[row["key"]].setdefault("score",[]).append(row)
    totals.update(dict(top_level=len(keys)-len(supp),branches=len(values),supplements=len(supp),
                       score_records=len(scores),score_files=len(set(r["file"] for r in scores)),
                       score_keys=len(set(r["key"] for r in scores)),checks=len(evidence["checks"])))
    totals["plural_keys"]=sum(k.startswith("idp_") for k in keys)
    totals["plural_variants"]=sum(k.startswith("idp_") and not k.endswith("/default") for k in values)
    totals["plural_variants_differ"]=sum(k.startswith("idp_") and not k.endswith("/default") and
                                        v!=values[k.split("/")[0]+"/default"] for k,v in values.items())
    required(totals["score_records"]==26 and totals["score_files"]==20,"计分样本发生变化")
    required(all(x["table_rows"]<=8 for x in scores),"存在超出计分前八项的样本")
    required(all(any(files[h[0]].endswith("/objectives.yml") for h in keys[r["key"]]["hits"]) for r in scores),
             "目标表引用缺失")
    sample={}
    for name,rec in keys.items():
        if not rec["n"] or "draft" in rec or any(n in {1667,4197,5361,5947,6413,7894,7895,8990,9400,9739,9925,9984,10051,10052,10216,15397,16800} for n,b in rec["n"]):
            sample[name]=dict(n=rec["n"],refs=[[files[h[0]],*h[1:]] for h in rec["hits"]],call=rec.get("call"))
    evidence.update({"source":prov,"totals":dict(totals),"focus_references":sample})
    required(len(evidence["checks"]) == 84, "离线断言数量变化")
    fh = io.StringIO(newline="")
    writer=csv.writer(fh)
    writer.writerow(["战役或独立剧本包","场景","玩家阵营","目标编号","模型","汉化序号","短名键","v1.5.2 短名","计分函数离线输出","原始文件（相对 _packages）","引用行","状态"])
    for row in scores:
        writer.writerow([row["file"].split("/")[3],row["scene"],row["faction"],row["id"],row["model"],row["n"],
              row["key"],values[row["key"]],row["text"],row["file"],row["line"],"原函数离线重放，未实机"])
    template=(HERE/"index.template.html").read_text("utf-8")
    required(template.count("/*LOCAL_INDEX*/")==1,"模板插入位置异常")
    data={"files":files,"keys":keys,"totals":dict(totals),"scores":scores,
          "wrap":evidence["briefing_approximation"]}
    inline=json.dumps(data,ensure_ascii=False,separators=(",",":")).replace("<",r"\u003c").replace(">",r"\u003e")
    outputs = {
        "汉化词条索引.html": template.replace("/*LOCAL_INDEX*/", inline).encode("utf-8"),
        "离线证据.json": (json.dumps(evidence, ensure_ascii=False, indent=2)+"\n").encode("utf-8"),
        "计分面板英文拼接.csv": fh.getvalue().encode("utf-8-sig"),
    }
    return outputs, dict(totals)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="内存重建并逐字节核对三份产物（默认）")
    mode.add_argument("--write", action="store_true", help="校验通过后只更新本目录三份产物")
    parser.add_argument("--installed", action="store_true", help="额外只读核对已安装 v1.5.2 和 D1 Alpha 6")
    args = parser.parse_args()
    if args.installed:
        check_installed()
    outputs, totals = build()
    paths = {HERE/name: data for name, data in outputs.items()}
    required(all(not p.is_symlink() for p in paths), "产物路径不能是符号链接")
    changed = [p for p, data in paths.items() if not p.is_file() or p.read_bytes() != data]
    if args.write:
        for p in changed:
            p.write_bytes(paths[p])
        print("已更新", len(changed), "份产物")
    else:
        required(not changed, "索引或输入有变化，请先复核 " + "、".join(p.name for p in changed))
        print("三份产物逐字节一致")
    print(json.dumps(totals, ensure_ascii=False))


if __name__ == "__main__":
    main()
