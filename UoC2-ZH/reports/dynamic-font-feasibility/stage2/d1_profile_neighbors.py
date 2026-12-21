"""Audit punctuation neighbors for the selected tight tiers, without changing selection."""
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_paint as paint


def outputs(sources):
    """Check actual tight selections at both scales against the archived inventory."""
    import d1_spacing as sp
    from fontTools.ttLib import TTFont

    report = json.loads((HERE / "d1-profiles.json").read_bytes())
    name = "d1-profiles-selected.csv"
    raw = (HERE / name).read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    paint.require(report["csv_sha256"][name] == digest, "Selection changed")
    choices = {int(row["n"]): row["tier"] for row in csv.DictReader(StringIO(raw.decode()))
               if row["tier"].endswith("tight")}
    paint.require(len(choices) == report["counts"]["titles_tight"], "Tight title count changed")
    corpus, _ = sp.pop.population()
    titles = {title.n: title.text for title in corpus}
    faces = sp.pop.build_population_faces(sources, set("".join(titles.values())))
    spaced = sp.add_spacing_glyphs(sp.optical.add_optical_glyphs(faces["smiley"]["control"]))
    results = dict(live=False, selection_sha256=digest, tight_titles=len(choices), sizes={})
    with paint.runtime() as rt, TTFont(BytesIO(spaced), lazy=True) as font:
        glyphs = font.getGlyphSet()
        for px in sp.pop.SIZES:
            item = results["sizes"][px] = dict(neighbors=0, shared=0, substantial=0,
                                               crossing_8x=0, inspect=[])
            for n, tier in sorted(choices.items()):
                args = (rt.cairo, font, glyphs, titles[n], tier, px)
                rows = sp.contour_overlap(*args)
                paint.require(rows, "No punctuation neighbors for tight title")
                item["neighbors"] += len(rows)
                for row in rows:
                    if not row["alpha_overlap"]:
                        continue
                    item["shared"] += 1
                    crossing = sp.contour_overlap(*args, sample=8, only=row["at"])[0]["alpha_overlap"]
                    item["substantial"] += bool(row["substantial_overlap"])
                    item["crossing_8x"] += bool(crossing)
                    if crossing or row["substantial_overlap"]:
                        item["inspect"].append(dict(n=n, tier=tier, crossing_pixels=crossing, **row))
    return {"d1-profile-neighbors.json": (json.dumps(results, ensure_ascii=False, indent=2)+"\n").encode()}


if __name__ == "__main__":
    paint.run_cli(outputs)
