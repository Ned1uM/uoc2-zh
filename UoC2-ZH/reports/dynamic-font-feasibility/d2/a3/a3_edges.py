"""Inspect adjacent glyphs in the two eleven-Han primary titles, before a strike bar."""
from itertools import accumulate

# Units per 1,000 em subtracted from each scaled advance. Both names give
# the leading pair 35 units more and recover that space later in the line.
TRACKS = {
    "克拉斯诺格瓦尔杰伊斯克": (-15, 20, 20, 20, 20, 20, 20, 20, 38, 37, 0),
    "克拉斯诺阿尔梅伊斯科耶": (-15, 20, 20, 20, 55, 20, 20, 20, 20, 20, 0),
}
A2_TRACKS = (25,) * 10 + (0,)


def _scan(bitmap, px, advance, tracks):
    # Hinting can shift the nominal break by one pixel. Use the weakest
    # of three dividers, measuring the strongest bridge across each one.
    stops = list(accumulate(advance - t for t in tracks))
    width = len(bitmap[0])
    if abs(width - stops[-1] * px / 1000) > 1:
        raise ValueError(f"Unexpected eleven-character advance at {px}px: {width}")
    values = []
    for stop in stops[:-1]:
        center = round(stop * px / 1000)
        values.append(min(max(min(line[x-1], line[x]) for line in bitmap)
                          for x in range(center-1, center+2)))
    return dict(width_px=width, bridge_alpha=values, first_pair=values[0], maximum=max(values))


def verify(raster):
    """A2 and A3 whole-title masks at the three tested sizes. No viewer judgement."""
    titles = {}
    for text, tracks in TRACKS.items():
        if len(text) != len(tracks) or tracks[-1] or sum(tracks) != 200:
            raise ValueError(f"Unexpected tracking plan for {text}")
        samples = {}
        for scale, px, expected in ((100, 16, 119), (150, 24, 180), (200, 32, 240)):
            old = _scan(raster.bitmap("old_primary", px, text), px, 650, A2_TRACKS)
            new = _scan(raster.bitmap("primary", px, text), px, 700, tracks)
            if new["width_px"] != expected or new["maximum"] >= 128 or new["first_pair"] >= old["first_pair"]:
                raise ValueError(f"Unexpected primary glyph spacing for {text} at {scale}%: {old}, {new}")
            samples[str(scale)] = dict(a2=old, a3=new)
        titles[text] = dict(boundaries=[text[i:i+2] for i in range(len(text)-1)], scales=samples)
    return dict(titles=titles, threshold=128,
                scope="Unstruck whole names. Bridge alpha uses the weakest divider within one pixel of each advance.",
                units="The peak shared alpha of horizontally adjacent pixels, on a 0 to 255 scale.")
