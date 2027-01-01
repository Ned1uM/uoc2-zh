"""T5 names。只读复算，显式 --record 只写同目录的派生表。"""
from pathlib import Path
import argparse
import csv
import hashlib
import io
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
T = HERE.parents[1]
R = T.parent
ZH = R.parent
sys.path.insert(0,str(ZH.parent/"UoC2-phase1/vendor"))
import yaml

W = ZH/"working/localization/chi/strings.yml"
M = [T/f"t{i}/{f}.csv" for i in range(1,5)
     for f in (["proposals"] if i<3 else ["proposals","linked"])]
E1 = R/"layout-e1/branches.csv"
IN = [W,E1,E1.with_name("bindings.csv"),T/"t0/inventory.csv",*M,
      *[T/f"t{i}/decisions.csv" for i in (1,2,3,4)],
      T/"t2/units/contexts.csv",T/"t3/anchors.csv",
      T/"t3/scenario_data/contexts.csv",T/"t4/army/scenes.csv",
      T/"t2/entities/evidence.jsonl",T/"t3/objectives/evidence.jsonl",T/"t4/milestones/decisions.csv"]
HEAD = ["n","decision","priority","text","reason","evidence","refs","module","k","english","overlay","basis"]
def check(ok,label):
    if not ok:
        raise ValueError(label)


def load(path):
    with path.open(encoding="utf-8-sig",newline="") as fh:
        return list(csv.DictReader(fh,delimiter="\t" if path.suffix==".tsv" else ","))


def by_id(path):
    data=[r for r in load(path) if r["n"].isdigit() and int(r["n"])<=16805]
    out={int(r["n"]):r for r in data}
    check(len(out)==len(data),path)
    return out


def csvbytes(rows,columns=None):
    buf=io.StringIO(newline="")
    writer=csv.DictWriter(buf,fieldnames=columns or list(rows[0]),lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8-sig")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pins():
    return {x.relative_to(ZH).as_posix():digest(x.read_bytes()) for x in IN}


def emit(name,rows,record,cols=None):
    path=HERE/name
    data=csvbytes(rows,cols)
    if record:
        path.write_bytes(data)
    check(path.read_bytes()==data,name+" 复算差异")
    print(name,len(rows),digest(data))


class Catalog:
    def __init__(self):
        check(pins()==json.loads((HERE/"pins.json").read_text("utf8")),"输入指纹变化")
        e=by_id(E1)
        s=by_id(T/"t0/inventory.csv")
        check(set(e)==set(s)==set(range(1,16806)),"E1/T0 主序号")
        self.orig={}
        self.en={}
        self.mod={}
        self.tag={}
        self.key={}
        self.guard=set()
        self.controls=defaultdict(set)
        for r in load(E1.with_name("bindings.csv")):
            self.controls[r["key"]].add(r["control"])
        w=yaml.load(W.read_bytes(),Loader=yaml.CSafeLoader)
        for n,t in e.items():
            k=t["key"]
            self.key[n]=k
            self.en[n]=t["en"].replace("\\n","\n")
            self.orig[n]=w[k][t["branch"]] if t["branch"] else w[k]
            self.mod[n]=s[n]["module"]
            self.tag[n]=s[n]["group"]
            if s[n]["protected"]=="1":
                self.guard.add(n)
            check(s[n]["path"]==k+("/"+t["branch"] if t["branch"] else ""),(n,t["key"]))
        check(len(self.guard)==50,"确认样本数")
        self.zh=dict(self.orig)
        self.overlay={}
        for path in M:
            for n,row in by_id(path).items():
                check(n not in self.overlay and self.key[n]==row["k"],n)
                check(self.orig[n]==row["before"] and row["text"]!=self.orig[n],n)
                self.zh[n]=row["text"]
                self.overlay[n]=path.relative_to(T).as_posix()
        check(len(self.overlay)==570,"叠加")
        self.previous=defaultdict(list)
        for i in range(1,5):
            for n,row in by_id(T/f"t{i}/decisions.csv").items():
                check(row["k"]==s[n]["path"],n)
                self.previous[n].append(f"t{i}/decisions.csv #{n} "+row["decision"])
        check(set(self.previous)==set(self.zh),"历史去向")
        for n,row in by_id(T/"t4/milestones/decisions.csv").items():
            check(row["k"]==s[n]["path"],n)
            self.previous[n].append(f"t4/milestones/decisions.csv #{n} "+row["decision"])
        self.unit=by_id(T/"t2/units/contexts.csv")
        self.geo=defaultdict(list)
        for t in load(T/"t3/anchors.csv"):
            self.geo[int(t["n"])].append(t["map"]+" "+t["uv"])
        self.scene=defaultdict(set)
        for t in load(T/"t3/scenario_data/contexts.csv"):
            if t["scenario"]:
                for x in ["title","dispatch","situation"]:
                    if t[x].isdigit():
                        self.scene[int(t[x])].add(t["owner"]+"/"+t["scenario"])
        self.person=defaultdict(set)
        for t in load(T/"t4/army/scenes.csv"):
            if t["person"]:
                self.person[int(t["person"])].add(t["prefix"]+" #"+t["title"])

    def where(self,n):
        context=[]
        k=self.key[n]
        used=sorted(self.controls[k])
        context.append(" / ".join(used[:4]) if used else "E1 未定控件")
        if n in self.unit:
            q=self.unit[n]
            context.append(" ".join([q["unit_ids"],q["first"],q["nations"],q["scenario"]]).strip() or q["state"])
        if n in self.geo:
            context.append(" / ".join(self.geo[n][:3]))
        if n in self.scene:
            context.append(" / ".join(sorted(self.scene[n])[:3]))
        if n in self.person:
            context.append(" / ".join(sorted(self.person[n])[:3]))
        return " | ".join(context)

    def review(self,rows):
        seen=set()
        out=[]
        for t in rows:
            n=int(t["n"])
            check(n not in seen,n)
            seen.add(n)
            f=t["flag"]
            reason=t["reason"]
            refs=[int(x)for x in t["refs"].split()]
            check(n not in refs and refs and all(x in self.zh for x in refs),n)
            change=f in ("P1","P2","P3")
            zh=self.zh[n]
            text=""
            if change:
                check(n not in self.guard|{117,7799},n)
                old=t["old"].replace("|","\n")
                new=t["new"].replace("|","\n")
                check(zh.count(old)==1 and new and old!=new,(n,zh,old))
                text=zh.replace(old,new)
                check(text.count("\n")==zh.count("\n") and text.endswith("\n")==zh.endswith("\n"),n)
                check(not any(c in text for c in "\r\t\ufffd|"),n)
                check(not re.search(r"[{}]|%[sdif]",old+new),n)
            else:
                check(f in ("=","?") and not t["old"] and not t["new"],n)
            basis=self.overlay.get(n,"working")
            cites="、".join("#"+str(x) for x in refs)
            evidence="，".join(self.previous[n]+[cites,self.where(n)])
            out.append(dict(n=n,decision="建议修改" if change else "待补证" if f=="?" else "保留",
                            priority=f if change else "",text=text,reason=reason,evidence=evidence,
                            refs=t["refs"],module=self.mod[n],k=self.key[n],english=re.sub(r" +(?=\n)",lambda m:"␠"*len(m[0]),self.en[n]),overlay=zh,basis=basis))
        return sorted(out,key=lambda z:z["n"])

ENT = T/"t2/entities/evidence.jsonl"
REMAP = str.maketrans("łøđæßıØŁ","lodaßiol")
def norm(value):
    # 英语折叠大小写、拉丁字母附标及连字符，保留词界。不可据此确认对象相同。
    base=unicodedata.normalize("NFKD",value.casefold().translate(REMAP))
    base="".join(c for c in base if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+"," ",base).strip()


def compact(value):
    return re.sub(r"[\s、，。“”‘’·.（）()《》：:Ⅰ—\-]+","",value)


def clashes(c):
    for kind,keys,other in [("同英文",c.en,c.zh),("同中文",c.zh,c.en)]:
        index=defaultdict(list)
        for n,s in keys.items():
            if 1<len(s.strip())<80 and "\n" not in s:
                index[s.casefold().strip()].append(n)
        for term,ns in index.items():
            if len({c.mod[n] for n in ns})<2 or len({other[n].strip().casefold() for n in ns})<2:
                continue
            if all(c.tag[n]=="T1" for n in ns):
                continue
            yield dict(direction=kind,term=term,ns=" ".join(map(str,ns)),
                       modules=" ".join(sorted({c.mod[n] for n in ns})),
                       comparison=" / ".join(f"#{n} {other[n]}" for n in ns))


def fields(c):
    de=defaultdict(list)
    for line in ENT.read_text("utf8").splitlines():
        row=json.loads(line)
        if any("/generals/" in d["path"] for d in row["definitions"]):
            de[row["n"]].append("将领")
    for n,en in c.en.items():
        key=c.key[n]
        if n in de and key.endswith("brief"):
            yield n,"将领",en
        elif c.mod[n]=="cities" or (c.mod[n]=="objectives" and key.startswith("id_objective_name_brief_")):
            yield n,"地名目标",en
        elif c.mod[n]=="scenario_data" and n>=7123:
            yield n,"关名",en
            if re.match(r"(?i)(Operation|Unternehmen|Fall)\s",en):
                yield n,"代号",en.split(None,1)[1]
        elif c.mod[n]=="hqs" and "_super_brief_" not in key:
            yield n,"建制",en
        elif c.mod[n]=="units" and len(en)>3:
            yield n,"部队",en
        elif c.mod[n]=="cards" and n>=502:
            yield n,"卡牌",en


def mentions(c):
    # 只读正文、说明、标题及里程碑。短名为一次检索入口，不反推人物生平或位置。
    index=defaultdict(lambda:defaultdict(list))
    for n,kind,s in fields(c):
        form=norm(s)
        if len(form)<3 or not re.search("[a-z]",form):
            continue
        if kind=="将领" and form.startswith(("von ","de ")):
            form=form.split(" ",1)[1]
        index[form.split()[0]][form].append((n,kind))
    for n,text in c.en.items():
        if not (c.tag[n]=="T4" or c.mod[n] in ("tutorial","achievements") or "milestone" in c.key[n]):
            continue
        normed=" "+norm(text)+" "
        zh=compact(c.zh[n])
        for first in sorted(set(normed.split()) & index.keys()):
            for form,arr in index[first].items():
                if " "+form+" " not in normed:
                    continue
                for target,kind in arr:
                    if target==n:
                        continue
                    label=compact(c.zh[target])
                    if kind=="代号":
                        label=label.replace("行动","").replace("计划","")
                    if kind=="将领":
                        label=re.sub("^(?:冯|德|冯德|冯登)","",label)
                    yield dict(n=n,kind=kind,anchor=target,term=form,expected=c.zh[target],
                               contains=int(label in zh),module=c.mod[n])

def unitshape(c):
    dic=defaultdict(list)
    stem=defaultdict(list)
    for n,t in c.unit.items():
        en=norm(c.en[n])
        # 法、英序数词及点号变体。不得据此推定单位有相同经历。
        en=re.sub(r"^(\d+)(?:er|re|e|ere|st|nd|rd|th)\b",r"\1",en)
        if not re.search(r"[a-z]",en):
            continue
        dic[en,t["nations"]].append(n)
        cn=c.zh[n]
        for number in set(re.findall("第[0-9]+",cn)):
            stem[number,cn.replace(number,"")].append(n)
    for label,d in [("序号词干",dic),("番号位置",stem)]:
        for (key,qual),ns in d.items():
            if len(set(c.zh[n]for n in ns))>1:
                yield dict(rule=label,term=key+" "+qual,ns=" ".join(map(str,ns)),mapping=" / ".join(
                    f"#{n} {c.en[n]} {c.zh[n]}" for n in ns))

P=Path("E:/Steam/steamapps/common/Unity of Command 2/_packages")
ROSTER={11460,11672,11673,12580,13284,13655,13170,13287,14816,14886,15982,15983,
        16673,16708,16415,16438,16441}
WATCH={4457,4459,4665,4666,4449,4660,4661,4512,4529,4694,4703}
OBJ={5394,5395,5788,5792,5946,6238,6410,6521,6526,6711,6802,5649,5652}
ALTER={486,4457,4665,4666,5946,6711,7523,7525,7655,7662,7788,7831,7928,
       9175,11673,13287,14886,15982,15983}


def verify_game(c):
    app=(P.parents[2]/"appmanifest_809230.acf").read_text("utf8")
    check(re.search(r'"buildid"\s+"25892462"',app),"Build 偏离")
    units={c.key[n]:n for n in ROSTER}
    hqs={c.key[n]:n for n in WATCH}
    paths={}
    deploy=[]
    headquarters=[]
    objective=[]
    def read(path):
        raw=path.read_bytes()
        paths[path.relative_to(P).as_posix()]=digest(raw)
        return raw.decode("utf-8-sig")

    for rec in load(T/"t3/scenario_data/contexts.csv"):
        p=P/rec["source"]
        if not rec["scenario"]:
            continue
        # 仅处理文件自身明载的 name_brief。变体继承、仅用编号的增援以 T2 关联表为准。
        file=p/"units.yml"
        if file.exists():
            body=read(file)
            lines={i:x.split(":",1)[1].strip() for i,x in enumerate(body.splitlines(),1)
                   if x.strip().startswith("name_brief:")}
            hits={i:k for i,k in lines.items() if k in units}
            if hits:
                arr=yaml.load(body,Loader=yaml.CSafeLoader) or []
                sub=[q for q in arr if q.get("name_brief") in units]
                check([q["name_brief"] for q in sub]==list(hits.values()),file)
                for q,line in zip(sub,hits):
                    n=units[q["name_brief"]]
                    deploy.append(dict(n=n,k=c.key[n],title=rec["title"],start=rec["start"],
                                       source=rec["source"]+"/units.yml",line=line,unit=q.get("id"),
                                       hq=q.get("hq_id"),uv=str(q.get("uv") or ""),
                                       nations=c.unit[n]["nations"],t2_labels=c.unit[n]["labels"]))
    for file in sorted(P.glob("*/data/campaigns/*.usc/hqs.yml")):
        body=read(file)
        for hq in yaml.load(body,Loader=yaml.CSafeLoader) or []:
            for field in ("name_brief","name_full"):
                k=hq.get(field)
                if k not in hqs:
                    continue
                n=hqs[k]
                headquarters.append(dict(n=n,k=k,hq=hq["id"],field=field,
                                         source=file.relative_to(P).as_posix(),text=c.zh[n]))
    for line in (T/"t3/objectives/evidence.jsonl").read_text("utf8").splitlines():
        x=json.loads(line)
        n=x["n"]
        if n not in OBJ|{5473,5899,6271,6316}:
            continue
        for d in x["definitions"]:
            if n not in OBJ and not any("/"+key+"/" in d["path"] for key in
                                       ("star","4th_kharkov","rumyantsev")):
                continue
            body=read(P/d["path"])
            check(c.key[n] in body.splitlines()[d["line"]-1],(n,d["path"]))
            objective.append(dict(n=n,english=c.en[n],overlay=c.zh[n],
                                  russian=x["original_locales"].get("rus"),
                                  german=x["original_locales"].get("ger"),
                                  source=d["path"],line=d["line"],num=d["id"],
                                  uv=str(d["model"].get("uv") or "")))
    check(WATCH<={x["n"] for x in headquarters},"司令部名册缺项")
    check(OBJ<={x["n"]for x in objective},"目标定位缺项")
    deployment={(x["n"],x["title"]) for x in deploy}
    check({(13170,"7287"),(13287,"7376"),(11673,"7156"),(11672,"7272"),
           (14886,"7376"),(14886,"7272"),(14886,"7156")}<=deployment,"法军阶段")
    check(all({t["source"].split("/scenarios/")[1].split("/")[0] for t in deploy if t["n"]==n}
              ==set(c.unit[n]["scenario"].split()) for n in (15982,15983,11673,13287,14886)),
          "五个部队改名的实际部署")
    return paths,deploy,headquarters,objective


def regression(c,rows):
    check(len(rows)==145 and {x["n"]for x in rows if x["text"]}==ALTER,"裁决漂移")
    check(set(c.overlay)&ALTER=={7662},"仅覆盖 T4 的一条")
    result=dict(c.zh)
    for x in rows:
        if x["text"]:
            result[x["n"]]=x["text"]
    for n in c.guard|{117,7799,9145,9151,9077,9088,8902,4459,4661,11672,13284,13655}:
        check(result[n]==c.zh[n],("保留项变动",n))
    for shortest,*others in ((576,3180,3181,15982,15983,7798),(4457,4665,4666,59,133,486,7831),
                            (511,3698,5314,7650,7655,7659,7662),(3502,138,7525),(3570,3571,9175),
                            (543,7612,7788),(6410,6802,7831),(6526,64,7490,7501,7523),
                            (2465,6521,7928),(5946,7880),(6711,7713),(11460,11673,7786),
                            (13170,13287),(14816,14886),(11480,11481,11672)):
        for n in others:
            check(result[shortest] in result[n],(shortest,n))
    check(result[15983].endswith("“A”中队"),15983)
    check(c.zh[7655].splitlines()[:-1]==result[7655].splitlines()[:-1],7655)
    check(c.zh[7662].replace("德军南线总司令部","德军南方司令部")==result[7662],7662)
    check(len(set(c.zh[n]for n in (3122,3168)))==1 and c.zh[3123]!=c.zh[3169],"同姓异人")
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record",action="store_true",help="仅重建当前目录的派生 CSV")
    args=parser.parse_args()
    cat=Catalog()
    sources,deploy,hqs,obj=verify_game(cat)
    check(sources==json.loads((HERE/"game.json").read_text("utf8")),"游戏数据指纹")
    sample=load(HERE/"pilot.tsv")
    check(len(sample)==30,"试审条数")
    rows=cat.review(sample+load(HERE/"changes.tsv")+load(HERE/"checks.tsv"))
    final=regression(cat,rows)
    ids={t["n"] for t in rows}
    hits=list(mentions(cat))
    for row in hits:
        row["reviewed_n"]=int(row["n"] in ids)
        row["reviewed_anchor"]=int(row["anchor"] in ids)
    groups=list(clashes(cat))
    units=list(unitshape(cat))
    for row in groups+units:
        indexes=list(map(int,row["ns"].split()))
        row["decisions"]=" ".join(str(i) for i in indexes if i in ids)
        row["changes"]=" ".join(str(i) for i in indexes if i in ALTER)
    emit("pilot.csv",cat.review(sample),args.record,HEAD)
    emit("decisions.csv",rows,args.record,HEAD)
    emit("collisions.csv",groups,args.record)
    emit("unitforms.csv",units,args.record)
    emit("mentions.csv",hits,args.record)
    emit("deployments.csv",deploy,args.record)
    emit("hq.csv",hqs,args.record)
    emit("objectives.csv",obj,args.record)
    print("source files",len(sources),"overlay",len(cat.overlay),"after",sum(s!=final[n] for n,s in cat.orig.items()))
    print(Counter(q["decision"] for q in rows),Counter(q["module"] for q in rows if q["text"]))
    print(Counter((h["kind"],h["contains"])for h in hits))


if __name__=="__main__":
    main()
