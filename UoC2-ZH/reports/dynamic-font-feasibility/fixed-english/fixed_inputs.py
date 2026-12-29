"""Frozen inputs for the Build 25892462 fixed-English resource experiment."""
from collections import Counter
import csv
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

HERE=Path(__file__).resolve().parent
STUDY=HERE.parent
RESEARCH=STUDY.parents[2]
MAIN=Path(os.environ.get("UOC2_MAIN", RESEARCH.parent/"uoc2-zh-repo")).resolve()
E1=MAIN/"UoC2-ZH/reports/layout-e1"
GAME=Path(os.environ.get("UOC2_GAME", "E:/Steam/steamapps/common/Unity of Command 2")).resolve()
BASE=MAIN/"UoC2-ZH/release/v1.5.3/UoC2_ZH_Proofread-v1.5.3.zip"
STABLE=RESEARCH/"UoC2-ZH/release/enhanced-v1.1.0/UoC2-ZH-Enhanced-v1.1.0.zip"
WHEEL=Path(os.environ.get("UOC2_FONTTOOLS",RESEARCH.parent/"g-review-deps/fonttools-4.69.1-cp314-cp314-win_amd64.whl"))
PINS={BASE:"11ebf224287d56c62ed394a22938b6cf8b906e1340b4305163c9d13568604217",
      STABLE:"96702128dbbb4d33a4c5a80a0ae1c5c05d4377f652f2698a5badbe7204d0fd90",
      WHEEL:"84f2d9610b216bd13d2b9a2a26f0e7d31791f4564a7d5a8bc3048919ec2b678a"}
ROLES={"Score":"assets/fonts/UoC2D2Score4-Bold.ttf","Bonus":"assets/fonts/UoC2D2Bonus4-Bold.ttf"}
KURLAND="Rout Army Group North"
FOCUS=("Destroy 第106装甲旅","Keep 第6皇家坦克团 Alive","Destroy 肃清党卫军第11“北欧”志愿装甲掷弹兵师",KURLAND)
SCALES=(100,150,200)
def require(flag,reason):
    if not flag:
        raise ValueError(reason)
def sha(data):
    return sha256(data).hexdigest()
def frozen(path):
    raw=path.read_bytes()
    require(sha(raw)==PINS[path],path.name+" input changed")
    return raw
def write_or_verify(files,record):
    for name,blob in files.items():
        path=HERE/name
        if record:
            path.write_bytes(blob)
        require(path.read_bytes()==blob,"byte mismatch: "+name)
        print(name,len(blob),sha(blob),flush=True)
def js(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
def csv_bytes(rows):
    f=io.StringIO(newline="")
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\r\n")
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode("utf-8-sig")
def rules():
    with (HERE/"targets.csv").open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    require(Counter(r['kind'] for r in rows)==dict(kill=21,keep=3,literal=1),"action counts")
    full={r["source"]:r["display"] for r in rows}
    require(len(full)==25 and full.get(KURLAND)=="击溃北方集团军群","exact source list")
    return dict(Score=full,Bonus={KURLAND:full[KURLAND]})
def resources():
    frozen(BASE)
    with ZipFile(io.BytesIO(frozen(STABLE))) as z:
        members={n.split('/',1)[1]:z.read(n) for n in z.namelist() if not n.endswith('/')}
    require(len(members)==10,"expected ten files in the official archive")
    return members
def build(old):
    frozen(WHEEL)
    sys.path[:0]=[str(WHEEL),str(STUDY/"stage2")]
    from build_faces import build_face
    result=old.copy()
    for role,mapping in rules().items():
        name=ROLES[role]
        result[name]=build_face(old[name],mapping)
    require({n for n in old if old[n]!=result[n]}==set(ROLES.values()),"unexpected member delta")
    return result
