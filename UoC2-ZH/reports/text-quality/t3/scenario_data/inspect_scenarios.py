"""T3 scenario_data。只读核对原版关卡、变体与日期消费。显式 --record 才更新本目录。"""
import argparse
from collections import Counter, defaultdict
import csv
from datetime import date, timedelta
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
GAME = Path("E:/Steam/steamapps/common/Unity of Command 2")
P = GAME / "_packages"
sys.path.insert(0, str(ZH.parent / "UoC2-phase1/vendor"))
import yaml

PINS = {
    ZH / "working/localization/chi/strings.yml": "226af4e7b4bd50500cd5938ecc3bef4487cae3a981916a720c6d4b3f13b47696",
    ZH / "reports/text-quality/t0/inventory.csv": "73043b03f6cfd158f8cbd45983b6eab37c776b8b97c15e1a7d7b238c05f48dce",
    ZH / "reports/layout-e1/branches.csv": "3bea1848cecc610a5087a116bb26f598e6ddde497e406db5aa26c7292d75f9f5",
    P / "base/localization/eng/scenario_data.yml": "12274eebf530e1c69dbd83524a5f2b256f329e7d296979795c4da3c29f88666c",
    P / "base/localization/ger/strings.yml": "12dcc8ac8e580bb775d352eb7191ed854a70a2fb9f5b6b978599b331cc54a35f",
    P / "base/localization/rus/strings.yml": "d61c33eb788389ccb907b17712418e847c9abae99b69d799c5d9d23cc30e34d2",
}
MODULES = {
    "state/campaign/campaign_info": "fd1f68d2018216c927d515ac6182c70c0f37b7fc603a42fc485e785031bbc1b5",
    "state/campaign/campaign_doc": "d2fc1b494bb1c7f1a6a32cde44702d3bd61965fe9b01898ef9962816376d826c",
    "state/scenario/variant_serialization": "2959464a8ff5cc7aee0bc7986e616f5bac4d4f7f212506735d6b296ea1dc6846",
    "state/scenario/scenario_data_validation": "8a7ff3ebda00baeb7df25beec6318ac90c7618dc218757f90c12814d1b2c925f",
    "state/scenario/scenario": "c6f4556f1e36a469c33a971240f011df8017584c1f8a04aea98648d8f293cc5f",
    "state/game/game": "5786c31e62d79e3f9096ecaf7bbbe1ef0826911204aa3e8f8e7f7fed7af40e21",
    "state/gamelike/gamelike": "2ae78af74197e82aa7affc05792e5be85bc0b52475dc0b0169d9719188ec34b7",
    "state/proxy/game_proxy": "ab385050ab961f0f690c3e329fc26599080e9355439bc2ecbd9a8253b479f6dd",
    "game_world/ctrl": "627bfd2875afd01e7ae9e1239d377fbf8fd9db24eed02541ecdc1ab37cb2fee9",
    "main_screen/ctrl": "2c9d333e4ed578b5bd648ec9653571cbc5674abe7aa82ff5ff469afcb3b53584",
    "main_screen/campaign_ctrl": "9ac7f7c256c3ac5861618c5b7fcdad0b5891af1341343dacfd45349a46f3c56d",
    "main_screen/campaign_view": "e366ea265391e805cffff34efcf8acacfc234b41d171a559d96df923ce1eb111",
}
DATA_HASH = "ac0bc949801f70a21a69df64c08537429d50e957c72f57dbc4b422d79659863c"
MONTHS = "January February March April May June July August September October November December".split()
MISMATCH = {6863,6874,6881,6911,6921,6954,6962,6967,6987,7022,7069}
CHANGED = {7138,7202,7220,7222,7298,7382,7387}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def yml(path):
    return yaml.load(path.read_bytes(), Loader=yaml.CSafeLoader)


def table(path):
    with (ZH / path).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def verify_inputs():
    check(sys.version_info[:2] == (3, 14), "要求 CPython 3.14")
    check(re.search(r'"buildid"\s+"25892462"',
                    (GAME.parents[1]/"appmanifest_809230.acf").read_text("utf8")), "游戏版本变化")
    for path, digest in PINS.items():
        check(sha256(path.read_bytes()).hexdigest() == digest, path)
    owners = sorted(o for o in P.glob("*/data/*/*.usc") if (o/"scenarios").exists())
    paths = []
    for o in owners:
        if (o/"locale.yml").is_file():
            paths.append(o/"locale.yml")
        for f in o.glob("scenarios/*/locale.yml"):
            for d in [f.parent, *f.parent.glob("variants/*")]:
                for name in ("locale.yml", "main.yml", "objectives.yml", "deleted_entities.yml"):
                    if (d/name).is_file():
                        paths.append(d/name)
    inventory = "".join(f"{p.relative_to(P).as_posix()} {sha256(p.read_bytes()).hexdigest()}\n"
                        for p in sorted(paths))
    check(len(paths) == 1236 and sha256(inventory.encode()).hexdigest() == DATA_HASH, "原版配置变化")
    return owners


def methods():
    """限定原生代码对象和命名空间，不载入游戏模块。"""
    modules = {}
    for key, digest in MODULES.items():
        data = (GAME/"lib/uoc2"/(key+".pyc")).read_bytes()
        check(data[:4] == MAGIC_NUMBER and sha256(data).hexdigest() == digest, key)
        modules[key] = data

    def walk(c):
        yield c
        for sub in c.co_consts:
            if isinstance(sub, CodeType):
                yield from walk(sub)

    def func(key, name, **scope):
        m = marshal.loads(modules["state/"+key][16:])
        c, = [x for x in walk(m) if x.co_qualname == name]
        return FunctionType(c, dict(__builtins__={}, **scope))

    return NS(load=func("scenario/variant_serialization", "VariantSerialization.load_yaml",
                        variant_main_schema=None, _entity_filenames={"objectives.yml":"objectives"}, set=set),
              copy_fields=func("scenario/scenario_data_validation", "find_fields_to_copy", set=set, map=map, str=str),
              info=func("campaign/campaign_info", "ScenarioInfo.__init__"),
              briefing=func("campaign/campaign_info", "BriefingInfo.__init__"),
              turn_date=func("proxy/game_proxy", "GameProxy.get_turn_date", min=min, timedelta=timedelta))


def elements():
    working = yml(ZH/"working/localization/chi/strings.yml")
    original = yml(P/"base/localization/eng/scenario_data.yml")
    ledger = {int(x["n"]):x for x in table("reports/text-quality/t0/inventory.csv")
              if x["module"] == "scenario_data"}
    all_rows = {int(x["n"]): x for x in table("reports/layout-e1/branches.csv")
                if x["n"].isdigit() and not x["branch"]}
    for n, row in all_rows.items():
        row["zh"] = working[row["key"]]
    check(set(ledger) == set(range(6838,7398)) and len(original) == 560, "T3 分配变化")
    check({n for n, r in ledger.items() if r["focus"]} == CHANGED, "变更范围变化")
    for n, item in ledger.items():
        r = all_rows[n]
        check(item["group"] == "T3" and item["protected"] == "0" and r["key"] == item["path"]
              and r["en"] == original[r["key"]] and r["module"] == "scenario_data", n)
    return all_rows


def display(n, row):
    en, zh = row["en"], row["zh"]
    if n < 6848:
        check(zh.removesuffix("年") == en and re.fullmatch(r"\d{4}(-\d\d)?", en), n)
        return en
    words = en.replace("Novemeber", "November").replace(",", "").replace(".", "").split()
    if not words[0].isalpha():
        words[0], words[1] = words[1], words[0]
    month, day, year = words
    value = date(int(year), MONTHS.index(month)+1, int(re.fullmatch(r"(\d+)(?:st|nd|rd|th)?", day)[1]))
    check(zh == f"{value.year}年{value.month}月{value.day}日", n)
    return value.isoformat()


class Source:
    def __init__(self, path):
        self.path = path

    def isfile(self, name):
        return (self.path/name).is_file()

    def load_yaml(self, name, validation_schema=None):
        check(name in {"main.yml","locale.yml","objectives.yml"}, name)
        return yml(self.path/name)


def inspect_one(owner, base, loc, keys, rows, fn):
    """使用原版文件的字段值。加载和校验框架用内存对象代替，记录关卡标记而不推断路径可达性。"""
    variant = loc != base
    if variant:
        deleted = loc/"deleted_entities.yml"
        context = NS(scenario_serialization=Source(base), variant_serialization=Source(loc),
                     deleted_entities=(yml(deleted) if deleted.is_file() else {}) or {}, for_game=True)
        def load(name):
            return fn.load(context, name, None)
    else:
        load = Source(loc).load_yaml
    main, locale = load("main.yml"), NS(**load("locale.yml"))
    check(locale.date == yml(base/"locale.yml")["date"] and
          locale.scenario_name == yml(base/"locale.yml")["scenario_name"], loc)
    info, briefing = NS(), NS()
    fn.info(info, owner.stem, locale, main["base_num_turns"], [], None, True)
    # 仅调用构造函数的字段路径，真实菜单是否选中该变体另论。
    scenario = NS(**{k:main[k] for k in fn.copy_fields(main)})
    check(scenario.start == yml(loc/"main.yml")["start"], loc)
    scenario.turn, scenario.locale = 1, locale
    scenario.campaign = NS(is_standalone=lambda: owner.parent.name == "scenarios")
    scenario._received_goodie_bag = None
    scenario.num_turns = main["base_num_turns"]
    fn.briefing(briefing, scenario)
    check(info.date_brief == briefing.date_brief == locale.date and
          info.scenario_name_brief == briefing.scenario_name_brief == locale.scenario_name, loc)
    title_n, date_n = keys[locale.scenario_name], keys[locale.date]
    label = display(date_n, rows[date_n])
    proxy = NS(_game=scenario)
    def turn(t):
        scenario.turn = t
        real = fn.turn_date(proxy)
        check(real == main["start"]+timedelta(days=(min(t,main["base_num_turns"])-1)*main["turn_len"]), loc)
        return real.isoformat()
    first = turn(1)
    last = turn(main["base_num_turns"])
    check(turn(main["base_num_turns"]+1) == last, loc)
    objectives = sorted({keys[s["name_brief"]] for s in (load("objectives.yml") or [])
                         if s.get("name_brief") in keys})
    return dict(title=title_n, date_n=date_n, owner=owner.stem, scenario=base.name,
                variant=loc.name if variant else "", source=loc.relative_to(P).as_posix(),
                label=label, start=main["start"].isoformat(), turn1=first, turn2=turn(2), last=last,
                mismatch=int(first != label), dispatch=keys.get(locale.dispatch,""),
                situation=keys.get(locale.situation,""), objectives=" ".join(map(str,objectives)))


def contexts(owners, rows, fn):
    keys = {row["key"]:n for n,row in rows.items()}
    scenes = []
    for owner in owners:
        root_locale = yml(owner/"locale.yml")
        if keys.get(root_locale["campaign_name"]) in range(6838,6843):
            title, day = keys[root_locale["campaign_name"]], keys[root_locale["date"]]
            label = display(day, rows[day])
            scenes.append(dict(title=title,date_n=day,owner=owner.stem,scenario="",variant="",
                               source=owner.relative_to(P).as_posix(),label=label,start="",turn1="",
                               turn2="",last="",mismatch=0,dispatch="",situation="",objectives=""))
        for file in sorted(owner.glob("scenarios/*/locale.yml")):
            for p in [file.parent, *sorted(file.parent.glob("variants/*"))]:
                scenes.append(inspect_one(owner,file.parent,p,keys,rows,fn))
    index = defaultdict(list)
    for r in scenes:
        index[r["title"]].append(r)
        index[r["date_n"]].append(r)
    check(len(scenes) == 416 and len(index)==560 and sum(bool(r["variant"]) for r in scenes)==108,
          "关卡覆盖变化")
    diff = [r for r in scenes if r["mismatch"]]
    check(len(diff)==14 and {r["date_n"] for r in diff}==MISMATCH, "日期差异变化")
    return scenes,index


def csv_bytes(rows):
    f = io.StringIO(newline="")
    writer = csv.DictWriter(f, fieldnames=list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode("utf-8-sig")


def output(filename, payload, record):
    path = HERE / filename
    if record:
        path.write_bytes(payload)
    check(path.read_bytes() == payload, "复算不符 " + filename)
    print(filename, sha256(payload).hexdigest())
# 只读核验同一术语在不同槽位中的关系。地图、目标和简报由其主责组裁定。
LINKS = {
    "第二战场": [309,372,720,731,7575,8905],
    "但泽": [7176,7439],
    "波兰走廊": [7412],
    "马特尔": [240,1856,6069,7464,8891],
    "加里宁": [125,1548,4378,4379,4638,5860,7836,7837,7862,7863,7868,7871],
    "哥特防线": [7222,7424,7556,7577],
    "沃尔图诺防线": [7382,7610],
    "守望莱茵": [24,445,759,7387,7611,7673,7674],
    "多瑙河守望": [7386,7701,9106],
    "罗尔河": [185,6364,6365,7427,7477,7559,7609,8922,8923],
    "鲁尔": [185,2267,6384,7129,7319,7400,7403,7535,7538,7581,8926,8927],
    "卡斯托尔诺耶": [5883,7384,7817],
    "雷奇察": [2221,6333,7220,7850],
    "奇袭巴库": [7138,9026],
    "出口商": [7202,7786],
    "波河平原": [7298,7445,7584],
    "海格力斯": [229,7224,7225,7637,7638],
    "科尔松-舍夫琴科夫斯基": [39,5938,7248,7741,7742,9112],
    "台风": [73,641,7374,7505,7510,7525],
    "莱罗斯": [4341,5987,7952,7953],
    "慕尼黑": [1807,6036,7283,7516],
    "突尼斯": [2577,6610,7358,7359,7368,7464,7663,8891,8894],
}
REVISIONS = {6840,7219,7232,7241,7283,7313,7319,7330}


def shared_checks(rows, index):
    for term, numbers in LINKS.items():
        for n in numbers:
            check(term in rows[n]["zh"].replace("\n",""), (n,term))
    originals = {n:rows[n]["en"] for n in (1206,5633)}
    check(set(originals.values()) == {"Danzig"} and
          rows[1206]["zh"] == rows[5633]["zh"] == "格但斯克","但泽原译变化")
    for title, obj in ((7176,5633), (7358,6069), (7368,6069), (7282,5860),
                       (7229,6364), (7229,6365), (7220,6333), (7384,5883), (7182,5882)):
        check(any(str(obj) in r["objectives"].split() for r in index[title]), (title,obj))
    coords = []
    for title,obj in ((7182,5882),(7384,5883)):
        target, = [t for t in yml(P/index[title][0]["source"]/"objectives.yml")
                   if t["name_brief"] == rows[obj]["key"]]
        coords.append(target["model"]["uv"])
    check(coords == [[340,163],[340,163]], "卡斯托尔诺耶名称坐标变化")
    check(6036 not in map(int,index[7283][0]["objectives"].split()), "慕尼黑目标变化")
    for n,t in ((7319,8926),(7330,8970)):
        check(rows[n]["zh"] in rows[t]["zh"],(n,t))
    de, ru = [yml(P/f"base/localization/{lang}/strings.yml") for lang in ("ger","rus")]
    for n,term in {7219:"Грозовая туча", 7232:"Импортер", 7283:"Операция",
                   7313:"из Римини", 7319:"Штурм Рурской области", 7330:"Штурм Севастополя"}.items():
        check(term in ru[rows[n]["key"]], n)
    check(de[rows[7232]["key"]] == "Importeur" and de[rows[7330]["key"]] == "Sturm auf Sewastopol",
          "德文旁证变化")


def findings(rows,index):
    manual = {}
    for filename in ("pilot.tsv", "titles.tsv"):
        data = csv.reader((HERE/filename).read_text("utf8").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE)
        for record in data:
            if not record:
                continue
            num, decision, note, *extra = record
            n = int(num)
            check(n in index and n not in manual and decision in {"保留","沿用","建议修改"}, num)
            result = dict(n=n, decision=decision, note=note,
                          method="沿用证据" if decision == "沿用" else "逐条复核")
            if decision == "建议修改":
                priority, text = extra
                check(priority in {"P1","P2","P3"} and text.strip() == text and text != rows[n]["zh"], n)
                result.update(priority=priority, text=text)
            else:
                check(not extra, n)
            manual[n] = result
        if filename == "pilot.tsv":
            check(len(manual)==30 and CHANGED | MISMATCH <= set(manual), "试审样本变化")
    check({n for n,r in manual.items() if "text" in r} == REVISIONS, "改译范围变化")
    result = []
    name_rules = 0
    for n in sorted(index):
        r = rows[n]
        uses = index[n]
        primary = uses[0]
        source = [f"原版 eng/scenario_data.yml:{r['origin_line']}",
                  f"contexts.csv #{n} {primary['owner']}/{primary['scenario'] or '战役'}"]
        if primary["scenario"]:
            source += [f"同关 #{primary['title']} 日期 #{primary['date_n']}，"
                       f"命令 #{primary['dispatch']} 态势 #{primary['situation']}"]
        if n in manual:
            item = manual[n]
            if n in MISMATCH:
                source.append(f"date-differences.csv #{n} 及 README.md 日期路径")
            if n in REVISIONS or n in {7176,7202,7222,7229,7282,7358,7379,7382,7387,7391}:
                source.append(f"README.md #{n}")
            if n == 7326:
                source.append("reports/scenario-titles-01.md #7326")
        elif 6848 <= n <= 7122:
            check(all(row["label"] == row["turn1"] for row in uses), n)
            spelling = "原文 Novemeber 按十一月解析。" if n == 7092 else ""
            note = f"{spelling}英中日期同为 {primary['label']}，与 {len(uses)} 个引用配置的首回合日期一致。"
            source.append("GameProxy.get_turn_date:195–197")
            item = dict(n=n,decision="保留",method="规则复核",note=note)
        else:
            name_rules += 1
            check(n >= 7123, n)
            # 此规则仅覆盖英中名称完全相符且每份配置都直接使用同名目标的短标题。
            matches = {p for p,t in rows.items() if t["module"] == "objectives" and
                       t["en"].casefold() == r["en"].casefold() and t["zh"] == r["zh"]}
            cities = sorted(p for p,t in rows.items() if t["module"] == "cities" and
                            t["en"].casefold() == r["en"].casefold() and t["zh"] == r["zh"])
            selected = set()
            for use in uses:
                present = matches & set(map(int,use["objectives"].split()))
                check(present, (n,use["source"]))
                selected.update(present)
            nums = "、".join(map(str,sorted(selected)))
            note = f"关名{r['zh']}与 {len(uses)} 个引用配置中的同名目标 #{nums} 英中对应。"
            source.append("目标 #" + nums)
            if cities:
                label = "、".join(map(str,cities))
                note += f"地图 #{label} 同译。"
                source.append("地图 #"+label)
            item = dict(n=n,decision="保留",method="规则复核",note=note)
        item["evidence"]="。".join(source)
        result.append(item)
    check(name_rules==30 and len(result)==560 and len({x["n"] for x in result})==560, "复核覆盖变化")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true",help="仅重写本目录两份 CSV 和 findings.jsonl")
    args = parser.parse_args()
    owners = verify_inputs()
    rows = elements()
    scenes,index = contexts(owners,rows,methods())
    shared_checks(rows,index)
    result = findings(rows,index)
    output("contexts.csv",csv_bytes(scenes),args.record)
    output("date-differences.csv",csv_bytes([s for s in scenes if s["mismatch"]]),args.record)
    output("findings.jsonl","".join(json.dumps(r,ensure_ascii=False)+"\n" for r in result).encode(),args.record)
    print("总计",len(result),Counter(r["decision"] for r in result),Counter(r["method"] for r in result))


if __name__ == "__main__":
    main()
