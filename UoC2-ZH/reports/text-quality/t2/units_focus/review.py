"""T2 部队 focus。复算原版引用，校验人工逐号裁定。默认只读。"""
import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
from hashlib import sha256
import io
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ZH = HERE.parents[3]
GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
PACKAGES = GAME / "_packages"
PINS = {
    "tools/unit_contexts_152.py": "cb2bbf029daabf4c781fa721b45bd1656291c48b86a2692b3509aebe5dac4ed1",
    "reports/text-quality/t0/inventory.csv": "73043b03f6cfd158f8cbd45983b6eab37c776b8b97c15e1a7d7b238c05f48dce",
    "working/localization/chi/strings.yml": "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    "reports/layout-e1/branches.csv": "3bea1848cecc610a5087a116bb26f598e6ddde497e406db5aa26c7292d75f9f5",
    "reports/director-integration/approved.csv": "47bb3685a88cc4cd2fc43bab71c74e18243f7d63112f325da6054a79bc105e34",
    "release/v1.5.3/后续版本待校对.csv": "98abc8206aed444fac9702e26cd757f6f84bc1d51dfe2be11c73b819e5e1c347",
    "reports/recheck-152/changes.csv": "bb74cb550c171b5475eac2c046a562bc2b06ace8e591d6ab4f5dc87e7b9cffec",
    "reports/v1.5.3-military.csv": "144a374790c1039af44690ca2be48de8e488a7b5879b9826a21e38fdea42abcf",
    "reports/v1.5.3-military.md": "dad6fa296e203407e317a7ac201d768e31e19b62ec76aeabb4b13ec2f8a5eaff",
    "base/localization/eng/units.yml": "f6516572531058cce46a87d0006de4874f4344513753bb20ddca79d527093a06",
    "base/localization/ger/strings.yml": "12dcc8ac8e580bb775d352eb7191ed854a70a2fb9f5b6b978599b331cc54a35f",
    "base/localization/rus/strings.yml": "d61c33eb788389ccb907b17712418e847c9abae99b69d799c5d9d23cc30e34d2",
}
OLD = [
    ("reports/v1.5.3-military.csv", "v1.5.3-rc.1"),
    ("reports/recheck-152/changes.csv", "复查译文"),
    ("reports/director-integration/approved.csv", "批准译文"),
    ("release/v1.5.3/后续版本待校对.csv", "暂定译文"),
]


def check(flag, msg):
    if not flag:
        raise ValueError(msg)


@lru_cache(None)
def read(name):
    data = ((PACKAGES if name.startswith("base/") else ZH) / name).read_bytes()
    check(sha256(data).hexdigest() == PINS[name], name + " 指纹变化")
    return data


def table(name):
    return csv.DictReader(io.StringIO(read(name).decode("utf-8-sig")))


read("tools/unit_contexts_152.py")
sys.path.insert(0, str(ZH / "tools"))
from unit_contexts_152 import collect, yaml


@lru_cache(None)
def data(path):
    return yaml.load((PACKAGES / path).read_bytes(), Loader=yaml.CSafeLoader)


def stamp(row):
    ref = dict(owner=row["owner"], id=row["unit_id"], type=row["type"], nationality=row["nationality"],
               field=row["field"], blue=row["blue_key"], src=row["source"])
    if row["kind"] != "catalogue":
        ref.update(scenario=row["scenario"], variant=row["variant"], kind=row["kind"],
                   start=row["date"], arrival=row["appearance_date"], turn=row["on_turn"],
                   name_src=row["name_source"], type_src=row["type_source"])
    if row["kind"] == "prepositioned":
        item, = [r for r in data(row["source"]) if (r.get("unit") or {}).get("id") == row["unit_id"]]
        ref.update(asset=item["type"], asset_id=item["id"], asset_turn=item.get("turn"))
    return {k: v for k, v in ref.items() if v is not None}


def contexts():
    manifest = (GAME.parents[1] / "appmanifest_809230.acf").read_text(encoding="utf8")
    check(re.search(r'"buildid"\s+"25892462"', manifest), "Build 变化")
    for name in PINS:
        read(name)
    focus = {int(r["n"]): r for r in table("reports/text-quality/t0/inventory.csv")
             if r["module"] == "units" and r["focus"]}
    check(Counter(r["focus"] for r in focus.values()) == {"变更":260, "暂译":17}, "范围变化")
    check(all(r["protected"] == "0" and r["group"] == "T2" for r in focus.values()), "保护或归组改变")
    zh = yaml.load(read("working/localization/chi/strings.yml"), Loader=yaml.CSafeLoader)
    en, de, ru = [yaml.load(read(f"base/localization/{key}"), Loader=yaml.CSafeLoader)
                  for key in ("eng/units.yml", "ger/strings.yml", "rus/strings.yml")]
    b = {int(r["n"]): r for r in table("reports/layout-e1/branches.csv") if r["module"] == "units"}
    check(set(b) == set(range(10364, 16806)), "E1 范围变化")
    entries = [dict(n=n, k=r["key"], module="units", en=en[r["key"]], text=zh[r["key"]])
               for n,r in b.items()]
    ctx = collect(GAME, entries=entries)
    check(len(ctx["packages"]) == 11, "缺原版包")
    by_id = defaultdict(set)
    by_zh = defaultdict(set)
    for n, u in ctx["units"].items():
        by_zh[u["chinese"]].add(n)
        for r in u["occurrences"] + u["catalogue"]:
            by_id[r["owner"], r["unit_id"]].add(n)
    old = {}
    for path, value in OLD:
        for row in table(path):
            n = int(row["序号"])
            if n not in focus:
                continue
            check(n not in old and row[value] == zh[focus[n]["path"]], f"旧裁定不对应 {n}")
            old[n] = f"{Path(path).name} #{n}" + (f" / {row['来源']}" if row.get("来源") else "")
    check(set(old) == set(focus), "历史记录不齐")
    docs = {}
    for n, row in sorted(focus.items()):
        u = ctx["units"][n]
        key = u["key"]
        check(key == row["path"] and en[key] == b[n]["en"], str(n))
        refs = []
        peers = set()
        for r in u["occurrences"] + u["catalogue"]:
            item = stamp(r)
            if item not in refs:
                refs.append(item)
            peers.update(by_id[r["owner"], r["unit_id"]])
        transfers = [dict(source=r["source"], before=r["old"], after=r["new"], rule=r["rule"])
                     for r in ctx["renames"] if key in (r["old"],r["new"])]
        docs[n] = dict(n=n, key=key, en=en[key], zh=zh[key], de=de.get(key), ru=ru.get(key),
                       line=b[n]["origin_line"], e1=b[n]["state"], prior=old[n],
                       status=u["status"], refs=refs, related_by_owner_id=sorted(peers-{n}),
                       same_zh=sorted(by_zh[zh[key]]-{n}), transfers=transfers)
    check(Counter(d["status"] for d in docs.values()) == {"documented_scenario":239, "catalogue_only":38},
          "引用状态变化")
    first = docs[15805]["refs"][0]
    check((first["id"], first["asset"], first["asset_turn"]) == (511, "lci", 1), "勒罗斯 #511 预置变化")
    check(first["kind"] == "prepositioned" and "arrival" not in first and
          first["start"] == "1943-11-12" and first["scenario"] == "unternehmen_taifun", "预置日期变化")
    for n, peers in {10378:[10377], 11059:[16470], 11482:[11484,11490], 12478:[12481],
                     14101:[16261], 14115:[16262], 14706:[14705], 15446:[11519], 15447:[12493],
                     15488:[16510], 15803:[15731], 16789:[12561,16796], 16800:[15397]}.items():
        nearby = []
        for peer in peers:
            u = ctx["units"][peer]
            refs = u["occurrences"] + u["catalogue"]
            nearby.append(dict(n=peer, en=u["english"], zh=u["chinese"],
                               citations=[stamp(r) for r in refs[:1] + refs[-1:]] if refs else []))
        docs[n]["other_keys"] = nearby
    before = docs[15488]["other_keys"][0]["citations"][0]
    after = docs[15488]["refs"][0]
    check((before["arrival"], before["id"], after["arrival"], after["id"])
          == ("1944-06-23", 490, "1944-07-05", 600) and before["type"] == after["type"],
          "贝尔根先后次序或类型变化")
    check(12561 in docs[16789]["related_by_owner_id"] and 15397 in docs[16800]["related_by_owner_id"],
          "长短名对照变化")
    check(docs[15791]["en"] == docs[15791]["de"] == "IV./LLStR" and
          docs[15791]["ru"] == docs[15730]["ru"] == "II./LLStR", "机降突击团营号变化")
    for n, pos in ((14647, [41,32]), (14648, [52,49])):
        r = docs[n]["refs"][0]
        unit, = [s for s in data(r["src"]) if s["id"] == r["id"]]
        check(unit["uv"] == pos and unit["hq_id"] == 12 and r["scenario"] == "herkules",
              "马耳他营级记录变化")
    return docs


def rule(n, d):
    """仅验证已检查过的 62 个番号，模型、编组、国家、年代和尾注不匹配即失败。"""
    en = d["en"]
    refs = d["refs"]
    types = {r["type"] for r in refs}
    nations = {r["nationality"] for r in refs}
    dates = {r["start"][:4] for r in refs if r.get("start")}
    locations = {r["scenario"] for r in refs if r.get("scenario")}
    if n in {10472,10751,10873,11297,11367,11736,11981,12140,12204,12263,12324,12403,
             12630,12815,12912,12964,13075,13350,13411,13435,13575,13813,14187,14441,14655,14820}:
        num, = re.fullmatch(r"(\d+)\. DP", en).groups()
        check(types == {"pol_inf_39"} and dates <= {"1939"} and nations == {"polish"}, n)
        expect = f"波兰第{num}步兵师"
        note = f"DP 与波军普通步兵型一致，保留第{num}师和波兰国别。与 DPG 山地师、驻法 DIP 分开。"
    elif n in {13171,13568,13913,14184,14437,14653}:
        num, = re.fullmatch(r"(\d+)\. DIC", en).groups()
        check(types == {"fr_col_40"} and dates <= {"1940"} and nations == {"french"}, n)
        expect = f"第{num}殖民地步兵师"
        note = f"法军殖民地模型与 DIC 一致，保留第{num}师及殖民地步兵限定，区别于 DLI 轻装步兵师。"
    elif n in {11284,11285,11286,13458,13459,13460}:
        num, suffix = re.fullmatch(r"(18|46)A rem ([bcd])", en).groups()
        check(types == {"sov_a_inf_dlc4"} and locations == {"yerevan"} and dates == {"1943"}
              and d["de"] == f"{num}A Reste {suffix}" and d["ru"].endswith(f"({suffix})"), n)
        expect = f"第{num}集团军残部（{suffix}）"
        note = f"埃里温架空线第{num}集团军残部，Reste 与 rem 一致。分队 {suffix} 与同组其他字母分立。"
    elif n in range(15406,15418):
        num, = re.fullmatch(r"Fjg-Reg\. (\d+)", en).groups()
        check(types <= {"ger_fsjg_dlc10","ger_wfsjg_dlc10"} and nations == {"german"}
              and dates <= {"1944","1945"} and locations <= {"wal","st_vith","portugal"}, n)
        expect = f"第{num}空降猎兵团"
        note = f"德军 Fjg-Reg. 第{num}团，原名有 Reg.，级别明确。按剧本保留团号，不套用 FJg 的师级解释。"
    elif n in {15714,15715,15716,15717,15727,15728,15729,15730,15799,15800,15801,15802}:
        roman, kind, reg = re.fullmatch(r"(I{1,3})\./(FjR|LLStR) ?([123]?)", en).groups()
        check(types == {"ger_fsjg_40"} and dates == {"1941"} and locations == {"merkur"}
              and d["de"] == en == d["ru"] and bool(reg) == (kind == "FjR"), n)
        prefix = f"第{reg}空降猎兵团" if reg else "机降突击团"
        expect = f"{prefix}第{len(roman)}营"
        note = f"水星行动英德俄一致，{roman} 是{prefix}的第{len(roman)}营。保留上下级顺序，不由伞兵模型改团名。"
    else:
        raise ValueError(f"缺少人工裁定 {n}")
    check(d["zh"] == expect and not d["transfers"] and types and refs, n)
    if d["status"] == "catalogue_only":
        note += "只见名册，未验证部署。"
    if d["same_zh"]:
        note += "另见同译键 " + "、".join(map(str, d["same_zh"])) + "，不据此认定同一实体。"
    return note


def load_notes(docs):
    out = {}
    files = ("pilot.tsv", "review.tsv")
    for path in files:
        count = 0
        for row in csv.reader((HERE / path).read_text(encoding="utf8").splitlines(), delimiter="\t",
                              quoting=csv.QUOTE_NONE):
            if not row:
                continue
            num, decision, note, *extra = row
            n = int(num)
            check(n not in out and n in docs, num)
            check(decision in {"保留","建议修改","待补证","沿用"} and note and len(note) >= 15, num)
            method = {"待补证":"待补证","沿用":"沿用证据"}.get(decision,"逐条复核")
            d = docs[n]
            ref = d["refs"][0]
            root = Path(ref["owner"]).stem
            loc = f"{root}/{ref.get('scenario', '名册')}#{ref['id']}"
            when = ref.get("arrival") or ref.get("start")
            if when:
                loc += (" " if ref.get("arrival") else " 开局 ") + when
            loc += " " + ref["type"]
            source = f"原版 eng/units.yml:{d['line']}，{loc}。contexts.jsonl #{n}，{d['prior']}"
            if n in {11482, 12478, 12482, 12576, 12577, 14101, 14115, 14647, 14648,
                     14931, 15488, 15791, 15805, 16547, 16789}:
                source += f"，README.md #{n}"
            item = dict(n=n, decision=decision, note=note, evidence=source, method=method)
            if decision == "建议修改":
                priority, text = extra
                check(priority in {"P1","P2","P3"} and text != d["zh"] and text.strip() == text, num)
                item.update(priority=priority, text=text)
            else:
                check(not extra, num)
            out[n] = item
            count += 1
        if path == files[0]:
            check(count == 28, "试审数量变化")
    missing = sorted(set(docs) - set(out))
    check(len(missing) == 62, "规则组数量变化")
    for n in missing:
        d = docs[n]
        ref = d["refs"][0]
        loc = f"{Path(ref['owner']).stem}/{ref.get('scenario', '名册')}#{ref['id']} {ref['type']}"
        out[n] = dict(n=n, decision="保留", method="规则复核", note=rule(n, d),
                      evidence=f"原版 eng/units.yml:{d['line']}，{loc}。contexts.jsonl #{n}，{d['prior']}")
    check(set(out) == set(docs), sorted(set(docs)-set(out)))
    check({n for n,v in out.items() if v["decision"]=="建议修改"} == {12482,15488,15805,16789},
          "改译范围变化")
    check({n for n,v in out.items() if v["decision"]=="待补证"} ==
          {n for n,d in docs.items() if d["prior"].startswith("后续版本待校对") and n != 15805}
          | {11482}, "未决范围变化")
    return out


def verify(path, rows, record):
    payload = "".join(json.dumps(rows[n], ensure_ascii=False) + "\n" for n in sorted(rows)).encode("utf8")
    if record:
        (HERE / path).write_bytes(payload)
    check((HERE / path).read_bytes() == payload, "复算不符 " + path)
    print(path, len(rows), sha256(payload).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true", help="仅重建本目录两份 jsonl")
    args = parser.parse_args()
    docs = contexts()
    findings = load_notes(docs)
    verify("contexts.jsonl", docs, args.record)
    verify("findings.jsonl", findings, args.record)
    print(Counter(i["decision"] for i in findings.values()))


if __name__ == "__main__":
    main()
