"""Append Smiley Sans v2.0.1 glyphs before compiling Alpha's whole-title rules.

The 711-codepoint default is the pixel-preserving comparison. Alpha uses full=True
and corrects one additional title after rechecking the source-wide face.
"""
from copy import copy
from hashlib import sha256
from io import BytesIO

BASE_SHA = "b811e8bc280d87575c09664a284cc2b2f428dccea6c96e6735a8c6c6ceab7b79"
SOURCE_SHA = "b447d7e781f08bc95c4c9f23ba71ed2b8ebb639aa7184485c71c4ca5afcd25c4"
# Including lowercase j changes the existing f at 22/33 px and b/d at 44 px.
EXTRA = frozenset("联挪社会共") | (frozenset(map(chr, range(32, 127))) - {"j"})

# GameProxy.get_security_unit_next_names:558-564 and the deployment preview
# use id_{nationality}_name_brief literally. First generated index, empty pool.
# Missing keys below are diagnostics, not claims that a scenario allows deployment.
SECURITY_DIAGNOSTICS = ("第1ERR: id_polish_s_name_brief警卫队", "第1ERR: id_portugese_name_brief警卫队")
SECURITY_TITLES = ("第1苏联警卫队", "第1挪威警卫队", "第1意大利社会共和国警卫队",
                   "第1德国警卫队", *SECURITY_DIAGNOSTICS)

# Game.get_tactical_unit_object:1683 reads campaign.units[unit_id]. The first
# five cards occur in france/west, then blitzkrieg/fox, ardennes and moscow.
TACTICAL_IDS = (11438, 12596, 13705, 11674, 16599, 15366, 16537, 11699)
TACTICAL_TITLES = ("波兰第1伞兵旅", "第2独立伞兵旅", "第517伞兵团战斗队", "第1突击旅",
                   "美国两栖团战斗队", "空降猎兵团", "“大理石”突击群", "第204空降旅")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def _verify(before, upstream, after, mapping):
    """Compare serialized tables and metrics, not just in-memory glyph objects."""
    prior = before.getGlyphOrder()
    check(after.getGlyphOrder()[:len(prior)] == prior, "Existing GIDs changed")
    check(after.getBestCmap() == mapping and "GSUB" not in after, "Invalid expanded master")
    check(len(set(mapping.values())) == len(mapping), "Cmap aliases may weaken GSUB boundaries")
    for tag in ("GPOS", "GDEF", "name"):
        check(before.reader[tag] == after.reader[tag], f"{tag} changed")
    old, new = before["loca"].locations, after["loca"].locations
    binary = after.reader["glyf"]
    check(new[:len(old)] == old and binary[:old[-1]] == before.reader["glyf"],
          "Existing outlines changed")
    for tag in ("hmtx", "vmtx"):
        metrics = after[tag].metrics
        check(all(metrics[g] == pair for g, pair in before[tag].metrics.items()),
              f"Existing {tag} changed")
    src_map, src_data = upstream.getBestCmap(), upstream.reader["glyf"]
    src_offsets = upstream["loca"].locations
    for cp in mapping.keys() - before.getBestCmap().keys():
        source, target = src_map[cp], mapping[cp]
        i, j = upstream.getGlyphID(source), after.getGlyphID(target)
        check(src_data[src_offsets[i]:src_offsets[i+1]] == binary[new[j]:new[j+1]]
              and all(upstream[t].metrics[source] == after[t].metrics[target] for t in ("hmtx", "vmtx")),
              f"Unexpected outline or metrics at U+{cp:04X}")


def extend(base: bytes, source: bytes, *, full=False) -> bytes:
    """Accept only the archived no-GSUB replay master and matching upstream TTF."""
    check(sha256(base).hexdigest() == BASE_SHA, "Use d1_replay.expanded_base before GSUB")
    check(sha256(source).hexdigest() == SOURCE_SHA, "Wrong Smiley Sans v2.0.1 source")
    from fontTools.ttLib import TTFont

    font = TTFont(BytesIO(base), recalcTimestamp=False)
    upstream = TTFont(BytesIO(source), recalcTimestamp=False)
    order = font.getGlyphOrder().copy()
    existing = set(order)
    mapping = font.getBestCmap().copy()
    available = upstream.getBestCmap()
    requested = set(available) if full else set(map(ord, EXTRA))
    check(requested <= available.keys(), "Missing source glyphs")
    for cp in requested - mapping.keys():
        # Source maps U+00A0 to space. Keep U+0020 unique for the prefix guard.
        mapping[cp] = "uni00A0" if cp == 0xA0 else available[cp]
    additions = set(mapping.values()) - existing
    for name in (*upstream.getGlyphOrder(), "uni00A0"):
        if name not in additions:
            continue
        original = "space" if name == "uni00A0" else name
        glyph = upstream["glyf"].glyphs[original]
        check(not glyph.isComposite(), "Cannot append a GID-dependent composite")
        font["glyf"][name] = copy(glyph)
        for tag in ("hmtx", "vmtx"):
            font[tag].metrics[name] = upstream[tag].metrics[original]
        order.append(name)
    font.setGlyphOrder(order)
    # Preserve the source's format 12 subtables for the 200 supplementary codes.
    if full:
        font["cmap"].tables = [copy(t) for t in upstream["cmap"].tables]
        for field in ("ulUnicodeRange1", "ulUnicodeRange2", "ulUnicodeRange3", "ulUnicodeRange4",
                      "ulCodePageRange1", "ulCodePageRange2"):
            setattr(font["OS/2"], field, getattr(upstream["OS/2"], field))
    for table in font["cmap"].tables:
        table.cmap = {cp: name for cp, name in mapping.items() if table.format == 12 or cp < 0xFFFF}
    output = BytesIO()
    font.save(output)
    blob = output.getvalue()
    with TTFont(BytesIO(base)) as before, TTFont(BytesIO(blob)) as after:
        _verify(before, upstream, after, mapping)
    return blob
