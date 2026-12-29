"""Re-evaluate E1-3 condition rows against the two in-memory trial faces."""
import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify import Pixels, open_env, fit
from fixed_inputs import (KURLAND, ROLES, SCALES, FOCUS, build, resources, rules,
                          require, csv_bytes, js, write_or_verify)
import p3_panels as p


class Variant:
    """Use identical game data, CSS, dictionary and renderer with separate font handles."""
    def __init__(self, env):
        self.env = env

    def __getattr__(self, key):
        return getattr(self.env, key)

    def pxwidth(self, control, scale, profile, text, strike=False):
        file, px = self.env.face(control, scale, profile)
        if file in ROLES.values():
            file = "trial/" + file
        return self.env.measure(file, px, text, strike)


class Check:
    def __init__(self, scale, env):
        self.scale, self.env = scale, env
        self.cases, self.pairs = Counter(), set()
        self.changed, self.others = [], set()
        self.table = rules()
        self.off = Counter()

    def add(self, key, cid, state, metrics, origin, **extra):
        old, new = metrics["stable"], metrics["trial"]
        if key != KURLAND:
            self.cases[cid] += 1
            self.pairs.add((key, cid))
        role = {p.SCORE: "Score", p.BONUS: "Bonus"}.get(cid)
        title = old["text"]
        z = self.scale
        if old["used"] > old["limit"]:
            self.off["stable"] += 1
        if new["used"] > new["limit"]:
            self.off["trial"] += 1
        if not role or title not in self.table[role]:
            require(old == new, ("outside scope", key, cid, state, old, new))
            if role == "Score":
                self.others.add(title)
            return
        require(old | {"used": new["used"]} == new, ("adjacent field changed", old, new))
        require(self.env.face(cid, z, "enhanced")[0] == ROLES[role], "unexpected face")
        gap = new["limit"] - new["used"]
        require(gap > 0, ("panel collision", z, key, state, new))
        self.changed.append(dict(
            scale=z, scene=origin["scene"], faction=origin["faction"], rank=origin["rank"],
            key=key, face=role, source=title, display=self.table[role][title], state=state,
            strike=origin["strike"], turn=origin["turn"], evidence=origin["evidence"],
            rail=old.get("rail", 0), side=old["side"], side_px=old["side_px"],
            value=old.get("value", ""), value_px=old.get("value_px", 0), limit=old["limit"],
            stable=old["used"], trial=new["used"], old_gap=old["limit"]-old["used"], gap=gap))

    def finish(self, px):
        rows = self.changed
        require({(r["face"], r["source"]) for r in rows} ==
                {(k, n) for k, group in self.table.items() for n in group}, "unseen target")
        face, size = self.env.face(p.SCORE, self.scale, "enhanced")
        for title in sorted(self.others):
            for strike in (False, True):
                require(px.run(face, size, title, strike) == px.run("trial/"+face, size, title, strike),
                        ("other score bitmap changed", self.scale, title, strike))
        tallinn = {(r["old_gap"], r["gap"]) for r in rows if r["source"] == FOCUS[2]
                   and r["value"] == "20/20"}
        require(tallinn == {dict(zip(SCALES, [(4, 36), (12, 61), (6, 71)]))[self.scale]},
                ("A4 cross-check", tallinn))
        return dict(controls=self.cases, checks=self.cases.total(), literal_checks=sum(
                    r["key"] == KURLAND for r in rows), min_trial_gap=min(r["gap"] for r in rows),
                    targeted_by_face=Counter(r["face"] for r in rows),
                    targeted_by_evidence=Counter(r["evidence"] for r in rows),
                    other_score_names=len(self.others), unchanged_score_bitmaps=len(self.others)*2,
                    overflow_by_profile=dict(stable=0, trial=0) | self.off)


def panel_replay():
    original = resources()
    trial = build(original)
    records, report = [], {}
    with open_env() as env:
        for name in ROLES.values():
            require(env.raster.files[name] == original[name], name)
        fit(env, trial)
        px = Pixels(env)
        data, stats = p.inputs(env), {}
        events = p._rows(env, data, stats)
        _, pairs, rates, totals = p._inputs(env)
        for z in SCALES:
            out = Check(z, env)
            runs = dict(stable=p.Runs(env, data, z, "enhanced"),
                        trial=p.Runs(Variant(env), data, z, "enhanced"))
            try:
                literals = {k: dict(samples=0, score_min={}, objective_min={}) for k in stats["literals"]}
                p._objectives(out, events, runs, literals)
                p._labels(out, events, runs)
                p._results(out, runs)
                p._totals(out, runs, rates, totals)
                # E1 counts dictionary keys only. Report the literal name separately on both pages.
                require(out.pairs == pairs and set(literals) == {KURLAND}, "E1 coverage changed")
                for (key, event), example in events.items():
                    if key == KURLAND:
                        require(not event.primary, "unexpected Kurland placement")
                        both = {name: run.objective(key, event) for name, run in runs.items()}
                        for i, cid in enumerate((p.BONUS, p.SCORE)):
                            out.add(key, cid, event.status, {k: v[i] for k, v in both.items()},
                                    p._origin(example, event))
                require(runs["stable"].summary() == runs["trial"].summary(), "rail change")
                report[z] = out.finish(px) | dict(layout=runs["stable"].summary())
                records.extend(out.changed)
                print(z, report[z], flush=True)
            finally:
                for run in runs.values():
                    run.close()
    require(sum(v["checks"] for v in report.values()) == 235206, "E1 control count")
    return {"panels.json": js(dict(scales=report, live_game_tested=False)),
            "changed_rows.csv": csv_bytes(records)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    write_or_verify(panel_replay(), parser.parse_args().record)
