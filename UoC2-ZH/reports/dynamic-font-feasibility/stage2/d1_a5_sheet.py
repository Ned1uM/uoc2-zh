"""Native, unscaled samples of the stable and reviewed label pairs in isolated D1 archives."""
import json
from pathlib import Path

import d1_a4_sheet as sheet
import d1_a4_select as vertical
import d1_paint as paint
import d1_serif as ab
import d1_serif_package as package
from d1_paint import require


# Original translation IDs, not the internal IDs assigned to the union of titles.
CASES = (16389, 16401, 16394, 16719, 16731, 16721, 16396, 13415, 16437, 11236, 13806)


def records(data, review):
    for n in CASES:
        row = review["white"].get(str(n))
        if row:
            before, after, kind = row["base_n"], row["test_n"], row["direct"][0]
        else:
            before, after, kind = n, n, sheet.KINDS[n]
        require(kind in data.direct[before] & data.direct[after], f"Unmatched sample {n}")
        desc, = data.resources[kind]["definitions"]
        old = desc["zh_subtitle"]
        new = next((r["text"] for r in review["blue"].values() if kind in r["types"]), old)
        yield n, before, after, kind, old, new


def compare(rt, work, data, active, chosen, review):
    edition = package.A4
    info = json.loads((edition.release / "manifest.json").read_bytes())
    blob = (edition.release / info["archive"]).read_bytes()
    require(ab.sha(blob) == info["zip_sha256"], "Changed A4 archive")
    font = package.read_zip(blob, edition=edition)[edition.font]
    paths, previous = paint.isolated(rt, work, "StableSample", font)
    current = active[1]
    require(previous["unit_type_font"] == current["unit_type_font"] and
            previous["unit_type_h"] == current["unit_type_h"] == 48, "Subtitle style changed")
    outputs, samples = {}, {}
    with paint.painter(rt, paths) as before, paint.painter(rt, active[0]) as after:
        for index, scale in enumerate(vertical.SCALES):
            rows = {}
            for n, a, b, kind, old, new in records(data, review):
                desc, = data.resources[kind]["definitions"]
                unit = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / desc["source"]).read_bytes())
                color = current["unit_type_colors"][unit["faction"]]
                x = data.layouts[scale]["title_anchor_after_shadow"][0]
                at = (x, current["unit_h"]*scale//100)
                require(current["unit_h"] == edition.unit_h, "Different anchors")
                old_rec, old_ink = before(previous["unit_font"], data.titles[a], scale, at)
                rec, ink = after(current["unit_font"], data.titles[b], scale, at)
                plain = after(paint.without_shadow(current["unit_font"]), data.titles[b], scale, at)
                anchor = x, 48*scale//100
                prev, left = before(previous["unit_type_font"], old, scale, anchor, color)
                sub, right = after(current["unit_type_font"], new, scale, anchor, color)
                r = chosen[b][1][index]
                require(rec["ink"]["bounds"] == r.bounds and vertical.fingerprint(rec, ink, *plain) == r.digest
                        and old_rec["font"] == "StableSample-Bold.ttf" and rec["font"] == Path(package.A5.font).name
                        and not prev["missing"] and not sub["missing"], f"Sample drift at {n}/{scale}")
                samples.setdefault(str(n), {})[str(scale)] = dict(
                    test_n=b, kind=kind, before=data.titles[a], after=data.titles[b],
                    before_subtitle=old, after_subtitle=new, bounds=r.bounds,
                    subtitle_bounds=sub["ink"]["bounds"], min_subtitle=r.subtitle, min_marker=r.marker)
                rows[n] = old_ink, ink, left, right
            outputs[f"d1-a5-{scale}.png"] = sheet.board(rt, scale, rows, review=True)
    return outputs, samples
