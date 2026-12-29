"""Replay the stock unit-sheet advances, including every item on the same row."""

from collections import Counter
from dataclasses import dataclass
from functools import cache
from math import ceil
from struct import unpack
from types import FunctionType, SimpleNamespace as NS

from p2_unit import DRAW, LEVELS
from p3_shared import LANG, PROFILES, SCALES, pinned, probe, require, yaml


SHEET = "lib/uoc2/common/sheets/unit_sheet.pyc"
ADVANCES = "lib/tools/draw.pyc:245–309"
VIEW = "lib/uoc2/state/entities_view/unit.pyc:124–127,168–182"
ENROUTE = "lib/uoc2/state/game/game.pyc:1089–1099 + lib/uoc2/game_world/ctrl.pyc:4175–4195"
MAX_SUPPLY = 3  # lib/uoc2/state/constants.pyc:34
STATUS = "exp_font"
STRUCK = "movement_value_font"


@dataclass(frozen=True)
class Text:
    key: str
    field: str = STATUS
    args: tuple = ()
    literal: str = ""


@dataclass(frozen=True)
class Icon:
    name: str


@dataclass(frozen=True)
class Fixture:
    parts: tuple
    state: str
    source: str
    evidence: str
    kind: str
    case_id: int | None = None
    path: str | None = None


def _fixtures(env, data, panel):
    for xp,source in sorted(data.xp[panel].items()):
        level = xp//100
        require(0 <= level < len(LEVELS),"经验资源超出四级范围")
        badge = {0:(Icon("exp_0"),),1:(),2:(Icon("exp_axis_2"),),3:(Icon("exp_axis_3"),)}[level]
        key = "id_sheet_xp_"+LEVELS[level]
        yield Fixture((Text("id_sheet_experience"),None,Text("",literal=str(xp)),*badge,Text(key)),
                      f"经验 {xp} · {env.tr(key,'base')}", f"{source} + {SHEET}:282–301 + {VIEW}",
                      "replay","experience")
    movement = Text("id_sheet_movement")
    for move,ref in sorted(data.movements[panel].items()):
        key = "id_sheet_movement_"+move
        yield Fixture((movement,None,Text(key)), f"通常移动 · {env.tr(key,'base')}",
                      f"{ref.source} + {SHEET}:309–339 + {VIEW}","replay" if ref.direct else "model","movement")
    for (mode,move,_),ref in sorted(data.modifiers[panel].items()):
        key = "id_sheet_movement_"+move
        label = {"motor_pool":"汽车运输队", "lci":"登陆艇", "para_plane":"伞兵运输机"}[mode]
        extra = (" + lib/uoc2/state/proxy/gamelike_proxy.pyc:483–497" if mode != "motor_pool" else "")
        yield Fixture((movement,None,Text(key,STRUCK),None,Icon("movement_"+mode)),
                      f"{label} · 原移动方式 {env.tr(key,'base')} 带划线",
                      f"{ref.source} + {SHEET}:309–339 + {VIEW}{extra}","replay" if ref.direct else "model","movement")
    if panel == "unit":
        for move,ref in sorted(data.movements[panel].items()):
            if move in ("mobile","infantry"):
                continue
            key = "id_sheet_movement_"+move
            yield Fixture((movement,None,Text(key,STRUCK),None,Icon("movement_motor_pool")),
                          f"汽车运输队条件样本 · 原移动方式 {env.tr(key,'base')} 带划线",
                          f"{ref.source} + {VIEW} + {SHEET}:324–332","model","movement")
    for case in env.cases:
        key = case["key"]
        if key not in {"idp_sheet_out_of_supply_n_turns","idp_sheet_extra_supplies_n_turns"} or case["evidence"] not in {"model","resource"}:
            continue
        turns, = case["args"]
        title = Text(key,args=(turns,))
        for profile in PROFILES:
            result = case["translations"][LANG[profile]]["result"]
            require(env.tr(key,profile,turns) == result,"已核验补给实参重放与 P2 不同")
        suffix = (case["id"],case["path"])
        if key == "idp_sheet_out_of_supply_n_turns":
            stock = MAX_SUPPLY-turns
            require(0 <= stock < MAX_SUPPLY,"断补条件回合与资源补给上限不符")
            ref = data.supply[panel].get(stock)
            evidence = f"{SHEET}:346–355 + lib/uoc2/state/constants.pyc:34 + {VIEW}"
            if ref:
                evidence += " + "+ref
            if panel == "enroute_unit":
                evidence += " + lib/uoc2/state/campaign/campaign.pyc:1612–1614"
            yield Fixture((title,Icon("supply_"+str(stock))),f"补给状态 · {stock}/{MAX_SUPPLY}",
                          evidence,"replay" if ref else "model","supply",*suffix)
        else:
            for state,label in (("supply_dump","储备补给"),("oversupply","超额补给")):
                yield Fixture((title,None,Icon(state)),f"{label} · 额外 {turns} 回合",
                              f"{SHEET}:361–371 + {VIEW}","model","supply",*suffix)


class Advances:
    def __init__(self,env):
        self.env = env
        self.base = env.game/"_packages/base"
        code = pinned(env.game/"lib/tools/draw.pyc",DRAW)
        self.code = {c.co_qualname:c for c in probe.codes(probe.read_code(code))}
        self.scale_int = FunctionType(self.code["scale_int"],{"ceil":ceil,"__builtins__":{"int":int}})
        self.asset_scale = self.config("config/constants.yml")["asset"]["scale"]
        self.unit = self.config("config/ui/sheets/unit.yml")
        self.common = self.config("config/ui/sheets/common.yml")
        self.icon_width = cache(self._icon_width)
        for level in (2,3):
            require(len({self.icon_width(f"exp_{faction}_{level}") for faction in ("axis","allies","soviet","neutral")}) == 1,
                    "此 Build 的经验徽章尺寸需要按阵营取值")

    def config(self,path):
        return yaml.load((self.base/path).read_bytes(),Loader=yaml.CSafeLoader)

    def _icon_width(self,name):
        raw = (self.base/"assets/surfaces/sheet"/(name+".png")).read_bytes()
        require(raw.startswith(b"\x89PNG\r\n\x1a\n") and raw[12:16] == b"IHDR","同行图标无法解析 "+name)
        return unpack(">I",raw[16:20])[0]

    def measure(self,panel,scale,profile,parts,style):
        env = self.env
        internal = style["scale_applied"]
        factor = internal/100
        width = style["width"]
        reserved = 2*sum(self.scale_int(n,factor) for n in (self.common["shadow"],self.common["border"],self.unit["waist"]))
        require(style["canvas"][0]-reserved == width, "部队同行净宽与边框数据不一致")
        gap = self.scale_int(self.unit["text_spacing"],factor)
        labels = []

        def extent(text,**config):
            strike = config.get("text_decoration_line") == "line-through"
            field = STRUCK if strike else STATUS
            control = f"sheet:{panel}#{field}"
            file,px = env.face(control,scale,profile)
            require(px == config["font_size"],"原生 Row 字号与当前语言样式不一致")
            return env.extents(file,px,text,strike)

        namespace = dict(__builtins__={"list":list}, SimpleNamespace=NS,
                         app=NS(scratch=NS(text_extents_no_css=extent)),scale_int=self.scale_int)
        operations = {name:FunctionType(self.code["Row."+name],namespace)
                      for name in ("__init__","add_text","add_surface","add_spacing")}
        row = NS()
        operations["__init__"](row,None,(width,style["row_height"]),factor,"left","center",False)
        for part in parts:
            if part is None:
                operations["add_spacing"](row,gap)
                labels.append(None)
            elif isinstance(part,Icon):
                image = NS(get_width=lambda part=part:self.icon_width(part.name))
                operations["add_surface"](row,image,None,True,factor/self.asset_scale)
                labels.append(None)
            else:
                text = env.tr(part.key,profile,*part.args) if part.key else part.literal
                if text is None:
                    return {}
                operations["add_text"](row,self.unit[part.field],text,None,True,None)
                labels.append(text)
        require(len(row.ops) == len(parts),"原生部队同行项数变化")
        widths = [op.w for op in row.ops]
        used = sum(widths)
        metrics = {}
        for i,part in enumerate(parts):
            if not isinstance(part,Text) or not part.key:
                continue
            other = ceil(sum(s for j,s in enumerate(widths) if j != i))
            metrics[i] = dict(text=labels[i], used=widths[i], limit=width-other,
                              row_used=ceil(used), row_limit=width, other_used=other,
                              strike=part.field == STRUCK, row_text=[text for text in labels if text is not None],
                              icon_px=sum(s for peer,s in zip(parts,widths,strict=True) if isinstance(peer,Icon)))
        return metrics


def collect(env,confirmed,data):
    advances = Advances(env)
    out = []
    stats = Counter()
    p2rows = {(item["control"],item["scale"],item["key"],item["state"]):item for item in env.layouts
              if item["group"] == "unit" and item["kind"] == "experience"}
    for panel in ("unit","enroute_unit"):
        for fixture in _fixtures(env,data,panel):
            stats[panel+"_"+fixture.kind+"_fixtures"] += 1
            for scale in SCALES:
                style = env.style(f"sheet:{panel}#{STATUS}",scale)
                solved = {profile:advances.measure(panel,scale,profile,fixture.parts,style) for profile in PROFILES}
                for i,part in enumerate(fixture.parts):
                    if not isinstance(part,Text) or not part.key:
                        continue
                    control = f"sheet:{panel}#{part.field}"
                    if part.key not in confirmed[control]:
                        stats[panel+"_unconfirmed_slots"] += 1
                        continue
                    metrics = {p:solved[p].get(i,dict(text=None,used=None,limit=None,status="同行含未登记文字")) for p in PROFILES}
                    source = fixture.source+" + "+ADVANCES
                    if panel == "enroute_unit":
                        source += " + "+ENROUTE
                    record = dict(key=part.key,control=control,scale=scale,scale_applied=style["scale_applied"],
                                  state=fixture.state,source=source,evidence=fixture.evidence,metrics=metrics)
                    if fixture.case_id is not None:
                        record.update(path=fixture.path,case_id=fixture.case_id)
                    if fixture.kind == "experience":
                        xp = next(p.literal for p in fixture.parts if isinstance(p,Text) and not p.key)
                        phase2 = p2rows.get((control,scale,part.key,f"经验 {xp} · {LEVELS[int(xp)//100]}"))
                        if phase2:
                            require(metrics["base"]["limit"] == phase2["width"],"P3 经验同行与 P2 净宽不同")
                            stats["phase2_experience_matches"] += 1
                    out.append(record)
    return out,dict(stats)
