"""Replay E1 and D1 with the same measuring routines used by T2. Never modify any installed resources."""
import argparse
from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from baseline import table,outputs,require


def run(mode):
    scope=table(D/"proposals.csv")+table(D/"linked.csv")
    titles=[r for r in scope if r["k"].startswith("id_unit_name_brief_")]
    require({int(x["n"]) for x in titles}=={14906,15655,16657},"部队联动范围")
    # E1 and D1 each import their own different module named probe.
    if mode=="e1":
        from t2 import measure
        return measure.check(scope)
    from t2 import measure_d1
    return measure_d1.run(titles)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--record",action="store_true")
    p.add_argument("mode",choices=["e1","d1"])
    args=p.parse_args()
    outputs(D/"layout",run(args.mode),args.record)
