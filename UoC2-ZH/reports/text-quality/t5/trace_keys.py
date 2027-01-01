"""Inventory stock and unbound IDs. Never create or install a localization key."""
from pathlib import Path
from collections import Counter,defaultdict
from functools import lru_cache
from types import CodeType
from importlib.util import MAGIC_NUMBER
import csv,json,marshal,re,sys,dis

from cross_inputs import (D,ZH,REPORTS,STAGE,STATUS,BUILD,Corpus,yaml,sheet,table,outputs,read,
    reviewed_supplements,check_stock_keys,scan,js,run,require)
from typed_args import engine_get,overlay
from prepare import P
from e1_inputs import fingerprint

GAME=P.parent
TAG=re.compile(rb"(?<![a-zA-Z0-9_])(idp?_[a-zA-Z0-9_]+)\b")


@lru_cache(maxsize=64)
def data(path):
    return yaml.load(path.read_bytes(),Loader=yaml.CSafeLoader)


def classify(file,key,field,dictionary):
    if file.name in ("units.yml","hqs.yml"):
        root=next(v for v in file.parents if v.suffix==".usc")
        objects=[x for x in data(file) if x.get(field)==key]
        require(len(objects)==1,("名册引用",file,key,len(objects)))
        item=objects[0]["id"]
        if root!=file.parent:
            # These campaign objects take their name from the roster at construction.
            source,=[x for x in data(root/file.name) if x["id"]==item]
            inherited=source[field]
            require(inherited!=key and inherited in dictionary,("继承断链",key,item))
            return "部署文本由名册接管",item,inherited,dictionary[inherited],"t2/units/contexts.csv 或 t2/hqs/findings.jsonl，按实际名册键检索"
        deployed=[]
        for f in sorted((root/"scenarios").rglob("*"+file.name)):
            entries=data(f) or []
            if any(isinstance(v,dict) and v.get("id")==item for v in entries):
                deployed.append(f.relative_to(root).as_posix())
        require(not deployed,("存在实际部署，需要再查",key,deployed))
        return "名册未见同号部署",item,"","","同战役普通与变体的单位、司令部及增援表。不能由此排除脚本调用"
    if key.startswith("id_designer_notes_"):
        return "设计者注释未证实显示","","","","t4/dispatch/evidence.jsonl，locale 中有字段，未证实玩家界面实际读出"
    if key.startswith("id_campaign_name_c_"):
        return "独立关卡包的战役元数据","","","","只确认 main.yml，关卡标题另由 locale 指定"
    if key=="id_front_situation_italy":
        return "侧栏模板初值","","","","front 或 game 侧栏，实际内容由战役和关卡数据填入，暂不补意大利通用说明"
    require(key=="id_dev_copy_to_wip",("未分类引用",file,key))
    return "开发界面初值","","","","未获普通玩家入口证据"


def catalog(corpus,after,get):
    sources=scan()
    extra=reviewed_supplements(BUILD,read(STATUS)["supplements_sha256"])
    check_stock_keys(sources,extra)
    official={k[0] for k in sources["eng"]}
    require(official=={k[0] for k in sources["chi"]},"英中顶层键")
    dictionary={corpus.rows[n]["k"]:v for n,v in after.items()}|extra
    raw=Counter()
    no_comment=Counter()
    yaml_rows=[]
    supplement=[]
    comments=[]
    checked=[]
    for part in ("config","data"):
        for f in sorted(P.glob("*/"+part+"/**/*.yml")):
            checked.append(f)
            blob=f.read_bytes()
            matches=TAG.findall(blob)
            if not matches:
                continue
            ids=[x.decode("ascii") for x in matches]
            raw.update(ids)
            if not (set(ids)-official):
                continue
            src=f.relative_to(P).as_posix()
            for line,content in enumerate(blob.splitlines(),1):
                for m in TAG.finditer(content):
                    k=m[1].decode("ascii")
                    if k in official:
                        continue
                    field=content[:m.start()].strip().rstrip(b":").decode("utf8")
                    if content.lstrip().startswith(b"#"):
                        comments.append(dict(path=src,line=line,k=k))
                        continue
                    no_comment[k]+=1
                    row=dict(k=k,source=src,line=line,field=field)
                    if k in extra:
                        require(get(k)==extra[k],("补缺词值",k))
                        supplement.append(row|dict(current=extra[k]))
                        continue
                    category,item,actual,value,note=classify(f,k,field,dictionary)
                    lookup=get(k)
                    require(lookup=="ERR: "+k,("直接查词结果改变",k))
                    yaml_rows.append(row|dict(lookup=lookup,category=category,entity=item,roster_key=actual,
                                           effective=value,note=note))
    missing={x["k"] for x in yaml_rows}
    require({x["k"] for x in supplement}==set(extra) and len(missing)==44 and len(no_comment)==55
            and missing.isdisjoint(extra) and len(checked)==14667,"原版文本标识范围")
    stats=dict(yml=len(checked),raw_ids=len(raw),raw_mentions=sum(raw.values()),raw_absent=len(raw.keys()-official),
         comment_only=sorted(raw.keys()-official-no_comment.keys()),stock_absent=len(no_comment),
         authorized=len(extra),unbound=len(missing),unbound_references=len(yaml_rows),
         unbound_by_reference=Counter(r["category"] for r in yaml_rows),
         unbound_by_key=Counter(v for k,v in {x["k"]:x["category"] for x in yaml_rows}.items()))
    return stats,{"missing.csv":sheet(yaml_rows),"supplements.csv":sheet(supplement),"comments.csv":sheet(comments)}


def functions(c):
    yield c
    for x in c.co_consts:
        if isinstance(x,CodeType):
            yield from functions(x)


def constants(keys,get):
    result=[]
    seen=set()
    files=sorted(f for folder in ("engine","tools","uoc2","tinycss")
                 for f in (GAME/"lib"/folder).rglob("*.pyc") if not {"tests","prep"}.intersection(f.parts))
    for f in files:
        blob=f.read_bytes()
        require(blob[:4]==MAGIC_NUMBER,"需要此 Build 的 Python 3.14")
        for code in functions(marshal.loads(blob[16:])):
            for key in code.co_consts:
                if not isinstance(key,str) or not re.fullmatch(r"idp?_\w+",key) or key in keys:
                    continue
                site=code.co_qualname
                label="动态前缀"
                note="只见前缀，最终拼接键须另核"
                sample=""
                if site=="_render_legend_sheet":
                    label,note="图例前缀","作为 locale_prefix 传递"
                elif key=="id_wrn_package_exists":
                    label,note="条件性警告","新建地图、非 production 且同名包目录存在的分支。未创建或修改地图"
                    inst=list(dis.get_instructions(code))
                    pos,=[i for i,v in enumerate(inst) if v.opname=="LOAD_CONST" and v.argval==key]
                    require('get' in {x.argval for x in inst[pos-4:pos]} and
                            {'production','exists','_cr_warning_dialog'}<={x.argval for x in inst[:pos]},"警告调用点")
                    sample=get(key,"Sample")
                    require(sample=="ERR: "+key,"缺失警告键")
                elif key=="id_campaign_name_NONE":
                    label,note="编辑器哨兵","战役为空时走专门分支，不据常量补入正文"
                elif key in ("id_scenario_name","id_campaign_name"):
                    label,note="生成键的词干","与 ID 等字段组合并调用 has_str_id"
                else:
                    require(key.endswith("_"),("其他非词典常量",key))
                seen.add(key)
                result.append(dict(k=key,source=f.relative_to(GAME).as_posix(),function=site,line=code.co_firstlineno,
                                category=label,lookup=sample,note=note))
    require(len(seen)==51 and len(files)==476,"原生字符串常量集合")
    return dict(files=len(files),unique=len(seen),references=len(result),
                per_key=Counter(v for k,v in {x["k"]:x["category"] for x in result}.items())),result


def build():
    require(fingerprint(GAME)==read(REPORTS/"layout-e1/evidence.json")["game"],"与 E1 本机资源不符")
    c=Corpus()
    after,edits=c.stage5()
    dictionary=overlay(c,after)
    get=engine_get()(dictionary,"chi")
    base,documents=catalog(c,after,get)
    code,records=constants(dictionary,get)
    internal=[]
    for n,kind,reason in (
        (6138,"NULL_STR","目标短名，实际读取待证"),(6766,"NULL_STR","未定位同名占位键"),
        (6767,"NULL_STR","目标全名占位。普通目标取短名"),(16803,"NULL_STR","部队全名占位"),
        (16804,"NULL_STR","部队全名占位")):
        require(after[n]==kind==get(c.rows[n]["k"]),("内部值漂移",n))
        internal.append(dict(n=n,k=c.rows[n]["k"],value=kind,reason=reason))
    return documents|{"constants.csv":sheet(records),"sentinels.csv":sheet(internal),
       "references.json":js(dict(build=BUILD,configured=base,static_constants=code,new_keys=0,
                     runtime_patched=False,live_game=False,scope="E1 YAML data and config, non-test game code string constants"))}


if __name__=="__main__":
    run(build)
