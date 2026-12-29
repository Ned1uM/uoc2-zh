"""Read-only, hash-locked E1-3 environment for comparison in the original UI and D1/D2."""
from contextlib import contextmanager
from functools import lru_cache
import gzip
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
E1=HERE.parent
P2=E1/"phase2"
sys.path.insert(0,str(P2))
from p2_shared import Environment, SCALES, STAGE1, GAME, STUDY, pinned, require, sha, probe, yaml
from e1_inputs import BASE
PROFILES=("en","official","base","enhanced")
LANG={"en":"en","official":"official","base":"text","enhanced":"text"}
STAGE2="8ec3f32ffcdf1ec3faea475fce9ad690cf04f0d7b512bfa00ec786783d95d8ed"
LATIN="0f40eb95bb9ea340859634db845c42ac81fa80e6bc6d96a5b949fd394d0d0849"


def english_file(family,weight="normal",font_style="normal"):
    bold=weight=="bold"
    if font_style=="italic":
        suffix=("BoldItalic" if family!="Courier" else "Bolditalic") if bold else "Italic"
    else:
        suffix="Bold" if bold else ("Normal" if family=="Courier" else "Regular")
    return "assets/fonts/"+family+"-"+suffix+".ttf"


class Comparison(Environment):
    def prepare(self):
        fonts={f.name:f.read_bytes() for f in sorted((self.game/"_packages/base/assets/fonts").glob("*.ttf"))}
        self.latin_pins={k:sha(v) for k,v in fonts.items()}
        require(sha(json.dumps(self.latin_pins,sort_keys=True).encode())==LATIN,"原版英文字体有变化")
        self.raster.files.update({"assets/fonts/"+k:v for k,v in fonts.items()})
        self.p2pins=json.loads(pinned(P2/"sha256.json",STAGE2))
        data=json.loads(gzip.decompress(pinned(P2/"data.json.gz",self.p2pins["data.json.gz"])))
        self.cases=data["cases"]
        self.layouts=data["layouts"]
        self.p2summary=data["summary"]
        self.profiles=json.loads(pinned(E1/"profiles.json",self.pins["profiles.json"]))
        self.face=lru_cache(maxsize=None)(self._face)

    def tr(self,key,profile,*args):
        lang=LANG[profile]
        if key not in self.values[lang]:
            return None
        return self.getters[lang](key,*args)

    def _face(self,control,scale,profile):
        require(profile in PROFILES and scale in SCALES,"未登记的组合")
        c=self.controls[control]
        if not c.get("font_file"):
            return None,None
        if c.get("scales") or c.get("type")=="generated":
            cfg=self.style(control,scale,profile=="enhanced")
        else:
            cfg=c
        file=cfg.get("font_file")
        px=cfg.get("px") or cfg.get("texture_px")
        if profile=="en":
            alt=cfg.get("languages_150",{}).get("eng",{})
            f=cfg|alt
            file=english_file(f["family"],f.get("weight"),f.get("font_style"))
            if "px" in alt:
                require(alt["px"]==21 and control.startswith("banner#"),"英文覆盖字号需核对")
                px=14*scale//100
        require(file in self.raster.files,"未核对字库 "+str(file))
        return file,px

    def pxwidth(self,control,scale,profile,text,strike=False):
        file,px=self.face(control,scale,profile)
        require(px and file,"无固定像素字号 "+control)
        return self.measure(file,px,text,strike)


@contextmanager
def open_env():
    env=Comparison()
    try:
        env.prepare()
        yield env
    finally:
        if hasattr(env,"face"):
            env.face.cache_clear()
        env.raster.close()
