"""从原始设置模式取默认快捷键。只使用 SDL_GetKeyName，不读取玩家键位。"""
import ctypes as ct
import dis
from types import SimpleNamespace as NS, FunctionType

from p2_shared import pinned,probe,require

PINS={"engine/ui/state":"c7fa7567f200120a13f4508d84c92095eaab2737e5bd3c836ff809c5e58745cd",
      "uoc2/settings":"0cd93d8538d2d71e3bf025bf949529868395c00c437261e4055f36a2d4b6c0ce",
      "sdl2/keycode":"1bb3de8ca49aba043a061ba6ac29ed881f63451671a0cef8b2da7087dfa0d173"}


def samples(env):
    def code(name):
        return probe.read_code(pinned(env.game/"lib"/(name+".pyc"),PINS[name]))
    values={}
    ops=list(dis.get_instructions(code("sdl2/keycode")))
    for a,b in zip(ops,ops[1:]):
        if b.opname=="STORE_NAME" and b.argval.startswith("KMOD_") and type(a.argval) is int:
            values[b.argval]=a.argval
    mods={"KMOD_"+v:values["KMOD_L"+v] | values["KMOD_R"+v] for v in ("SHIFT","CTRL","ALT")}
    symbol=env.raster.sdl.SDL_GetKeyName
    symbol.argtypes=(ct.c_int,)
    symbol.restype=ct.c_char_p
    def module(name,*args):
        if name!="sdl2":
            raise ImportError(name)
        return NS(SDL_GetKeyName=symbol,**mods)
    fn,=[c for c in probe.codes(code("engine/ui/state")) if c.co_qualname=="get_hotkey_description"]
    describe=FunctionType(fn,{"__builtins__":{"__import__":module,"tuple":tuple,"isinstance":isinstance,"list":list}})
    defaults={}
    for op in dis.get_instructions(code("uoc2/settings")):
        if op.line_number in (124,125,129) and op.opname=="LOAD_CONST":
            if isinstance(op.argval,str):
                name=op.argval
            elif isinstance(op.argval,tuple) and len(op.argval)==2:
                defaults[name]=op.argval
    require(set(defaults)=={"save","save_as","show_briefing"},"默认快捷键表发生变化")
    for name,spec in sorted(defaults.items()):
        key="id_briefing" if name=="show_briefing" else "id_"+name
        yield key,describe(spec),describe((spec[0],mods["KMOD_SHIFT"]|mods["KMOD_ALT"]|mods["KMOD_CTRL"]))
