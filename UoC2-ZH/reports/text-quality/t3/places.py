"""Check whether a label's anchor falls inside each stock scenario's playable mask."""
import argparse
import ast
from collections import Counter,defaultdict
from pathlib import Path
import sys
from zipfile import ZipFile
from io import BytesIO
import json
import struct

D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import STATUS,WORK,PINS,read,table,sheet,js,outputs,require,sha
from prepare import P
from delta import yaml


def unpack(f):
    with ZipFile(f) as z:
        data=BytesIO(z.read("playable.npy"))
    require(data.read(8)==b"\x93NUMPY\x01\x00","预期原版 NPY v1")
    desc=ast.literal_eval(data.read(struct.unpack("<H",data.read(2))[0]).decode("ascii").strip())
    nx,ny=desc["shape"]
    body=data.read()
    require(desc["descr"]=="|b1" and not desc["fortran_order"] and len(body)==nx*ny,"NPY 数组类型")
    def inside(u,v):
        if not (0<=u<nx and 0<=v<ny):
            return False
        return bool(body[u*ny+v])
    return inside


def examine():
    places=[json.loads(l) for l in (D/"cities/evidence.jsonl").read_text(encoding="utf8").splitlines()]
    scenario=[r for r in table(D/"scenario_data/contexts.csv") if r["scenario"]]
    require(len(scenario)==411 and len(places)==1972,"范围")
    selected=defaultdict(list)
    for item in places:
        for link in item["refs"]:
            selected[link["map"]].append((item,link))
    weights=Counter()
    byref=defaultdict(list)
    digests={}
    for r in scenario:
        path=P/r["source"]
        parent=path.parents[1] if r["variant"] else path
        def load(folder):
            f=folder/"main.yml"
            if not f.exists():
                return {}
            digests[f.relative_to(P).as_posix()]=sha(f)
            return yaml.load(f.read_bytes(),Loader=yaml.CSafeLoader) or {}
        properties=load(parent)
        if r["variant"]:
            properties.update(load(path))
        name=properties["map_name"]
        mask=path/"playable.npz"
        digests[mask.relative_to(P).as_posix()]=sha(mask)
        inside=unpack(mask)
        weights[name]+=1
        for item,ref in selected[name]:
            if inside(*ref["uv"]):
                byref[item["n"],ref["source"],ref["field"]].append(r)
    found=[]
    for item in places:
        for ref in item["refs"]:
            group=byref[item["n"],ref["source"],ref["field"]]
            span=sorted({s["turn1"] for s in group})
            labels=sorted({s["label"] for s in group})
            describe=lambda g:" ".join(sorted({r["owner"]+"/"+r["scenario"]+("/"+r["variant"] if r["variant"] else "") for r in g}))
            found.append(dict(n=item["n"],english=item["en"],working=item["text"],kind=ref["field"],
                              map=ref["map"],uv=",".join(map(str,ref["uv"])),source=ref["source"],
                              matches=len(group),variant=sum(bool(r["variant"]) for r in group),
                              first=span[0] if span else "",last=span[-1] if span else "",
                              earliest_label=labels[0] if labels else "",latest_label=labels[-1] if labels else "",
                              scenes=describe(group)))
    require(len(found)==2460 and len(digests)>=714,"图元或配置")
    overview=dict(maps=weights,configurations=len(scenario),anchors=len(found),
        covered=sum(bool(x["matches"]) for x in found),pairs=sum(x["matches"] for x in found),
        sources=digests,interpretation="anchor coordinate only. Does not establish camera visibility or runtime label selection.",
        in_game=False)
    return {"anchors.csv":sheet(found),"masks.json":js(overview)}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true")
    outputs(D,examine(),parser.parse_args().record)
