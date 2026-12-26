"""Independently remeasure the ten Alpha 2 titles below 75% at UI 150%."""
from collections import Counter, defaultdict
from fractions import Fraction

# Locked against the v1.5.3 stock table and Alpha 2 widths. Include a whole
# string once per field, even if it occurs in multiple scenes or phases.
# Values: original width, original ink height, Alpha 2 width, Alpha 2 ink height.
PLACE = "克拉斯诺格瓦尔杰伊斯克"
NORDLAND = "肃清党卫军第11“北欧”志愿装甲掷弹兵师"
LOCKED = {
    ("primary", PLACE): (264, 24, 166, 18),
    ("primary", "克拉斯诺阿尔梅伊斯科耶"): (264, 24, 166, 18),
    ("primary", "卡梅涅茨-波杜尔斯基"): (224, 24, 165, 18),
    ("primary", "科尔松-舍夫琴科夫斯基"): (248, 24, 166, 18),
    ("primary", "第聂伯罗彼得罗夫斯克"): (240, 24, 164, 18),
    ("primary", "莫吉廖夫-波杜尔斯基"): (224, 24, 165, 18),
    ("bonus", NORDLAND): (402, 21, 251, 17),
    ("score", PLACE): (242, 22, 173, 18),
    ("score", "Destroy " + NORDLAND): (513, 25, 267, 20),
    ("score", "英国皇家空军阿米里亚机场"): (264, 22, 173, 18),
}
PX = {"primary": 24, "bonus": 21, "score": 22}


def _body(raster, style, px, text):
    missing = raster.missing(style, px, set(text))
    if missing:
        raise ValueError(f"Missing glyphs on {style} for {text!r}: {missing}")
    bitmap = raster.bitmap(style, px, text)
    ink = [y for y, row in enumerate(bitmap) if any(row)]
    if not ink or len(bitmap[0]) != raster.width(style, px, text):
        raise ValueError(f"Empty or inconsistent body mask on {style} for {text!r}")
    alpha = b"".join(bitmap)
    return bitmap, dict(width=len(bitmap[0]), ink_height=ink[-1] - ink[0] + 1,
                        ink_pixels=len(alpha) - alpha.count(0), alpha_sum=sum(alpha))


def verify(raster, rows):
    """Measure plain masks. Track all represented states separately from the ink."""
    groups = defaultdict(list)
    for row in rows:
        if row["panel"] in PX:
            groups[row["panel"], row["name"]].append(row)
    if len(groups) != 2844 or any(all(r["strike"] for r in group) for group in groups.values()):
        raise ValueError("Expected 2,844 stock titles with unstruck samples")

    def below(panel, text, style):
        px = PX[panel]
        return 4 * raster.width(style, px, text) < 3 * raster.width("Bold", px, text)

    old = {(p, t) for p, t in groups if below(p, t, "old_" + p)}
    if old != LOCKED.keys():
        raise ValueError(f"Alpha 2 below-75% inventory changed: {sorted(old ^ LOCKED.keys())}")
    current = {(p, t) for p, t in groups if below(p, t, p)}

    samples = []
    for panel, text in sorted(old, key=lambda k: (Fraction(LOCKED[k][2], LOCKED[k][0]), k)):
        hits = groups[panel, text]
        states = Counter((r["scene"], r["phase"], r["state"], r["strike"]) for r in hits)
        sample = dict(panel=panel, name=text, px=PX[panel], rows=len(hits),
                      scenes=sorted({r["scene"] for r in hits}),
                      states=[dict(scene=s, phase=p, state=st, strike=strike, rows=n)
                              for (s, p, st, strike), n in sorted(states.items())])
        for version, face in (("source", "Bold"), ("a2", "old_" + panel), ("a3", panel)):
            mask, metrics = _body(raster, face, PX[panel], text)
            if version == "source":
                original_mask, source = mask, metrics
            metrics.update(width_ratio=round(metrics["width"] / source["width"], 5),
                           opaque_equivalent_px=round(metrics["alpha_sum"] / 255, 2),
                           opaque_ratio=round(metrics["alpha_sum"] / source["alpha_sum"], 5),
                           identical_to_source=mask == original_mask)
            sample[version] = metrics
        previous, after = sample["a2"], sample["a3"]
        if (source["width"], source["ink_height"], previous["width"], previous["ink_height"]) != LOCKED[panel, text]:
            raise ValueError(f"Original or Alpha 2 body dimensions changed: {panel} {text!r}")
        sample.update(width_change_px=after["width"] - previous["width"],
                      ink_height_change_px=after["ink_height"] - previous["ink_height"],
                      opaque_change_px=round((after["alpha_sum"] - previous["alpha_sum"]) / 255, 2))
        samples.append(sample)

    summary = dict(titles_scanned=len(groups), a2_below_75=len(old), a3_below_75=len(current),
                   still_below_75=len(old & current), newly_below_75=len(current - old),
                   original_masks=sum(row["a3"]["identical_to_source"] for row in samples),
                   wider=sum(row["width_change_px"] > 0 for row in samples),
                   taller=sum(row["ink_height_change_px"] > 0 for row in samples),
                   greater_alpha_mass=sum(row["a3"]["alpha_sum"] > row["a2"]["alpha_sum"] for row in samples),
                   rows=sum(row["rows"] for row in samples))
    if summary["rows"] != 82:
        raise ValueError("Stock state coverage changed for the ten Alpha 2 titles")
    return dict(scale=150, summary=summary, samples=samples,
                scope="Unstruck title masks only. States include all layout samples, not gameplay outcomes.",
                units="Ink pixels count nonzero alpha. Opaque area = alpha sum / 255. Ratios use unrounded source data.",
                identity="Identical full SDL_ttf bitmap at this size, not an outline comparison or a legibility rating.")
