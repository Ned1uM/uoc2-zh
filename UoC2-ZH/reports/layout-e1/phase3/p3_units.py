"""D1 titles, type subtitles and unit status rows at the three requested scales."""

from collections import Counter, defaultdict
import csv
from ctypes import byref, c_int
from functools import cache
from io import StringIO
import json

from p3_shared import LANG, PROFILES, SCALES, STUDY, pinned, require, yaml
import p3_unit_corpus
import p3_unit_rows


SHEET = "lib/uoc2/common/sheets/unit_sheet.pyc"
WORLD = "lib/uoc2/game_world/ctrl.pyc"
DRAW = "lib/tools/draw.pyc"
STAGE = "stage2/"
A7 = STAGE+"d1-a7.json"
POSITIONS = STAGE+"d1-a7-positions.csv"
PAIRS = STAGE+"d1-a7-candidate-pairs.csv"
A4 = "d2/a4/a4.json"
FROZEN = "rc11/acceptance.json"
D1_INPUTS = {
    A7:"546eccb5ffbbe180927c7900e87cccfa6cd912a2e726bd0070c44fe29fb96230",
    A4:"eb76ef3ce05b50f6c495fb0956d4dca7bc6fbbe5ec4b3d44d575ed6acb47a7ea",
    FROZEN:"27e8823d4d833da714803fbda2887b336a589fba140bfc10583c7313f8c5f796",
}


def archive(env):
    reports = {name:json.loads(pinned(STUDY/name,digest)) for name,digest in D1_INPUTS.items()}
    a7, a4, rc11 = (reports[name] for name in (A7,A4,FROZEN))
    require(a7["build"] == rc11["build"] == 25892462 and rc11["a4_report_sha256"] == D1_INPUTS[A4],
            "D1 历史验收输入指纹不一致")
    require(rc11["base_zip_sha256"] == "11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217"
            and rc11["candidate_zip_sha256"] == "96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90",
            "D1 验收使用了另一套配套包")

    def read_csv(name):
        raw = pinned(STUDY/name,a7["artifacts"][name.removeprefix(STAGE)])
        return list(csv.DictReader(StringIO(raw.decode("utf-8"),newline="")))

    indexed = env.profiles["d1_by_key"]
    frozen_rows = read_csv(PAIRS)
    positions = {int(r["n"]):r for r in read_csv(POSITIONS)}
    pairs = set()
    direct = set()
    for row in frozen_rows:
        key, design_id = row["key"], int(row["test_n"])
        profile = indexed[key]
        require(profile["id"] == design_id and profile["first"]+profile["second"] == row["title"] == env.tr(key,"base")
                and all(profile[k] == row[k] for k in ("direct","conditional")) and design_id in positions,
                "D1 设计、实际中文或锁定配对表变化 "+key)
        direct.update((design_id,kind) for kind in row["direct"].split())
        pairs.update((design_id,kind) for kind in (row["direct"]+" "+row["conditional"]).split())
    titles = {int(row["test_n"]) for row in frozen_rows}
    require((len(frozen_rows),len(titles),len(direct),len(pairs)) == (6399,5412,9331,10631), "D1 冻结配对数量变化")
    for scale in SCALES:
        tag = str(scale)
        reference = a4["d1"]["scales"][tag]
        require(reference["titles"] == rc11["scales"][tag]["titles"] == len(titles)
                and reference["pairs"] == rc11["scales"][tag]["pairs"] == len(pairs), "D1 冻结规模与验收不一致")
    return indexed, positions, a4["d1"], {
        "frozen_keys":len(frozen_rows), "frozen_titles":len(titles), "frozen_pairs":len(pairs),
        "frozen_direct_pairs":len(direct), "frozen_conditional_pairs":len(pairs-direct),
        "pins":D1_INPUTS | {key:a7["artifacts"][key.removeprefix(STAGE)] for key in (PAIRS,POSITIONS)},
    }


def _viewport(scale, style, historical):
    image_x,image_y = style["image"]
    view_x,view_y = style["outer_window"]
    width,height = style["canvas"]
    bounds = [0,0,min(view_x*width//image_x,width),min(view_y*height//image_y,height)]
    known = next((c["outer"] for c in historical["reinforcement"]["cases"]
                  if c["outer"]["requested_scale_percent"] == scale),None)
    if known:
        require(bounds == known["image_visible_source_bounds"] and known["viewport_covers_title_strip"],
                "在途外窗与已测源画布的交集变化")
    return dict(canvas=[width,height], image=[image_x,image_y], viewport=[view_x,view_y], source_bounds=bounds)


class Bounds:
    def __init__(self,env,border,historical):
        self.env,self.border,self.historical = env,border,historical
        self.glyph = cache(self._glyph)

    def _glyph(self,file,px,char):
        raster = self.env.raster
        face = raster.handle(file,px)
        left,advance = c_int(),c_int()
        raster.ttf.TTF_GlyphMetrics(face,ord(char),byref(left),None,None,None,byref(advance))
        return left.value,advance.value

    def measure(self,control,scale,texts):
        env = self.env
        metrics = {}
        styles = env.style(control,scale)
        internal = styles["scale_applied"]
        for profile in PROFILES:
            text = texts[profile]
            if text is None or any(c in text for c in "\r\n\0"):
                metrics[profile] = dict(text=text,used=None,limit=None,status="缺词典值或含不适合单行测量的字符")
                continue
            style = env.style(control,scale,profile == "enhanced")
            file,px = env.face(control,scale,profile)
            anchor_x,anchor_y = style["anchor"]
            limit = anchor_x-int(self.border*internal/100)
            advance = env.pxwidth(control,scale,profile,text)
            bearing = self.glyph(file,px,text[0])[0] if text else 0
            painted = advance
            if bearing < 0:
                # Scratch._render_text:157–171 prepends one space and compensates its advance.
                painted = env.pxwidth(control,scale,profile," "+text)-bearing-self.glyph(file,px," ")[1]
            metrics[profile] = dict(text=text,used=painted,limit=limit,advance=advance,
                                    prefixed_space=bearing < 0,anchor=[anchor_x,anchor_y],font=file,font_px=px,
                                    limit_basis="右锚至左内边框，未扣模型、徽章、同区文字，也不是墨迹测量")
        meta = dict(scale_applied=internal)
        if control.startswith("sheet:enroute_unit#"):
            meta["viewport"] = _viewport(scale,styles,self.historical)
        return metrics,meta


def _ink(record, profile, position, historical):
    scale = record["scale_applied"]
    evidence = historical["scales"][str(scale)]
    m = record["metrics"]["enhanced"]
    m["design_id"] = profile["id"]
    m["lines"] = [profile["first"]]+([profile["second"]] if profile["second"] else [])
    m["ink_review"] = {k:int(position[f"{k}_{scale}"]) for k in ("top","bottom","frame","subtitle","marker","hits","pixels")}
    m["ink_review"]["scope"] = "Alpha 7 按同中文标题、既定配对和不透明像素阈值记录的最紧包络"
    if all(p["frozen"] for p in record["paired_types"]) and record["paired_types"]:
        m["frozen_pair_check"] = dict(count=len(record["paired_types"]),
                                      subtitle_gap_floor=evidence["subtitle_gap"],
                                      scope="正式验收群的实际像素下界，非逐对重算")


def _labels(env, data, confirmed, indexed, positions, bounds, counts):
    for panel in ("unit","enroute_unit"):
        title = f"sheet:{panel}#unit_font"
        subtitle = f"sheet:{panel}#unit_type_font"
        panel_label = "普通部队" if panel == "unit" else "在途部队"
        for key in sorted(confirmed[title]):
            if key == "id_security_unit_name_brief":
                continue
            references = data.names.get((panel,key))
            post_deployment = panel == "unit" and not references and ("enroute_unit",key) in data.names
            if post_deployment:
                references = data.names["enroute_unit",key]
            if not references:
                counts[panel+"_confirmed_title_without_slot"] += 1
                continue
            design = indexed.get(key)
            frozen = set((design["direct"]+" "+design["conditional"]).split()) if design else set()
            pair_items = []
            for kind,ref in sorted(references.items()):
                type_key = data.definitions[kind][1]["name_brief"]
                direct = ref.direct and not post_deployment
                pair_items.append(dict(kind=kind,key=type_key,direct=direct,frozen=kind in frozen,source=ref.source))
                if post_deployment:
                    counts["unit_after_deployment_pairs"] += 1
                else:
                    counts[panel+"_direct_pairs" if direct else panel+"_conditional_pairs"] += 1
                    counts[panel+"_frozen_pairs" if kind in frozen else panel+"_pairs_outside_frozen"] += 1
            ref = min(references.values(),key=lambda r:(not r.direct,r.source))
            counts["unit_after_deployment_titles" if post_deployment else panel+"_titles"] += 1
            texts = {p:env.tr(key,p) for p in PROFILES}
            context = [f"{SHEET}:96–113", "lib/engine/gl/scratch.pyc:149–192", ref.source]
            if panel == "enroute_unit":
                context.append(f"{WORLD}:4175–4195")
            if post_deployment:
                context.append("lib/uoc2/state/game/game.pyc:1312–1315")
            for scale in SCALES:
                metrics,meta = bounds.measure(title,scale,texts)
                state = "在途部队抵达并部署后的普通面板条件样本" if post_deployment else panel_label+"短名与可追溯兵种配对"
                row = dict(key=key,control=title,scale=scale,state=state,source=" + ".join(context),
                           evidence="bound",metrics=metrics,paired_types=pair_items,**meta)
                if post_deployment:
                    row["conditional"] = True
                if design:
                    _ink(row,design,positions[design["id"]],bounds.historical)
                yield row
        kinds = defaultdict(list)
        for kind,ref in sorted(data.kinds[panel].items()):
            key = data.definitions[kind][1]["name_brief"]
            if key in confirmed[subtitle]:
                kinds[key].append((kind,ref))
        for key, refs in sorted(kinds.items()):
            counts[panel+"_type_keys"] += 1
            texts = {p:env.tr(key,p) for p in PROFILES}
            sources = [dict(kind=kind,source=ref.source+" + "+data.definitions[kind][0]+"#name_brief",
                            direct=ref.direct) for kind,ref in refs]
            context = [f"{SHEET}:107–113", "lib/engine/gl/scratch.pyc:149–192", sources[0]["source"]]
            if panel == "enroute_unit":
                context.append(f"{WORLD}:4175–4195")
            for scale in SCALES:
                metrics,meta = bounds.measure(subtitle,scale,texts)
                yield dict(key=key,control=subtitle,scale=scale,state=panel_label+"兵种",
                           source=" + ".join(context),evidence="bound",metrics=metrics,type_sources=sources,**meta)


def _security(env, confirmed, bounds):
    control = "sheet:unit#unit_font"
    for case in env.cases:
        if case["key"] != "id_security_unit_name_brief" or case["evidence"] != "model":
            continue
        if case["key"] not in confirmed[control]:
            continue
        texts = {p:case["translations"][LANG[p]]["result"] for p in PROFILES}
        for scale in SCALES:
            metrics,meta = bounds.measure(control,scale,texts)
            yield dict(key=case["key"],control=control,scale=scale,state=f"动态警卫队标题 · 序号 {case['args'][0]}",
                       evidence="bound",source=f"{case['source']} + {SHEET}:96–113",metrics=metrics,
                       path=case["path"],case_id=case["id"],**meta)


def _unreached_subtitles(env, data, confirmed, bounds, counts):
    panel = "enroute_unit"
    control = f"sheet:{panel}#unit_type_font"
    resolved = {data.definitions[kind][1]["name_brief"] for kind in data.kinds[panel]}
    for key in sorted(confirmed[control]-resolved):
        require(key == "id_ger_inf3_dlc9_brief", "发现新的在途兵种调用与实际配对不一致 "+key)
        troop = "id_unit_name_brief_1_dot__PzVern_minus_Brigade"
        types = data.names[panel,troop]
        require(set(types) == {"ger_winf3_dlc9"}, "柏林 #1096 的条件兵种发生变化")
        row = next(b for b in env.bindings if b["key"] == key and b["control"] == control and b["confidence"] == "确认")
        texts = {p:env.tr(key,p) for p in PROFILES}
        counts[panel+"_type_catalogue_only"] += 1
        for scale in SCALES:
            metrics,meta = bounds.measure(control,scale,texts)
            yield dict(key=key,control=control,scale=scale,state="在途兵种名册候选 · 已知柏林战役段实际换为冬季步兵",
                       source=row["source"]+" + "+types["ger_winf3_dlc9"].source +
                              " + lib/uoc2/state/entities/unit.pyc:73–88",
                       evidence="bound",conditional=True,metrics=metrics,**meta)


def collect(env):
    indexed,positions,historical,stats = archive(env)
    data = p3_unit_corpus.collect(env)
    confirmed = defaultdict(set)
    for item in env.bindings:
        if item["confidence"] == "确认":
            confirmed[item["control"]].add(item["key"])
    root = env.game/"_packages/base"
    common = yaml.load((root/"config/ui/sheets/common.yml").read_bytes(), Loader=yaml.CSafeLoader)
    border = common["border"]
    bounds = Bounds(env,border,historical)
    for role in ("unit_font","unit_type_font"):
        for profile in PROFILES:
            ordinary = env.style(f"sheet:unit#{role}",200,profile == "enhanced")
            enroute = env.style(f"sheet:enroute_unit#{role}",200,profile == "enhanced")
            require(all(ordinary[field] == enroute[field] for field in ("anchor","canvas","px","scale_applied")),
                    "普通 200% 与在途内部 200% 的标题几何存在差异")
    counts = Counter()
    rows = list(_labels(env,data,confirmed,indexed,positions,bounds,counts))
    rows.extend(_security(env,confirmed,bounds))
    rows.extend(_unreached_subtitles(env,data,confirmed,bounds,counts))
    items,status = p3_unit_rows.collect(env,confirmed,data)
    rows.extend(items)
    pair_count = sum(counts[panel+suffix] for panel in ("unit","enroute_unit") for suffix in ("_direct_pairs","_conditional_pairs"))
    stats.update(counts=dict(counts), effective_deployment_rows=dict(data.counts), stage3_pairs=pair_count,
                 d1_keys_with_only_candidate_unit_title=len(indexed.keys()-confirmed["sheet:unit#unit_font"]),
                 status=status,records=len(rows), by_evidence=dict(Counter(r["evidence"] for r in rows)),
                 historical_d1_scales=historical["scales"])
    return rows,stats
