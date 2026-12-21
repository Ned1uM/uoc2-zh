"""Windows offline calt check. No game process. Tested with fonttools 4.69.1."""
import argparse
import os
import sys
import hashlib
import ctypes as ct
from pathlib import Path
import io

parser = argparse.ArgumentParser()
parser.add_argument("game", type=Path, help="Trusted local game root (Build 25892462)")
parser.add_argument("--wheel", type=Path, help="Optional trusted local FontTools wheel")
args = parser.parse_args()
if args.wheel:
    sys.path.insert(0,str(args.wheel.resolve()))
game=args.game.resolve()
if not __debug__:
    raise RuntimeError("Do not use optimized Python")
for name,sha in {
    'SDL2.dll':'b37740a72a7a9706216df9f0134894bb7a850b356fd149398c67d874cbcfacb4',
    'SDL2_ttf.dll':'86febaf2ca137e417808a646b5920cdd10d7093b30a2071abde40b012c923c3d',
}.items():
    if hashlib.sha256((game/'bin/win64'/name).read_bytes()).hexdigest()!=sha:
        raise RuntimeError(f'Wrong build: {name}')
b=game/'bin/win64'
with os.add_dll_directory(str(b)):
 sdl=ct.CDLL(str(b/'SDL2.dll')); t=ct.CDLL(str(b/'SDL2_ttf.dll'))
 version=[ct.c_int(-1) for _ in range(3)]
 t.TTF_GetHarfBuzzVersion.argtypes=[ct.POINTER(ct.c_int)]*3;t.TTF_GetHarfBuzzVersion.restype=None
 t.TTF_GetHarfBuzzVersion(*(ct.byref(v) for v in version))
 print('HarfBuzz',tuple(x.value for x in version),'SetFontSize',hasattr(t,'TTF_SetFontSize'))

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
def font(variant):
    fb=FontBuilder(1000,isTTF=True)
    names=['.notdef','wide','narrow','space']
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({ord(ch):'wide' for ch in '甲乙丙丁戊己庚辛第29步兵师（摩托化缺编）'}|{32:'space'})
    glyphs={};metrics={}
    for name,w in zip(names,[1000,1000,600,300]):
        pen=TTGlyphPen(None)
        if name!='space':
            pen.moveTo((50,0));pen.lineTo((50,700));pen.lineTo((w-50,700));pen.lineTo((w-50,0));pen.closePath()
        glyphs[name]=pen.glyph();metrics[name]=(w,50 if name!='space' else 0)
    fb.setupGlyf(glyphs);fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=800,descent=-200)
    fb.setupNameTable({'familyName':'Test','styleName':'Regular'})
    fb.setupOS2(sTypoAscender=800,sTypoDescender=-200,usWinAscent=800,usWinDescent=200)
    fb.setupPost()
    if variant:
        addOpenTypeFeaturesFromString(fb.font,"languagesystem DFLT dflt; languagesystem hani dflt; languagesystem latn dflt; feature calt { sub wide' wide wide wide wide wide by narrow; sub narrow wide' by narrow; } calt;")
    buf=io.BytesIO();fb.save(buf);return buf.getvalue()
I=ct.c_int;P=ct.c_void_p;C=ct.c_char_p
class Surface(ct.Structure):_fields_=[('flags',ct.c_uint32),('format',P),('w',I),('h',I)]
def bind(lib,name,ret,*arg):
    f=getattr(lib,name);f.argtypes=arg;f.restype=ret;return f
rw=bind(sdl,'SDL_RWFromConstMem',P,C,I)
op=bind(t,'TTF_OpenFontRW',P,P,I,I)
size=bind(t,'TTF_SizeUTF8',I,P,C,ct.POINTER(I),ct.POINTER(I))
draw=bind(t,'TTF_RenderUTF8_Shaded',ct.POINTER(Surface),P,C,ct.c_uint32,ct.c_uint32)
free=bind(sdl,'SDL_FreeSurface',None,P);close=bind(t,'TTF_CloseFont',None,P)
hint=bind(t,'TTF_SetFontHinting',None,P,I)
assert t.TTF_Init()==0
base={}
try:
 for variant in [False,True]:
    buf=font(variant);f=op(rw(buf,len(buf)),1,30);assert f
    try:
        hint(f,1)
        for x in ['甲乙','甲乙丙丁戊','甲乙丙丁戊己','甲乙丙丁戊己庚辛','甲乙丙丁 戊己庚辛','第29步兵师（摩托化）（缺编）','甲乙']:
            w,h=I(),I();assert size(f,x.encode(),ct.byref(w),ct.byref(h))==0
            im=draw(f,x.encode(),0xffffffff,0xff000000);assert im
            try:
                print(variant,x,w.value,im.contents.w,im.contents.h)
                assert w.value==im.contents.w and im.contents.h==30
                if not variant: base[x]=w.value
                elif len(x)>=6 and ' ' not in x: assert w.value<base[x]
                else: assert w.value==base[x]
            finally: free(im)
    finally: close(f)
finally:t.TTF_Quit()
