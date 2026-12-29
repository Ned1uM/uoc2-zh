"""E1 第二阶段共享输入和只读离线接口。只载入锁定的查词函数和字体库，不初始化视频。"""
from contextlib import contextmanager
import csv
import ctypes as ct
from functools import lru_cache
from io import StringIO
import json
import os
from pathlib import Path
import sys
import time
from types import FunctionType, SimpleNamespace as NS

HERE = Path(__file__).resolve().parent
E1 = HERE.parent
sys.path.insert(0, str(E1))
from e1_inputs import (GAME, STUDY, RESEARCH_PINS, load_packages, pinned, probe, require, sha, yaml)

SCALES = (150, 100, 200)
STAGE1 = "7cd6257533efb9f5729dd94a59e566735e8e971eaecef0fcefc21f8736207299"
LIBS = {"SDL2.dll": "b37740a72a7a9706216df9f0134894bb7a850b356fd149398c67d874cbcfacb4",
        "SDL2_ttf.dll": "86febaf2ca137e417808a646b5920cdd10d7093b30a2071abde40b012c923c3d"}
LANG = {"text":"chi","official":"chi","en":"eng"}


def table(raw):
    return list(csv.DictReader(StringIO(raw.decode("utf-8-sig"),newline="")))


def load_stock(game, lang):
    values = {}
    for file in sorted((game/"_packages").glob("*/localization/"+lang+"/*.yml")):
        d = yaml.load(file.read_bytes(),Loader=yaml.CSafeLoader) or {}
        require(not values.keys() & d.keys(), "官方词典有重名键，请复查覆盖顺序")
        values.update(d)
    return values


def engine_get():
    """Mirror the restricted scope in localization-trace/probe.py. No module import."""
    mod = "tools/localization"
    raw = pinned(GAME/"lib"/(mod+".pyc"),probe.PIN[mod])
    codes = {c.co_qualname:c for c in probe.codes(probe.read_code(raw))}
    def bind(name, **scope):
        def time_only(module,*_args,**_kw):
            # datetime.__format__ requests the already loaded built-in time module for strftime.
            if module!="time":
                raise ImportError(module)
            return time
        safe = dict(len=len, IndexError=IndexError, UnicodeEncodeError=UnicodeEncodeError, __import__=time_only)
        return FunctionType(codes[name],{"__builtins__":safe,**scope})
    class Forms(dict):
        __missing__ = bind("_MyDefaultDict.__missing__")
    def manager(values, language):
        app = NS(debug=NS(production=True), settings=NS(debug=NS(default_to_eng=False),language=language))
        names = dict(app=app,logger=NS(error=lambda msg:None))
        prefix = "LocalizationManager."
        get = bind(prefix+"get",**names)
        for key,v in list(values.items()):
            if isinstance(v,dict):
                require(key.startswith("idp_") and "default" in v,"未识别的分支 "+key)
                values[key]=Forms(v)
                values[key]._default=v["default"]
        m=NS(_lang_strings=values, _default_lang_strings={}, _lang=language, DEFAULT_LANG="eng",
             is_str_id=bind(prefix+"is_str_id",**names), is_str_id_plural=bind(prefix+"is_str_id_plural",**names))
        return lambda key,*args:get(m,key,*args)
    return manager


class Raster:
    """SDL reads each face from a stable byte buffer. RWops stay owned by TTF until close."""
    def __init__(self,game,files):
        folder = game/"bin/win64"
        for name,digest in LIBS.items():
            pinned(folder/name,digest)
        with os.add_dll_directory(str(folder)):
            self.sdl = ct.CDLL(str(folder/"SDL2.dll"))
            self.ttf = t = ct.CDLL(str(folder/"SDL2_ttf.dll"))
        i,p = ct.c_int,ct.c_void_p
        pi = ct.POINTER(i)
        for lib,name,out,types in (
            (self.sdl,"SDL_RWFromConstMem",p,(ct.c_char_p,i)),
            (t,"TTF_Init",i,()),(t,"TTF_Quit",None,()),
            (t,"TTF_OpenFontRW",p,(p,i,i)),(t,"TTF_CloseFont",None,(p,)),
            (t,"TTF_SetFontHinting",None,(p,i)),(t,"TTF_SetFontStyle",None,(p,i)),
            (t,"TTF_SizeUTF8",i,(p,ct.c_char_p,pi,pi)),(t,"TTF_FontHeight",i,(p,)),
            (t,"TTF_GlyphMetrics",i,(p,ct.c_uint16,pi,pi,pi,pi,pi)),
            (t,"TTF_GlyphIsProvided32",i,(p,ct.c_uint32))):
            fn = getattr(lib,name)
            fn.argtypes,fn.restype=types,out
        self.files=files
        self.handles={}
        self.extents=lru_cache(maxsize=100000)(self._extents)
        require(t.TTF_Init()==0,"无法初始化 SDL_ttf")

    def close(self):
        self.extents.cache_clear()
        for handle in self.handles.values():
            self.ttf.TTF_CloseFont(handle)
        self.handles.clear()
        self.ttf.TTF_Quit()

    def handle(self,file,px,strike=False):
        key = file,px,strike
        if key not in self.handles:
            require(type(px) is int and 0<px<=512 and file in self.files, f"无效的字体请求 {key}")
            raw = self.files[file]
            stream = self.sdl.SDL_RWFromConstMem(raw,len(raw))
            require(stream,"无法建立内存字体流")
            h = self.ttf.TTF_OpenFontRW(stream,1,px)
            require(h, "无法打开字体 "+file)
            self.handles[key]=h
            self.ttf.TTF_SetFontHinting(h,1)
            if strike:
                self.ttf.TTF_SetFontStyle(h,8)
        return self.handles[key]

    def _extents(self,file,px,text,strike=False):
        require(isinstance(text,str) and not any(x in text for x in "\r\n\0"),"一次仅测独立单行")
        h=self.handle(file,px,strike)
        if not text:
            return 0,self.ttf.TTF_FontHeight(h)
        x,y = ct.c_int(),ct.c_int()
        rc=self.ttf.TTF_SizeUTF8(h,text.encode("utf8"),ct.byref(x),ct.byref(y))
        require(rc==0 and x.value>=0 and y.value>0,"文字测量失败")
        return x.value,y.value


class Environment:
    def __init__(self):
        require(sys.dont_write_bytecode and sys.version_info[:2]==(3,14),"请使用 CPython 3.14 -B")
        require(int(probe.require_build())==25892462, "须使用 Build 25892462")
        self.game=GAME
        self.pins=json.loads(pinned(E1/"sha256.json",STAGE1))
        raw,enhanced=load_packages()
        for f,digest in RESEARCH_PINS.items():
            pinned(STUDY/f,digest)
        def read(name):
            return pinned(E1/name,self.pins[name])
        self.controls=json.loads(read("controls.json"))
        self.bindings=table(read("bindings.csv"))
        self.summary=json.loads(read("summary.json"))
        self.rows={}
        for r in table(read("branches.csv")):
            row={k:v.replace(r"\n","\n").replace(r"\r","\r") for k,v in r.items()}
            path=row["key"]+("/"+row["branch"] if row["branch"] else "")
            self.rows[path]=row
        require(len(self.rows)==16851,"E1 分支范围漂移")
        self.values={"text":yaml.load(raw,Loader=yaml.CSafeLoader),
                     "official":load_stock(GAME,"chi"),"en":load_stock(GAME,"eng")}
        require(len(self.values["text"])==16796 and all(len(self.values[k])==16786 for k in ("official","en")),
                "词典范围有变化")
        for row in self.rows.values():
            key,branch=row["key"],row["branch"]
            base=self.values["text"][key]
            require(row["text"]==(base[branch] if branch else base),"正式分支与 E1 不同 "+key)
        manager=engine_get()
        self.getters={k:manager(self.values[k],lang) for k,lang in LANG.items()}
        self.lookup=self.getters["text"]
        fonts={f:v for f,v in enhanced.items() if f.endswith(".ttf")}
        physical=sorted((GAME/"_packages/base/assets/fonts").glob("Noto*CJKsc*.otf"))
        fonts.update({"assets/fonts/"+f.name:f.read_bytes() for f in physical})
        require(len(fonts)==11,"原版与增强字体集合不符")
        self.raster=Raster(GAME,fonts)
        self.extents=self.raster.extents

    def measure(self,font_file,px,text,strike=False):
        return self.extents(font_file,px,text,strike)[0]

    def font_height(self,font_file,px):
        return self.raster.ttf.TTF_FontHeight(self.raster.handle(font_file,px))

    def style(self,control_id,scale,enhanced=False):
        require(scale in SCALES, "未知缩放")
        control=self.controls[control_id]
        state=control.get("scales",{}).get(str(scale),{})
        style=control | state
        if enhanced:
            style.update(control.get("enhanced",{}))
            style.update(state.get("enhanced",{}))
        require(state or scale==150 or control.get("type")=="generated","缺少该档位的控件参数 "+control_id)
        if not state and scale!=150:
            style["px"]=control["size"]*scale//100
            if control.get("width") is not None:
                # E1 reports physical widths at 150% for these integer CSS widths, all in scaled windows.
                declared=(control["width"]*2+1)//3
                require(declared*150//100==control["width"],"无法还原生成项宽度 "+control_id)
                style["width"]=declared*scale//100
                if control.get("natural_wrap_width") is not None:
                    style["natural_wrap_width"]=style["width"]
        return style

    def width(self,control_id,scale,enhanced,text,strike=False):
        style=self.style(control_id,scale,enhanced)
        return self.measure(style["font_file"],style["px"],text,strike)

    def branch(self,lang,key,args):
        v=self.values[lang].get(key)
        if isinstance(v,dict):
            return args[0] if args and args[0] in v else "default"
        return "" if v is not None else None


@contextmanager
def open_env():
    env=Environment()
    try:
        yield env
    finally:
        env.raster.close()
