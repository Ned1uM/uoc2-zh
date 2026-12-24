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
    pairs = [(n, b, kind, data.titles[a], data.titles[b], old, new)
             for n, a, b, kind, old, new in records(data, review)]
    return compare_rows(rt, work, data, active, chosen, pairs,
                        previous_edition=package.A4, current_edition=package.A5, stem="d1-a5")


def compare_rows(rt, work, data, active, chosen, pairs, *, previous_edition, current_edition, stem,
                 headings=None, before_bounds=False):
    """Render paired titles with each edition's shipped font, anchor and spelling."""
    info = json.loads((previous_edition.release / "manifest.json").read_bytes())
    blob = (previous_edition.release / info["archive"]).read_bytes()
    require(ab.sha(blob) == info["zip_sha256"], f"Changed {previous_edition.family} archive")
    font = package.read_zip(blob, edition=previous_edition)[previous_edition.font]
    paths, previous = paint.isolated(rt, work, "StableSample", font)
    current = active[1]
    require(previous["unit_type_font"] == current["unit_type_font"] and
            previous["unit_type_h"] == current["unit_type_h"] == 48, "Subtitle style changed")
    require(current["unit_h"] == current_edition.unit_h, "Unexpected active title anchor")
    outputs, samples = {}, {}
    with paint.painter(rt, paths) as before, paint.painter(rt, active[0]) as after:
        for index, scale in enumerate(vertical.SCALES):
            rows = {}
            for n, b, kind, old_title, new_title, old, new in pairs:
                desc, = data.resources[kind]["definitions"]
                unit = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / desc["source"]).read_bytes())
                color = current["unit_type_colors"][unit["faction"]]
                x = data.layouts[scale]["title_anchor_after_shadow"][0]
                at = (x, current["unit_h"]*scale//100)
                old_at = (x, previous_edition.unit_h*scale//100)
                old_rec, old_ink = before(previous["unit_font"], old_title, scale, old_at)
                rec, ink = after(current["unit_font"], new_title, scale, at)
                plain = after(paint.without_shadow(current["unit_font"]), new_title, scale, at)
                anchor = x, 48*scale//100
                prev, left = before(previous["unit_type_font"], old, scale, anchor, color)
                sub, right = after(current["unit_type_font"], new, scale, anchor, color)
                r = chosen[b][1][index]
                require(rec["ink"]["bounds"] == r.bounds and vertical.fingerprint(rec, ink, *plain) == r.digest
                        and old_rec["font"] == "StableSample-Bold.ttf"
                        and rec["font"] == Path(current_edition.font).name
                        and not any(row["missing"] for row in (old_rec, rec, prev, sub)),
                        f"Sample drift at {n}/{scale}")
                details = dict(test_n=b, kind=kind, before=old_title, after=new_title,
                    before_subtitle=old, after_subtitle=new, bounds=r.bounds,
                    subtitle_bounds=sub["ink"]["bounds"], min_subtitle=r.subtitle, min_marker=r.marker)
                if before_bounds:
                    details["before_bounds"] = old_rec["ink"]["bounds"]
                    details["before_subtitle_bounds"] = prev["ink"]["bounds"]
                    details["dy"] = r.bounds[1] - details["before_bounds"][1]
                samples.setdefault(str(n), {})[str(scale)] = details
                rows[n] = old_ink, ink, left, right
            outputs[f"{stem}-{scale}.png"] = sheet.board(rt, scale, rows, review=True, headings=headings)
    return outputs, samples
