"""Replay the original title choices with coverage of the excluded Latin outputs."""
import csv
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_profiles as profiles
from d1_paint import require, run_cli


def sha(data):
    return hashlib.sha256(data).hexdigest()


def baseline():
    report = json.loads((HERE / "d1-profiles.json").read_bytes())

    def table(label):
        name = f"d1-profiles-{label}.csv"
        path = HERE / name
        require(sha(path.read_bytes()) == report["csv_sha256"][name], f"Stale {name}")
        with path.open(encoding="utf8", newline="") as stream:
            return list(csv.DictReader(stream))

    selected = {int(r["n"]): r["tier"] for r in table("selected") if r["tier"] != "control"}
    failures = {int(r["n"]) for r in table("failed")}
    require(len(selected) == report["counts"]["titles_changed"] and
            len(failures) == report["titles"] - report["counts"]["titles_pass"], "Stale assignments")
    require(set(selected.values()) <= set(profiles.ORDER), "Unsupported archived tier")
    return report, selected, failures


def fallback_words():
    """Use the output after inheritance, not every raw dictionary key."""
    fields = json.loads((HERE / "d1-fallback.json").read_bytes())["fields"]
    words, translated = {}, set()
    for field in fields.values():
        for rec in field["occurrences"]:
            text = rec["production_lookup_result"]
            category = rec["static_lookup_class"]
            if category == "inherited_translated":
                translated.add(text)
            else:
                group = {"inherited_literal": "literal", "literal_definition": "literal",
                         "unresolved_id_definition": "diagnostic"}[category]
                require(words.setdefault(text, group) == group, "Conflicting fallback type")
    return words, translated


def expanded_base(sources, titles):
    import d1_spacing as sp
    words, translated = fallback_words()
    require(translated <= set(titles.values()) and not words.keys() & set(titles.values()),
            "Review the inheritance and diagnostic groups")
    original = set("".join(titles.values()))
    expanded = original | set("".join(words))
    require(len(original) == 662 and expanded - original == set(":efgnrst"),
            "Title or fallback inventory changed")
    require(expanded <= sp.upright.source_coverage(sources["smiley"]), "Source lacks fallback glyphs")
    with patch.dict(sp.ctx.TIERS, extra=(17, 0.72)):
        control = sp.ctx.build_faces(sources["smiley"], expanded)["control"]
    return sp.add_spacing_glyphs(sp.optical.add_optical_glyphs(control))


def fallback_metrics(render, unit, inputs):
    """Width is a lower bound on space needed. No type or portrait is assumed."""
    metrics = {}
    for text, group in sorted(fallback_words()[0].items()):
        row = metrics[text] = dict(group=group, widths=[], left=[], pixels=[])
        for scale in profiles.gap.SCALES:
            layout = inputs.layouts[scale]
            at = layout["title_anchor_after_shadow"][0], profiles.pos.anchor_for(profiles.ANCHOR, scale)
            rec, _ = render(unit["unit_font"], text, scale, at)
            require(not rec["missing"] and rec["px"] == layout["title_font_size_px"],
                    "Missing fallback glyph or wrong size")
            row["widths"].append(rec["painted_rect"][2])
            row["left"].append(rec["ink"]["bounds"][0] - layout["border"])
            row["pixels"].append(rec["ink"]["sha256"])
    return metrics


def activate(rt, work, inputs, family, blob):
    """Load a cold, isolated sample. Preserve every non-title style field."""
    paths, _ = profiles.paint.isolated(rt, work, family, blob)
    trial = work / "mods" / family / rt.iso.PATCH
    require(trial.resolve() == trial and trial.is_file(), "Unexpected patch path")
    trial.write_text(f"unit_font:\n  font_family: {family}\nunit_h: {profiles.ANCHOR}\n", encoding="utf8")
    _, unit = rt.iso.load_style(paths, "unit.yml")
    require(unit == {**inputs.unit, "unit_font": {**inputs.unit["unit_font"], "font_family": family},
                     "unit_h": profiles.ANCHOR}, "Unexpected control change")
    return paths, unit


def raster_line(n, signature):
    """Same digest input as d1_profiles.verify, including tuple representation."""
    pair = tuple((width, pixels) for width, pixels in signature)
    return f"{n} {pair}\n".encode()


def initial_pass(rt, work, inputs, family, base, mapping):
    import d1_spacing as sp
    blob = sp.build_from_spaced(base, mapping)
    paths, unit = activate(rt, work, inputs, family, blob)
    signatures, failed, raster = {}, {}, hashlib.sha256()
    with profiles.paint.painter(rt, paths) as render:
        coverage = fallback_metrics(render, unit, inputs) if family == "D1LatinMix" else None
        for n in sorted(inputs.titles):
            data = profiles.measure(render, inputs, n, unit["unit_font"], unit["unit_h"])
            signatures[n] = profiles.signature(data)
            raster.update(raster_line(n, signatures[n]))
            gaps = profiles.margins_for(inputs, data, profiles.types_for(inputs, n))
            if not profiles.fits(gaps):
                failed[n] = gaps
    print(family, len(failed), raster.hexdigest(), flush=True)
    return signatures, failed, raster.hexdigest(), sha(blob), coverage


def outputs(sources):
    """Compare 670-codepoint corpus replay with the archived 662-codepoint mixed raster."""
    import d1_prefix as prefix
    report, selected, failures = baseline()
    with profiles.paint.runtime() as rt, profiles.paint.scratch_space() as work:
        inputs = profiles.load_all(rt, work, sources, build_fonts=False)
        small = prefix.base_font(sources["smiley"], inputs.titles.values())
        mapping = {inputs.titles[n]: tier for n, tier in selected.items()}
        old, failed, digest, font_digest, _ = initial_pass(rt, work, inputs, "D1Original", small, mapping)
        require(digest == report["mixed_raster_sha256"] and font_digest == report["mixed_font_sha256"]
                and failures == set(failed), "Original profile evidence changed")
        base = expanded_base(sources, inputs.titles)
        paths, unit = activate(rt, work, inputs, "D1LatinBase", base)
        with profiles.paint.painter(rt, paths) as render:
            plain = fallback_metrics(render, unit, inputs)
        new, missed, extended_digest, font_extended, coverage = initial_pass(
            rt, work, inputs, "D1LatinMix", base, mapping)
        require(coverage == plain, "Rule hit on non-title text")
        _, original = profiles.paint.isolated(rt, work)
        require(original == inputs.unit, "Failed to unload the isolated title style")
        profiles.check_assets(rt, inputs)
        require(rt.iso.digest(inputs.catalog) == report["assets_sha256"], "Changed layout assets")
    added = sorted(missed.keys() - failures)
    recovered = sorted(failures - missed.keys())
    print("New misses", added, "new fits", recovered)
    monitored = sorted(failures | missed.keys())
    record = dict(build=report["build"], live=False, control_restored=True, added=":efgnrst",
                  codepoints=670, titles=len(inputs.titles), raster_sha256=digest,
                  expanded_base_sha256=sha(base), expanded_raster_sha256=extended_digest,
                  expanded_mix_sha256=font_extended,
                  raster_changed=sum(old[n] != new[n] for n in old),
                  width_changed=sum(any(x[0] != y[0] for x, y in zip(old[n], new[n])) for n in old),
                  new_failures={n: missed[n] for n in added}, recovered=recovered,
                  inputs={name: sha((HERE / name).read_bytes()) for name in
                          ("d1-profiles.json", "d1-roster.json", "d1-fallback.json")},
                  fallback=plain, original={n: old[n] for n in monitored},
                  extended={n: new[n] for n in monitored})
    return {"d1-replay.json": (json.dumps(record, indent=2)+"\n").encode()}


if __name__ == "__main__":
    run_cli(outputs)
