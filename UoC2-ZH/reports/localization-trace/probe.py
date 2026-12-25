"""Build 25892462 本地离线实验。只使用已审阅的固定版本函数与内存样本。"""
import bisect
from functools import cache
import zipfile
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import posixpath
import re
import struct
import sys
import types
from types import SimpleNamespace as NS
import marshal

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
GAME = Path(os.environ.get("UOC2_GAME", "E:/Steam/steamapps/common/Unity of Command 2"))
RELEASE = REPO / "UoC2-ZH/release/v1.5.2"
MEMBER = "UoC2_ZH_Proofread/localization/chi/strings.yml"

# 文件指纹只用于确认选中的字节码和已审版本一致。新版必须重新检查，不能直接放行。
PIN = {
    "uoc2/paths": "97c5e67a935881d217b3cb2b947bb8aab7192f75512fac6e0535bb75ea7e00d4",
    "tools/yaml_": "5e0fdd4bf329a47c8b7c83956c29a94cdaa0ba8e1a70516dd2862a8298439533",
    "tools/localization": "765d3d78bd05daaeaa5f9010dbf616543d30990a93b03e1c58e6c304dd1a4894",
    "engine/ui/builder": "823bed5129dd4ba3984d4d343b7f5b2a1a2257cbdb2a4ebe40e854dc2b90cca8",
    "engine/ui/widgets/multiline": "82c89f923b720c63d5b02712d8ae17ae290740fd4ffcd1b114d799b10db6d09a",
    "engine/gl/scratch": "21c83639619e7391b02bc7c779bc8be89cd0ce2f3ab988caea8dd1682df4db04",
    "uoc2/common/sheets/score_sheet": "1281dc7bc157ee583de6e0ae8312c006f3e8b24c295fdfa59ca7b8e35e40e4d6",
    "uoc2/common/scalables": "21db8e83e8e4a11de80790df84776010880209dc0a74f1a673f9a0c991535bde",
    "uoc2/scenario_editor/ctrl": "5fcbabcb69c82e7aea3ac23054590c2625e5d2e8cc945d054fed758bb209582e",
    "uoc2/common/tutorial": "b6135e45d2016ff6fc2269eabf741e95c5669e61c626a744281db90ad311f1be",
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def codes(c):
    yield c
    for child in c.co_consts:
        if isinstance(child, types.CodeType):
            yield from codes(child)

def read_code(blob):
    if sys.version_info[:2] != (3, 14) or blob[:4] != importlib.util.MAGIC_NUMBER:
        raise ValueError("请使用匹配此 Build 的 CPython 3.14，仅对可信的本地游戏文件使用。")
    return marshal.loads(blob[16:])

def require_build():
    manifest = GAME.parents[1] / "appmanifest_809230.acf"
    match = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text("utf-8"))
    if not match or match[1] != "25892462":
        raise ValueError("游戏 Build 已变化或无法确认，先复核来源。")
    return match[1]


@cache
def release_bytes():
    meta = json.loads((RELEASE / "manifest.json").read_text("utf-8"))
    package = RELEASE / "UoC2_ZH_Proofread-v1.5.2.zip"
    if sha(package.read_bytes()) != meta["zip_sha256"]:
        raise ValueError("基础包 ZIP 与正式清单不一致")
    with zipfile.ZipFile(package) as archive:
        data = archive.read(MEMBER)
    if sha(data) != meta["yaml_sha256"] or sha(data) != "78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979":
        raise ValueError("词典与 v1.5.2 不一致，请复核基线。")
    return data


def release_strings():
    # 正式版归档是固定输入。无须安装、替换或撤回本机 Mod。
    return decode_strings(release_bytes())


def decode_strings(b):
    result = {}
    for line in b.decode("utf-8-sig").splitlines():
        if line.endswith(":"):
            parent = json.loads(line[:-1])
            continue
        k,v = next(iter(json.loads("{"+line+"}").items()))
        if line.startswith("  "):
            k = parent + "/" + k
        if k in result:
            raise ValueError(k)
        result[k] = v
    return result

def nominal_width(path):
    """只读 Noto OTF 的 cmap 12 和 hmtx，返回近似 advance，不模拟实际光栅化。"""
    b = path.read_bytes()
    def u16(at):
        return struct.unpack_from(">H", b, at)[0]
    def u32(at):
        return struct.unpack_from(">I", b, at)[0]
    tables = {b[i:i+4]:u32(i+8) for i in range(12, 12 + 16*u16(4), 16)}
    cm = tables[b"cmap"]
    candidates = (cm+u32(i+4) for i in range(cm+4, cm+4+8*u16(cm+2), 8))
    off = next(x for x in candidates if u16(x) == 12)
    groups = [struct.unpack_from(">III", b, off+16+12*i) for i in range(u32(off+12))]
    starts = [g[0] for g in groups]
    units = u16(tables[b"head"]+18)
    n = u16(tables[b"hhea"]+34)
    adv = [u16(tables[b"hmtx"]+4*i) for i in range(n)]
    def width(text, size):
        total = 0
        for c in map(ord,text):
            a,z,gid = groups[bisect.bisect_right(starts,c)-1]
            if not a <= c <= z:
                raise ValueError("样本字体缺字 U+%04X" % c)
            total += adv[min(n-1,gid+c-a)]
        return total * size / units
    return width

def experiment(*, check_dictionary=None):
    require_build()
    selected = {}
    for module,digest in PIN.items():
        blob = (GAME/"lib"/(module+".pyc")).read_bytes()
        if sha(blob) != digest:
            raise ValueError("版本漂移，已停止离线重放 "+module)
        selected[module] = {c.co_qualname:c for c in codes(read_code(blob))}

    cases, observations = [], {}
    def check(group, name, value, expected):
        if value != expected or type(value) is not type(expected):
            raise AssertionError((name,value,expected))
        cases.append(dict(group=group, case=name, result=value))
    def fn(module, method, **names):
        # 无模块导入、游戏启动、路径写入、原生库调用或真实对局对象。
        c = selected[module][method]
        safe = dict(len=len, isinstance=isinstance, list=list, dict=dict, max=max, min=min,
                    range=range, int=int, str=str, IndexError=IndexError, UnicodeEncodeError=UnicodeEncodeError)
        bound = {"__builtins__": safe, **names}
        fun = types.FunctionType(c,bound)
        bound[c.co_name] = fun
        return fun

    # 解析先后顺序取决于已形成的包列表，此处人为给定高、中、低。
    ps = NS(_packages=["high","middle","base"],check_path=lambda path:path)
    paths = set()
    pathos = NS(path=NS(join=posixpath.join, splitext=posixpath.splitext, isfile=paths.__contains__))
    yml = fn("uoc2/paths","_Paths.get_yml",os=pathos,exists=paths.__contains__)
    for title,listing,want in [
        ("两层补丁",["high/q.patch.yml","middle/q.patch.yml","base/q.yml"],
                     ["base/q.yml","middle/q.patch.yml","high/q.patch.yml"]),
        ("整份词典截断下层",["high/q.patch.yml","middle/q.yml","base/q.yml"],
                            ["middle/q.yml","high/q.patch.yml"]),
        ("同包完整文件优先",["high/q.yml","high/q.patch.yml","base/q.yml"],["high/q.yml"]),
        ("补丁没有底本",["high/q.patch.yml"],None)]:
        paths.clear()
        paths.update(listing)
        check("资源包",title,yml(ps,"q.yml"),want)
    patch = fn("tools/yaml_","_patch_obj")
    check("资源包","保留未修改字段，列表整体替换",patch({"a":{"y":1,"f":2},"b":[1,2]},
          {"a":{"f":8,"z":3},"b":[4]}),{"a":{"y":1,"f":8,"z":3},"b":[4]})
    try:
        patch({"a":{"k":1}},{"a":"flat"})
    except AttributeError:
        check("资源包","映射直接改为标量触发类型错误","AttributeError","AttributeError")
    else:
        raise AssertionError("映射类型意外通过")

    log = []
    logger = NS(error=log.append)
    app = NS(debug=NS(production=False), settings=NS(debug=NS(default_to_eng=False),language="chi"))
    def loc(method):
        return fn("tools/localization","LocalizationManager."+method,app=app,logger=logger)
    class Forms(dict):
        __missing__ = fn("tools/localization","_MyDefaultDict.__missing__")
    forms = Forms({"1":"单数 {}"})
    forms._default = "默认 {}"
    local = {"id_x":"中文","idp_x":forms,"id_fmt":"{0}/{1}","id_empty":"","id_named":"{unit}"}
    m = NS(DEFAULT_LANG="eng",_lang="chi",_lang_strings=local,
           _strings={"chi":local},_string_files={"chi":{"other.yml":{}}},
           _default_lang_strings={"id_x":"English","id_only":"EN","id_dev_x":"DEV"},
           is_str_id=loc("is_str_id"),is_str_id_plural=loc("is_str_id_plural"))
    get = loc("get")
    loc("add_string")(m,"id_x","冲突","other.yml","chi")
    check("查词","跨词典重复键保留先到者",get(m,"id_x"),"中文")
    check("查词","重复键记错",log[-1].startswith("Duplicate string id"),True)
    for prod, en, key, want in [(False,False,"id_only","EN"),(True,False,"id_only","ERR: id_only"),
                                (True,True,"id_only","EN"),(True,False,"id_dev_x","DEV"),
                                (True,True,"id_missing","ERR: id_missing"),(False,False,"id_missing","ERR: id_missing")]:
        app.debug.production, app.settings.debug.default_to_eng = prod,en
        check("查词",f"production={prod}, default_to_eng={en}, {key}",get(m,key),want)
    for title,args,want in [("数字字符串",("123",),"123"),("字面值",("entr",),"entr"),("空对象",(None,),None),
          ("空普通词条",("id_empty",),"ERR: empty id_empty"),("无参普通格式串",("id_fmt",),"{0}/{1}"),
          ("缺位置参数",("id_fmt",2),"ERR: id_fmt"),("两个位置参数",("id_fmt",2,5),"2/5"),
          ("无参复数",("idp_x",),"ERR: idp_x"),("整型 1",("idp_x",1),"默认 1"),
          ("字符串 1",("idp_x","1"),"单数 1")]:
        check("查词",title,get(m,*args),want)
    try:
        get(m,"id_named",1)
    except KeyError:
        check("查词","无对应命名参数","KeyError","KeyError")
    else:
        raise AssertionError("命名参数错误未检出")
    esc = loc("escape_string")
    cls = NS(isascii=loc("isascii"),ESCAPES={})
    check("查词","两组等长全中文编辑器名字发生冲突",esc(cls,"甲乙丙","city")==esc(cls,"丁戊己","city"),True)
    check("查词","增加不同 ASCII 字母后区分",esc(cls,"甲乙丙A","city")!=esc(cls,"丁戊己B","city"),True)

    if check_dictionary is not None:
        # 独立调用方提供解包后的词典。用临时管理器检查单值键，保留既有 84 项重放输入。
        def lookup(values, key, *args):
            subject = NS(**vars(m))
            subject._lang_strings = values
            subject._strings = {"chi": values}
            subject._default_lang_strings = {}
            return get(subject, key, *args)
        check_dictionary(lookup, lambda text: esc(cls, text, "city"))

    # 普通 CSS 窗口的路径选择。替身仅收集传给 CSS 的文件名，不执行排版。
    names = {"briefing.css","briefing_chi.css","options.css","options_chi.css","test.css"}
    ui = NS(paths=NS(ui_css_dir_abs=lambda s:s if s in names else None))
    loadcss = fn("engine/ui/builder","Builder._load_css",ui=ui,CSS=lambda *args:list(args),
                 get_ui_scaling_conf=lambda:NS(enabled={"briefing","options"}))
    check("界面","虚拟中文样式按顺序加入",loadcss("briefing.css",150,"chi"),(["briefing.css","briefing_chi.css"],150))
    check("界面","英文不使用中文覆盖",loadcss("briefing.css",150,"eng"),(["briefing.css"],150))
    check("界面","未列入缩放名单",loadcss("test.css",150,"chi"),(["test.css"],100))
    file_for = fn("engine/gl/scratch","Scratch._ttf_font_filename",app=app,_CJK_LANGUAGES=("chi","kor","jpn"),
                  _CJK_SUBSTITUTION={"LiberationSerif":"NotoSerifCJKsc"},_CYRILLIC_LANGUAGES=("rus",),
                  SUFFIXES={("normal","bold"):"-Bold",("italic","bold"):"-BoldItalic"})
    def font_file(fam,style):
        props = {"font-family":fam,"font-style":style,"font-weight":"bold"}
        return file_for(NS(get_property=lambda key,state:props[key]),None)
    check("界面","简中映射走常规字形样式",font_file("LiberationSerif","italic"),"NotoSerifCJKsc-Bold.otf")
    check("界面","D1 自定义字体名",font_file("UoC2D1Serif6","normal"),"UoC2D1Serif6-Bold.ttf")
    ui.scratch = NS(text_extents=lambda text,node:(len(text),1))
    split = fn("engine/ui/widgets/multiline","MultiLine.split_text",ui=ui)
    def lines(text,w):
        return split(NS(text=text,css_node=None,rect=NS(w=w)),w)
    for label,s,w,want in [
        ("空行折叠","甲乙\n\n丙丁",20,["甲乙 丙丁"]),("紧邻词块","甲乙\n丙丁",5,["甲乙","丙丁"]),
        ("连续汉字","甲乙丙丁",5,["甲乙丙丁"]),("恰好等宽","甲乙丙丁",4,["","甲乙丙丁"]),
        ("标点可置于行首","甲乙丙，丁戊",3,["甲乙丙","","，丁戊"]),
        ("不换行空格与全角空格","甲\u00a0\u3000乙",20,["甲 乙"]),
        ("零宽空格","甲\u200b乙",20,["甲\u200b乙"]),("字面标签","甲<br>乙",20,["甲<br>乙"])]:
        check("折行",label,lines(s,w),want)
    strings = release_strings()
    regular = GAME / "_packages/base/assets/fonts/NotoSerifCJKsc-Regular.otf"
    if sha(regular.read_bytes()) != "efa5e49879a789c1ecad8f07e1813c7f9aa6c4b951fdbb5791d85d67345632d7":
        raise ValueError("简报常规字体已变化，请先复核。")
    fw = nominal_width(regular)
    ui.scratch.text_extents=lambda text,node:(fw(text,21),1)
    for key in ("situation","dispatch"):
        source = strings["id_"+key+"_s_wintergewitter_small_c_stalingrad_p_base"]
        original = lines(source,666)
        joined = lines(source.replace("\n",""),666)
        check("简报近似",key+" 换行与空格等价",original==lines(source.replace("\n"," "),666),True)
        check("简报近似",key+" 删除换行改变折行",original!=joined,True)
        observations[key] = dict(lf=source.count("\n"),width=666,font=21,
             lengths=[round(fw(x,21),1) for x in original], joined_lengths=[round(fw(x,21),1) for x in joined],
             first_end=original[0][-6:],joined_first_end=joined[0][-6:],
             term_split=any(a.endswith("斯大林格") and b.startswith("勒") for a,b in zip(original,original[1:])),
             term_intact_after=any("斯大林格勒" in x for x in joined))
    check("简报近似","形势说明首行",observations["situation"]["first_end"],"不太可能实现")
    check("简报近似","电报地名拆开",observations["dispatch"]["term_split"],True)
    check("简报近似","连写后该地名完整",observations["dispatch"]["term_intact_after"],True)

    # 两个键在正式词典中同译。用两个不同的哨兵值判断标签到底取了谁。
    keys={"id_cities_label_Krasnogvardeysk":"城市全称","id_objective_name_brief_Krasnogvardeysk":"目标短名"}
    app.locale=NS(get=keys.get)
    label=fn("uoc2/common/scalables","get_city_billboard_label",app=app)
    city=NS(label="id_cities_label_Krasnogvardeysk",map_id=99)
    obj=NS(name_brief="id_objective_name_brief_Krasnogvardeysk")
    check("地图","只传城市",label(city,None),"城市全称")
    check("地图","同时传入城市与目标",label(city,obj),"目标短名")
    check("地图","只有目标",label(None,obj),"目标短名")
    check("地图","城市标签关闭",label(NS(label="__no_label__"),None),None)
    check("地图","空标签回到地图编号",label(NS(label="",map_id=99),None),"99")

    # 捕获控制器给界面写入的值，不创建真实编辑器窗口。
    events=[]
    app.sys=NS(get_widget_by_name=lambda name:None)
    app.builder=NS(create_window=lambda *a,**kw:NS(slide_in=lambda side:None))
    editor=NS(_hide_add_unit=lambda:None,_create_add_menu_ctrl=lambda:None,
              enable_disable_widget=lambda *a:None,set_widget_stub_value=lambda *a:events.append(a))
    fn("uoc2/scenario_editor/ctrl","ScenarioEditorCtrl._show_add_unit",app=app)(editor)
    check("编辑器","添加单位初次写入的国籍提示",events[-1],("sc_add_unit.nationality","text","Select Nationality"))

    # 只解析已确认的教程文本项。每个项目单独构造新页面，复用原版生成键的函数。
    tutorial=fn("uoc2/common/tutorial","TutorialScript.__init__",SimpleNamespace=NS,vars=vars,
                getattr=getattr,delattr=delattr,logger=NS(warning=log.append))
    items=[]
    for f in sorted((GAME/"_packages/base/config/tutorials").glob("*.yml")):
        if f.stem=="tutorial_example":
            continue
        turn=page=None
        for line_no,line in enumerate(f.read_text("utf-8-sig").splitlines(),1):
            match=re.fullmatch(r"\s*- (turn_\w+|page_\w+|(?:main|orders|tips)\w*):?\s*(?:#.*)?",line)
            if not match:
                continue
            token=match[1]
            if token.startswith("turn_"):
                turn,page=token,None
            elif token.startswith("page_"):
                page=token
            else:
                if not (turn and page):
                    raise ValueError("未定位教程页面")
                script=NS()
                tutorial(script,f.stem,[NS(**{turn:[NS(**{page:[token]})]})])
                key=script.data[1].pages[1].page_items[1].item_id
                if key not in strings:
                    raise ValueError("教程项目没有词典值 "+key)
                items.append([key,f.relative_to(GAME/"_packages").as_posix(),line_no,turn,page,token])
    check("教程","文本项目数",len(items),376)
    check("教程","不同键数",len({x[0] for x in items}),366)
    check("教程","涵盖 v1.5.2 全部 id_t_ 顶层键",
          {k for k in strings if k.startswith("id_t_")}=={x[0] for x in items},True)

    # 计分面板通过实际短名测试硬编码前后缀。只处理玩家能读到的目标文本。
    app.locale=NS(get=lambda key:strings.get(key,key))
    render=fn("uoc2/common/sheets/score_sheet","objective_text",app=app)
    affected=[]
    tables=sorted((GAME/"_packages").glob("*/data/**/objectives.yml"))
    for f in tables:
        raw=f.read_text("utf-8-sig")
        chunks=re.split(r"(?m)^- ",raw)[1:]
        if len(chunks) != len(re.findall(r"(?m)^  primary: (?:true|false)\s*$",raw)):
            if re.search(r"(?m)^    type: unit_(?:kill|survive)$",raw):
                raise ValueError("待人工核对目标资源的字段结构 "+f.name)
        for obj in chunks:
            kind=re.search(r"(?m)^    type: (unit_survive|unit_kill)$",obj)
            if not kind or "\n  primary: false\n" not in obj:
                continue
            def field(key):
                return re.search(r"(?m)^  "+key+r": (.+)$",obj)[1]
            key=field("name_brief")
            scene_key=re.search(r"(?m)^scenario_name: (.+)$",f.with_name("locale.yml").read_text("utf-8-sig"))[1]
            sample=NS(primary=False,name_brief=key,model=NS(type=kind[1]))
            expected=("Keep {} Alive" if kind[1]=="unit_survive" else "Destroy {}").format(strings[key])
            label=render(sample)
            tag=f.relative_to(GAME/"_packages").as_posix()
            check("计分面板",tag+" #"+field("id"),label,expected)
            affected.append(dict(file=tag,scene=strings.get(scene_key,scene_key),id=int(field("id")),
                     faction=field("player_faction"),key=key,model=kind[1],text=label,table_rows=len(chunks)))
    if len(tables)!=337 or len(affected)!=sum(len(re.findall(r"(?m)^    type: unit_(?:kill|survive)$",
                f.read_text("utf-8-sig"))) for f in tables):
        raise ValueError("目标样本数量漂移，请复核数据格式及主次目标。")
    for primary,kind in [(True,"unit_kill"),(False,"take_hold")]:
        key="id_objective_name_brief_106_dot__PzBde"
        check("计分面板","对照组 "+kind,render(NS(primary=primary,name_brief=key,model=NS(type=kind))),strings[key])
    return {"checks":cases,"briefing_approximation":observations,"pinned_modules":PIN,
            "score_labels":affected,"objectives_tables":len(tables),"tutorial_bindings":items}

if __name__=="__main__":
    out=experiment()
    print("离线断言通过",len(out["checks"]))
    print(json.dumps(out["briefing_approximation"],ensure_ascii=False,indent=2))
