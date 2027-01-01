"""Validate T0 to T4 and prepare immutable inputs for cross-module checks, in memory only."""
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import (STAGE,STATUS,WORK,ZH,REPORTS,E1,BASE,BUILD,PINS,sha,table,read,outputs,
                      sheet,js,require,parts,controls)

from delta import parse,scan,yaml
from supplements import reviewed_supplements,check_stock_keys,check_dictionary_keys
from collections import Counter,defaultdict
import csv

FILES=("t1/proposals","t2/proposals","t3/proposals","t3/linked","t4/proposals","t4/linked")
T4_BASE="eb18fd885ae6138a07bd6baf040ad38789363afe"


def valid(en,s):
    return (s.strip() and "\0" not in s and "\r" not in s and "\ufffd" not in s and
            parts(en)==parts(s) and controls(en)==controls(s) and en.count("\n")==s.count("\n")
            and en.endswith("\n")==s.endswith("\n"))


class Corpus:
    def __init__(self):
        require(all(sha(p)==PINS[p] for p in (STATUS,WORK)), "工作词典或分片索引变化")
        require(sha(STAGE/"inventory.csv")==read(STAGE/"summary.json")["evidence"]["inventory.csv"],"T0 索引变化")
        entries=read(STATUS)["entries"]
        self.rows={r["n"]:r for r in entries}
        self.meta={int(r["n"]):r for r in table(STAGE/"inventory.csv") if r["n"]}
        self.eng={n:r["en"] for n,r in self.rows.items() if r["en"] is not None}
        self.raw={n:r["text"] for n,r in self.rows.items()}
        require(len(self.rows)==len(self.meta)==16841 and len(self.eng)==16805,"分支")
        self.ids={r["k"]:n for n,r in self.rows.items()}
        self.latest={}
        self.input_hashes={}
        for fold in ("t1","t2","t3","t4","t4/milestones"):
            path=D.parent/fold/"decisions.csv"
            self.input_hashes[fold+"/decisions.csv"]=sha(path)
            for r in table(path):
                n=int(r["n"])
                require(n in self.eng and r["k"]==self.rows[n]["k"] and
                        ((n in self.latest)==(fold=="t4/milestones")),("T1 至 T4 归属",n))
                self.latest[n]=r["decision"]
        self.initial={}
        for name in FILES:
            path=D.parent/(name+".csv")
            self.input_hashes[name+".csv"]=sha(path)
            for r in table(path):
                n=int(r["n"])
                require(n not in self.initial and self.rows[n]["k"]==r["k"] and r["before"]==self.raw[n]
                        and valid(self.eng[n],r["text"]) and r["text"]!=r["before"],("叠加输入",n))
                self.initial[n]=dict(source=name,**r)
                self.latest[n]="建议修改"
        receipt=read(D.parent/"t4/acceptance.json")
        require(len(self.initial)==receipt["proposed_total"]==570 and self.latest.keys()==self.eng.keys()
                and Counter(self.latest.values())==receipt["t1_to_t4_latest_dispositions"],"T4 复核口径")
        self.draft=self.raw|{n:r["text"] for n,r in self.initial.items()}
        self.protected={n for n,r in self.meta.items() if r["protected"]=="1"}
        require(len(self.protected)==50 and self.protected & self.initial.keys()=={8368,8641},"保留原始样本")

    def stage5(self):
        rows=table(D/"proposals.csv")
        after=self.draft.copy()
        edits={}
        for r in rows:
            n=int(r["n"])
            require(n in self.eng and n not in self.protected and n not in edits and
                    self.rows[n]["k"]==r["k"] and self.draft[n]==r["before"] and r["text"]!=r["before"]
                    and r["priority"] in ("P1","P2","P3") and valid(self.eng[n],r["text"]),("T5 范围",n))
            after[n]=r["text"]
            edits[n]=r
        return after,edits

    def delta(self,after):
        return [dict(n=n,k=self.rows[n]["k"],before=self.raw[n],text=s) for n,s in sorted(after.items()) if s!=self.raw[n]]


def lines(p):
    import json
    return [json.loads(s) for s in p.read_text(encoding="utf-8-sig").splitlines()]


def run(build):
    import argparse
    cli=argparse.ArgumentParser()
    cli.add_argument("--record",action="store_true",help="只重建 T5 报告")
    args=cli.parse_args()
    outputs(D,build(),args.record)
