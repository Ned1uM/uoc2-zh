"""Independent pixel checks on the released D2 fonts and the in-memory trial."""
import argparse
import csv
import ctypes as ct
from functools import lru_cache
from io import BytesIO
from pathlib import Path
import sys
import zlib

sys.path.insert(0,str(Path(__file__).resolve().parent))
from fixed_inputs import (HERE, E1, BASE, STABLE, PINS, ROLES, SCALES, KURLAND, FOCUS, require, rules,
                          build, resources, sha, csv_bytes, js, write_or_verify)

sys.path.insert(0,str(E1/"phase3"))
from p3_shared import open_env
from p2_panel_replay import SCORE, BONUS, VALUE

class Surface(ct.Structure):
    _fields_=[('flags',ct.c_uint32),('format',ct.c_void_p),('w',ct.c_int),('h',ct.c_int),
              ('pitch',ct.c_int),('pixels',ct.c_void_p)]

class Pixels:
    def __init__(self,env):
        self.env=env
        self.ttf=ttf=env.raster.ttf
        self.render=ttf.TTF_RenderUTF8_Shaded
        self.render.argtypes=[ct.c_void_p,ct.c_char_p,ct.c_uint32,ct.c_uint32]
        self.render.restype=ct.POINTER(Surface)
        self.free=env.raster.sdl.SDL_FreeSurface
        self.free.argtypes=[ct.POINTER(Surface)]
        self.free.restype=None
        ttf.TTF_FontAscent.argtypes=[ct.c_void_p]
        ttf.TTF_FontAscent.restype=ct.c_int
        self.run=lru_cache(maxsize=192)(self._run)

    def _run(self,font,px,text,strike=False):
        handle=self.env.raster.handle(font,px,strike)
        image=self.render(handle,text.encode(),0xffffffff,0xff000000)
        require(image,"no SDL surface")
        try:
            m=image.contents
            require(m.w>0 and m.h>0 and m.pitch>=m.w,"bad raster")
            data=tuple(ct.string_at(m.pixels+y*m.pitch,m.w) for y in range(m.h))
            require(self.env.extents(font,px,text,strike)==(m.w,m.h),"advance and bitmap disagree")
            return data
        finally:
            self.free(image)

    def metric(self,font,px,ch):
        handle=self.env.raster.handle(font,px)
        v=[ct.c_int()for _ in range(5)]
        require(self.ttf.TTF_GlyphMetrics(handle,ord(ch),*(ct.byref(k) for k in v))==0,"glyph metrics")
        return tuple(t.value for t in v)

    def vertical(self,font,px,role,z,mask):
        # Local coordinates of the stock name row. Score is mid-left, bonus is base-left.
        ascent=self.ttf.TTF_FontAscent(self.env.raster.handle(font,px))
        cap=self.metric(font,px,"A")[3]
        if role=="Score":
            baseline=(10*z//100+cap)/2
            lo= -((20*z//100-10*z//100)//2)
            hi=lo+20*z//100
        else:
            baseline=3*z//100+cap
            lo= -((40*z//100-30*z//100)//2)
            hi=lo+40*z//100
        ys=[i+round(baseline-ascent) for i,row in enumerate(mask) if any(row)]
        require(ys and min(ys)>=lo and max(ys)<hi,(role,z,min(ys),max(ys),lo,hi))
        return min(ys),max(ys)+1

def face_name(role,mode):
    return ("" if mode=="stable" else "trial/")+ROLES[role]

def fit(env,trial):
    for name in ROLES.values():
        env.raster.files["trial/"+name]=trial[name]

def measure(mask):
    return len(mask[0]),sha(b"".join(mask))

def check_strike(plain,struck):
    require(len(plain)==len(struck) and len(plain[0])==len(struck[0]),"strike geometry")
    ys=[i for i,(a,b)in enumerate(zip(plain,struck)) if a!=b]
    require(len(ys)==1 and struck[ys[0]]==b"\xff"*len(plain[0]),"strike pixels")
    y=ys[0]
    require(any(plain[y]) and any(any(row)for row in plain[:y]) and any(any(row)for row in plain[y+1:]),"strike outside ink")
    return y

def negative_cases(source):
    # Casing, likely collisions, spacing and names embedded in larger labels.
    return ("A"+source,source+"A营"," "+source,source+" ",source+"0","《"+source+"》",
            "部队"+source,source+"（一部）",source.lower(),source.upper(),source.replace(" ","  ",1),
            source[:-1],source+" / "+source)

def routing():
    with (HERE/"routes.csv").open(encoding="utf-8-sig")as f:
        rows=list(csv.DictReader(f))
    with (HERE/"targets.csv").open(encoding="utf-8-sig")as f:
        targets=list(csv.DictReader(f))
    with (E1/"branches.csv").open(encoding="utf-8-sig")as f:
        ids={r['n']:r for r in csv.DictReader(f)if r['n']}
    active=rules()
    require(len(rows)==28 and {(r['face'],r['source'])for r in rows}==
            {(role,s)for role,m in active.items()for s in m},"coverage drift")
    for t in targets:
        if t["kind"]=="literal":
            require(t["source"]==KURLAND,"literal scope")
            continue
        rec=ids[t["id"]]
        key,short=rec["key"],rec["text"]
        raw=("Destroy "+short if t["kind"]=="kill" else "Keep "+short+" Alive")
        require(t["source"]==raw and short in t["display"],"dropped or changed short name "+raw)
        require({r['key'] for r in rows if r['source']==raw}=={key},"ID drift")
    return rows

def test_rasters(env,focus_only=False):
    px=Pixels(env)
    samples=[]
    tests=0
    for role,targets in rules().items():
        font,variant=face_name(role,"stable"),face_name(role,"trial")
        for src,dest in targets.items():
            if focus_only and src not in FOCUS:continue
            for z in ((150,) if focus_only else SCALES):
                size=env.face(SCORE if role=="Score" else BONUS,z,'enhanced')[1]
                require(px.metric(font,size,src[0])[0]>=0,"Scratch could insert an untested blank")
                before,after={},{}
                for stroke in (False,True):
                    original=before[stroke]=px.run(font,size,src,stroke)
                    shown=after[stroke]=px.run(variant,size,src,stroke)
                    chinese=px.run(font,size,dest,stroke)
                    require(shown!=original,f"missed {src}")
                    if src==FOCUS[2]:
                        # Independent verification of the original 20-glyph sequence in test_build_faces.
                        require(len(shown[0])<len(original[0])<len(chinese[0]),"Tallinn no longer compact")
                    else:
                        require(shown==chinese,"target pixel mismatch "+src)
                    require(chinese==px.run(variant,size,dest,stroke),"affected direct Chinese "+dest)
                    for probe in negative_cases(src):
                        require(probe not in targets and px.run(font,size,probe,stroke)==px.run(variant,size,probe,stroke),
                                "overmatched "+repr(probe))
                        tests+=1
                strike_y=check_strike(after[False],after[True])
                require(strike_y==check_strike(before[False],before[True]),"strike moved")
                y0,y1=px.vertical(variant,size,role,z,after[False])
                w0,h0=measure(before[False]);w1,h1=measure(after[False])
                samples.append(dict(face=role,scale=z,px=size,source=src,display=dest,old_px=w0,new_px=w1,
                    direct_chinese_px=len(chinese[0]),ink_top=y0,ink_bottom=y1,strike_y_in_bitmap=strike_y,
                    old_mask=h0,new_mask=h1,marked_mask=measure(after[True])[1]))
    return samples,tests

def check_faces(original,trial):
    from fontTools.ttLib import TTFont
    def compressed(blob):
        enc=zlib.compressobj(9,zlib.DEFLATED,-15)
        return len(enc.compress(blob)+enc.flush())
    sizes={}
    for role,name in ROLES.items():
        a,b=original[name],trial[name]
        with TTFont(BytesIO(a),lazy=True) as f,TTFont(BytesIO(b),lazy=True)as g:
            tags=set(f.reader.keys())
            require(tags==set(g.reader.keys()),"SFNT inventory")
            require({str(t)for t in tags if f.reader[t]!=g.reader[t]}=={"GSUB","head"},"font table drift")
            require(f.reader['head'][:8]+f.reader['head'][12:]==g.reader['head'][:8]+g.reader['head'][12:],"head drift")
            require(f.getBestCmap()==g.getBestCmap() and len(g.getBestCmap())==43029,"character coverage")
            sizes[role]=dict(stable_sha=sha(a),trial_sha=sha(b),stable_bytes=len(a),trial_bytes=len(b),
                increase=len(b)-len(a),deflate9_increase=compressed(b)-compressed(a),unicode_count=len(g.getBestCmap()))
    return sizes

def run(pilot=False):
    original=resources()
    variant=build(original)
    paths=routing()
    with open_env()as env:
        fit(env,variant)
        cases,checks=test_rasters(env,pilot)
    if pilot:
        for r in cases:print(r["face"],r["source"],r["old_px"],r["new_px"],"pixels")
        return {}
    require(len(cases)==78 and checks==2028,"test population")
    meta=dict(build=25892462,base_zip=PINS[BASE],stable_zip=PINS[STABLE],rules_sha=sha((HERE/'targets.csv').read_bytes()),
              routes_sha=sha((HERE/'routes.csv').read_bytes()),real_routes=len(paths),observations=len(cases)*2,
              unaffected_checks=checks,fonts=check_faces(original,variant),game_launched=False,live_game_tested=False,
              installed=False,includes_d3=False,uses_external_font_package=False)
    return {"rasters.csv":csv_bytes(cases),"prototype.json":js(meta)}

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    g=p.add_mutually_exclusive_group()
    g.add_argument("--pilot",action="store_true")
    g.add_argument("--record",action="store_true")
    args=p.parse_args()
    write_or_verify(run(args.pilot),args.record)
