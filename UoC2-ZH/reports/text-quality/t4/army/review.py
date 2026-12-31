"""T4 army_text。默认只读，核对原版司令部沿革调用及人工建议。"""
import argparse
from collections import Counter, defaultdict
import csv
from hashlib import sha256
from importlib.util import MAGIC_NUMBER
import io
import json
import marshal
from pathlib import Path
import re
import sys
from types import CodeType, FunctionType, SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
ZH = HERE.parents[3]
P = Path("E:/Steam/steamapps/common/Unity of Command 2/_packages")
T = ZH / "reports/text-quality"
sys.path.insert(0,str(ZH.parent / "UoC2-phase1/vendor"))
import yaml

EN = P / "base/localization/eng/army_text.yml"
UI = P / "base/config/ui/yml/army_text.yml"
ZH_FILE = ZH / "working/localization/chi/strings.yml"
T0 = T / "t0/inventory.csv"
T2 = T / "t2/proposals.csv"
T3 = T / "t3/scenario_data/contexts.csv"
E1 = ZH / "reports/layout-e1/branches.csv"
BIND = E1.with_name("bindings.csv")
PINS = {
    EN:"c2228ce08e4a6cb98cb8daed29334e40b3ec4abcabea3b58ad3609fd6abb27c9",
    UI:"a387e52843cf1f7edbd6b379e9706e94a3c310886b78b89b2a7b47b4eef0722c",
    ZH_FILE:"226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    T0:"73043b03f6cfd158f8cbd45983b6eab37c776b8b97c15e1a7d7b238c05f48dce",
    T2:"f6fd249968102c62662ef437e5d19c98aef63bb693ede5a7571e30c3fe46834a",
    T3:"d26ab39defe329eb859a4bd0f660afcc502eab555717e38744d8301da8cc3745",
    E1:"3bea1848cecc610a5087a116bb26f598e6ddde497e406db5aa26c7292d75f9f5",
    BIND:"c795792adde40f97cb6bcb5f125fb91127dfa6775c5c5cfc2a345c2728d50bfa",
}
PYC = {
    "state/campaign/campaign":"0c0c6fb770af899705b8378877f33c5520a979985d9df353d88562c6068ad560",
    "state/campaign/campaign_doc":"d2fc1b494bb1c7f1a6a32cde44702d3bd61965fe9b01898ef9962816376d826c",
    "main_screen/campaign_ctrl":"9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
}
HASH = "5dd84d52eb9bc7a80cf21524542a99221e1ae26bfc32f527073bbfd18537fe03"
SAMPLES = {128,129,135,155}


def check(test,msg):
    if not test:
        raise ValueError(msg)


def y(path):
    return yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader)


def tab(path):
    with path.open(encoding="utf-8-sig",newline="") as file:
        return list(csv.DictReader(file))


def verify():
    check(sys.version_info[:2] == (3,14),"需要 Python 3.14")
    check(re.search(r'"buildid"\s+"25892462"',(P.parents[2]/"appmanifest_809230.acf").read_text("utf8")),
          "Build 已变化")
    for path,digest in PINS.items():
        check(sha256(path.read_bytes()).hexdigest()==digest, path)
    paths = []
    owners = sorted(P.glob("*/data/campaigns/*.usc"))
    for p in owners:
        paths.extend([p/"main.yml",p/"hqs.yml",p/"locale.yml"])
        for glob in ("scenarios/**/hqs.yml","scenarios/**/deleted_entities.yml","cinematics/**/*.yml"):
            paths.extend(p.glob(glob))
    digest = "".join(f"{p.relative_to(P).as_posix()} {sha256(p.read_bytes()).hexdigest()}\n" for p in sorted(paths))
    check(len(paths)==568 and sha256(digest.encode()).hexdigest()==HASH, "战役配置变化")
    return owners


def function(module,qualname,**scope):
    def codes(c):
        yield c
        for nested in c.co_consts:
            if isinstance(nested,CodeType):
                yield from codes(nested)
    data = (P.parent/"lib/uoc2"/(module+".pyc")).read_bytes()
    check(sha256(data).hexdigest()==PYC[module] and data[:4]==MAGIC_NUMBER,module)
    code, = [c for c in codes(marshal.loads(data[16:])) if c.co_qualname==qualname]
    return FunctionType(code,{"__builtins__":{},**scope})


class EndOfText(Exception):
    pass


def end(_):
    raise EndOfText


def reader(working):
    template = y(UI)["children"][0]
    slots = [node["name"] for node in template["children"] if node["type"]=="multiline"]
    check(slots==[f"notes_{i}" for i in range(1,6)],"槽位变化")
    prefix = function("state/campaign/campaign","Campaign.get_campaign_hq_in")
    rename = function("state/campaign/campaign_doc","CampaignDoc.get_hq_renames")
    locale = NS(has_str_id=working.__contains__,get=working.__getitem__)
    def simulate(owner,chains,hid):
        doc = NS(hq_renames=chains)
        doc.get_hq_renames = lambda ident: rename(doc,ident)
        camp = NS(campaign_id=owner,campaign_doc=doc)
        camp.get_campaign_hq_in = lambda ident: prefix(camp,ident)
        nodes = {name:NS(name=name,text=None) for name in slots}
        nodes["content"] = NS(children=list(nodes.values()))
        def editor(filename):
            check(filename=="army_text.yml",filename)
            return NS(find=lambda **kw:nodes[kw["name"]])
        fn = function("main_screen/campaign_ctrl","CampaignCtrl._create_army_text",
                      app=NS(locale=locale),range=range,YAMLEdit=editor)
        try:
            fn(NS(campaign=camp,_hq_in_str=end),NS(id=hid))
        except EndOfText:
            key = prefix(camp,hid)
            result = {}
            for node in nodes["content"].children:
                label = f"id_hq_army_text_{key}_{node.name[-1]}"
                if node.text is None:
                    check(label not in working,label)
                    continue
                check(node.text==working[label],label)
                result[node.name] = label
            return key,result
        raise ValueError("未在取词后停止")
    return simulate


def hqs(loc):
    source = P/loc["source"]
    base = source.parents[1] if loc["variant"] else source
    values = {q["id"]:q for q in y(base/"hqs.yml") or []}
    if source!=base:
        deleted = source/"deleted_entities.yml"
        if deleted.exists():
            for h in (y(deleted) or {}).get("hqs",[]):
                values.pop(h,None)
        if (source/"hqs.yml").exists():
            values.update({q["id"]:q for q in y(source/"hqs.yml") or []})
    return values


def links(owners):
    working = y(ZH_FILE)
    original = y(EN)
    ids = {r["key"]:int(r["n"]) for r in tab(E1) if r["n"].isdigit() and not r["branch"]}
    inventory = {int(r["n"]):r for r in tab(T0) if r["module"]=="army_text"}
    check(set(inventory)==set(range(21,195)) and len(original)==174,"序号变化")
    check({n for n,x in inventory.items() if x["protected"]=="1"}==SAMPLES,"保护确认样本变化")
    bound = {r["key"]:r for r in tab(BIND) if r["key"] in original}
    check(set(bound)==set(original),"控件定位变化")
    group = defaultdict(list)
    for key in original:
        n = ids[key]
        check(inventory[n]["path"]==key,n)
        group[key.removeprefix("id_hq_army_text_").rsplit("_",1)[0]].append(n)
    scenes = tab(T3)
    lookup = reader(working)
    found = defaultdict(list)
    usages = []
    t2 = {int(r["n"]):r["text"] for r in tab(T2)}
    for p in owners:
        owner = p.stem
        header = y(p/"main.yml")
        docket = {r["id"]:r for r in y(p/"hqs.yml") or []}
        caption_ids = set()
        for file in p.glob("cinematics/**/*.yml"):
            for match in re.findall(r"\bid_[A-Za-z_0-9]+",file.read_text("utf8")):
                if match in ids and 581<=ids[match]<=787:
                    caption_ids.add(ids[match])
        scenario_rows = [(rec,hqs(rec)) for rec in scenes if rec["scenario"]
                         and rec["source"].startswith(p.relative_to(P).as_posix()+"/scenarios/")]
        for hid in sorted(set(header["persistent_hqs"])):
            base,labels = lookup(owner,header["hq_renames"],hid)
            check(labels and base in group,(owner,hid,base))
            locs = []
            for rec,hmap in scenario_rows:
                if hid not in hmap:
                    continue
                h = hmap[hid]
                general = h.get("general") or ""
                person = ids.get("id_"+general+"_full")
                usages.append(dict(prefix=base,hq=hid,source=rec["source"],title=rec["title"],
                                   date_n=rec["date_n"],label=rec["label"],start=rec["start"],
                                   dispatch=rec["dispatch"],situation=rec["situation"],persistent=h.get("persistent"),
                                   general=general,person=person or ""))
                locs.append(len(usages))
            record = docket[hid]
            labels_hq = [ids.get(record.get(field)) for field in ("name_brief","name_full","name_super_brief")]
            associated = {n:t2[n] for n in labels_hq if n in t2}
            for slot,key in labels.items():
                check(bound[key]["control"]=="army_text#"+slot,(key,slot))
                found[key].append(dict(campaign=owner,hq=hid,hq_keys=labels_hq,t2=associated,
                                       scene_rows=locs,cinematic=sorted(caption_ids)))
    check(set(found)==set(original), ("调用缺口",set(original)-set(found)))
    yaml_lines=EN.read_text("utf8").splitlines()
    docs = {}
    for n, meta in inventory.items():
        key = meta["path"]
        base = key.removeprefix("id_hq_army_text_").rsplit("_",1)[0]
        docs[n]=dict(n=n,key=key,source_line=next(j for j,line in enumerate(yaml_lines,1)
                         if line.startswith(key+":")),en=original[key],zh=working[key],focus=meta["focus"],
                     control=bound[key]["control"],block=sorted(group[base]),links=found[key])
    return docs,usages


def encode_json(rows):
    return "".join(json.dumps(x,ensure_ascii=False)+"\n" for x in rows).encode("utf8")


def encode_csv(rows):
    buf=io.StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=["row",*rows[0]],lineterminator="\n")
    writer.writeheader()
    writer.writerows(dict(row=i,**r) for i,r in enumerate(rows,1))
    return buf.getvalue().encode("utf-8-sig")


def compare(name, data, record):
    path = HERE/name
    if record:
        path.write_bytes(data)
    check(path.read_bytes()==data,"复算不一致 "+name)
    print(name,sha256(data).hexdigest())


def final(docs):
    pilot=[json.loads(line) for line in (HERE/"pilot.jsonl").read_text("utf8").splitlines()]
    by_id={row["n"]:row for row in pilot}
    check(len(by_id)==len(pilot)==30 and set(by_id)=={21,116,190}|{n for n,d in docs.items() if d["focus"]},"试审范围")
    with (HERE/"decisions.tsv").open(encoding="utf8",newline="") as f:
        decisions=list(csv.DictReader(f,delimiter="\t"))
    seen=set()
    for row in decisions:
        n=int(row["n"])
        check(n in docs and n not in seen,n)
        seen.add(n)
        f=row["flag"]
        check(f in (None,"!","?","P1","P2","P3"),n)
        decision={None:"保留","!":"保护样本","?":"待补证"}.get(f,"建议修改")
        method=decision if f in ("!","?") else "逐条复核"
        item=dict(n=n,decision=decision,method=method,note=row["note"],
                  evidence=f'contexts.jsonl #{n}，'+row["evidence"])
        if row["text"]:
            item.update(priority=f,text=row["text"].replace("|","\n")+"\n")
        by_id[n]=item
    check(seen & {row["n"] for row in pilot}=={22,42,44,73,115,117,190},"试审修订范围")
    check(set(by_id)==set(docs),"缺项")
    check({n for n,r in by_id.items() if r["decision"]=="保护样本"}==SAMPLES,"保护项")
    check({n for n,r in by_id.items() if r["decision"]=="待补证"}=={60,117},"未决项")
    for n,d in docs.items():
        r=by_id[n]
        base={"n","decision","method","note","evidence"}
        change=r["decision"]=="建议修改"
        check(set(r)==(base|{"priority","text"} if change else base),n)
        check(r["note"] and r["evidence"].startswith(f"contexts.jsonl #{n}，"),n)
        if change:
            value=r["text"]
            check(r["priority"] in ("P1","P2","P3") and n not in SAMPLES,n)
            check(value!=d["zh"] and value.endswith("\n") and "\r" not in value,n)
            check(value.count("\n")==d["zh"].count("\n"),(n,value.count("\n"),d["zh"].count("\n")))
            check(all(v and v==v.strip() for v in value.splitlines()),n)
            check(not re.search(r"[{}]|%[sdif]|\ufffd|\|",value+d["zh"]),n)
    return [by_id[n] for n in sorted(docs)]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true",help="在本目录重建三份派生文件")
    args=parser.parse_args()
    owners=verify()
    docs,usages=links(owners)
    rows=final(docs)
    compare("contexts.jsonl",encode_json(docs.values()),args.record)
    compare("scenes.csv",encode_csv(usages),args.record)
    compare("findings.jsonl",encode_json(rows),args.record)
    print(len(owners),"campaigns",len({t["key"].rsplit("_",1)[0] for t in docs.values()}),"blocks",
          len({(link["campaign"],link["hq"]) for d in docs.values() for link in d["links"]}),"HQs",len(usages),"links")
    print(len(rows),Counter(x["decision"] for x in rows),Counter(x.get("priority") for x in rows))


if __name__=="__main__":
    main()
