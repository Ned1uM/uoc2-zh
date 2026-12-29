"""复用 D1/D2 经签名锁定的排版记录，只按匹配的版本、字典键和原字段范围解释。"""
import csv
from io import StringIO
import json

from e1_inputs import STUDY, PINS, pinned, require


def table(folder, name, signatures):
    raw = pinned(STUDY / folder / name, signatures[name])
    return list(csv.DictReader(StringIO(raw.decode("utf-8-sig"), newline="")))


def prior_data(data):
    a7 = json.loads((STUDY/"stage2/d1-a7.json").read_bytes())
    a4 = json.loads((STUDY/"d2/a4/a4.json").read_bytes())
    rc = json.loads((STUDY/"rc11/acceptance.json").read_bytes())
    require(rc["base_zip_sha256"]==PINS["base"] and rc["candidate_zip_sha256"]==PINS["enhanced"],
            "验收记录和正式字节不符")
    pairs = table("stage2","d1-a7-candidate-pairs.csv",a7["artifacts"])
    designs = {r["n"]:r for r in table("stage2","d1-a7-designs.csv",a7["artifacts"])}
    positions = {r["n"]:r for r in table("stage2","d1-a7-positions.csv",a7["artifacts"])}
    rows = {str(r["n"]):r for r in data["rows"] if r["n"]}
    profiles = {}
    direct, conditional, titles, split = set(), set(), set(), set()
    for p in pairs:
        key, title_id = p["key"], p["test_n"]
        d, pos = designs[title_id], positions[title_id]
        r = rows[p["n"]]
        require(r["key"]==key and r["text"]==p["title"]==d["first"]+d["second"] and key not in profiles
                and any(x[0]=="sheet:unit#unit_font" for x in data["bindings"][key]), "D1 名册或设计号不符 "+key)
        titles.add(title_id)
        if d["second"]:
            split.add(title_id)
        direct.update((title_id,u) for u in p["direct"].split())
        conditional.update((title_id,u) for u in p["conditional"].split())
        profiles[key] = {"id":int(title_id), "size":int(d["size"]), "half":bool(int(d["half"])),
                         "prefix":bool(int(d["prefix"])), "first":d["first"], "second":d["second"],
                         "y":int(pos["y_placement"]), "direct":p["direct"], "conditional":p["conditional"]}
    require(len(profiles)==6399 and len(titles)==5412 and len(direct|conditional)==10631 and
            all(v["pairs"]==10631 and v["titles"]==5412 for v in rc["scales"].values()), "D1 旧表未完整对应")
    # D2 historical rows are panel examples. Do not infer that two equal strings come from the same key.
    examples = []
    roles = {"计分":"sheet:score#objective_font", "主要目标":"sheet:objective#objective_font",
             "额外目标":"sheet:objective#bonus_name_font", "额外说明":"sheet:objective#bonus_description_font"}
    for number, r in enumerate(table("d2/a4","a4-widths.csv",a4["artifacts_sha256"]),2):
        cid = roles[r["字段"]]
        scale = r["缩放"].removesuffix("%")
        cfg = data["controls"][cid]["scales"][scale]
        budget = cfg["enhanced"].get("width",cfg["width"])
        require(budget==int(r["A4可用"]), "D2 样例行宽不符 "+str(number))
        examples.append(dict(control=cid, line=number, scale=int(scale), scene=r["场景"], difficulty=r["难度"],
                             turn=r["回合"], state=r["状态"], body=r["正文"], strike=r["正文划线"],
                             suffix=r["后缀"], score=r["分值"], suffix_px=int(r["A4后缀宽"]),
                             score_px=int(r["A4分值宽"]), shared_px=budget))
    data["profiles"] = profiles
    data["examples"] = examples
    data["summary"]["reference"] = dict(d1_keys=len(profiles), d1_titles=len(titles),d1_pairs=len(direct|conditional),
        d1_direct=len(direct),d1_conditional=len(conditional-direct), d1_two_lines=len(split), d2_examples=len(examples))
