"""Measure complete runs on the shipped SDL_ttf, including the actual atlas input."""
from collections import Counter
from contextlib import contextmanager
from csv import writer
import ctypes as ct
from hashlib import sha256
from io import BytesIO, StringIO

import a2_checks as check
import d1_context as native
import d1_serif_font as serif
import d2_cases
import d3_carriers as carriers
from d3_layout import layout
from d3_metrics import LONG, POPOV, TITLE, SCALES
import d3_metrics


def inventory(game, font, rows, reference):
    """Choose only by the UI 150% original frame. Recheck membership at the other scales."""
    counts = Counter(r["name"] for r in rows)
    if len(counts) != 288 or counts.total() != 2028:
        raise ValueError("Unexpected number of deployed names")
    stats = {}
    for scale in (150, 100, 200):
        by_label, template = d3_metrics.columns(game, font, scale, None, counts, ())
        stats[scale, 20] = by_label
        origin = reference["scales"][str(scale)]
        metrics = by_label[TITLE]
        wide = {t: v["width"] for t, v in metrics.items() if v["lost_ink_x"]}
        if (template["title_width"] != origin["width"]
                or d3_metrics._summary(metrics, counts) != origin["labels"]["20"]["title"]
                or set(wide) != {t for t, v in metrics.items() if v["width"] > template["title_width"]}):
            raise ValueError(f"Original clipping changed at {scale}%")
        if scale == 150:
            targets = wide
        if wide.keys() != targets.keys() or len(wide) != 35:
            raise ValueError(f"Review the overflow set at {scale}%")
    return counts, stats, targets


def inspect_font(source, derived):
    """Check the original glyph indices, features, line metrics and license records."""
    from fontTools.misc.xmlWriter import XMLWriter

    def xml(table, font):
        # Compare decoded records. Lazy FontTools readers refer to distinct streams.
        stream = BytesIO()
        table.toXML(XMLWriter(stream), font)
        return stream.getvalue()

    with serif._open(source) as before, serif._open(derived) as after:
        order = before.getGlyphOrder()
        cmap = before.getBestCmap()
        if (after.getGlyphOrder()[:len(order)] != order or len(cmap) != 43029
                or serif._cmap_signature(before) != serif._cmap_signature(after)):
            raise ValueError("Changed encoded glyph IDs")
        for tag in ("hmtx", "vmtx"):
            if any(before[tag][name] != after[tag][name] for name in order):
                raise ValueError(f"Changed original {tag} advances")
        if set(before.keys()) != set(after.keys()):
            raise ValueError("Changed OpenType table inventory")
        for tag in ("OS/2", "name", "GPOS"):
            if before.reader[tag] != after.reader[tag]:
                raise ValueError(f"Changed {tag} table")
        for tag in ("hhea", "vhea"):
            for key in ("ascent", "descent", "lineGap"):
                if getattr(before[tag], key) != getattr(after[tag], key):
                    raise ValueError(f"Changed {tag} {key}")
        one, two = (face["GSUB"].table for face in (before, after))
        n = len(one.LookupList.Lookup)
        if (len(two.LookupList.Lookup) <= n
                or xml(one.ScriptList, before) != xml(two.ScriptList, after)
                or any(xml(a, before) != xml(b, after)
                       for a, b in zip(one.LookupList.Lookup, two.LookupList.Lookup[:n], strict=True))):
            raise ValueError("Source GSUB lookups were replaced or reordered")
        for a, b in zip(one.FeatureList.FeatureRecord, two.FeatureList.FeatureRecord, strict=True):
            old, new = a.Feature.LookupListIndex, b.Feature.LookupListIndex
            if (a.FeatureTag != b.FeatureTag or old != new[:len(old)]
                    or (len(old) < len(new)) != (a.FeatureTag == "calt")
                    or any(i < n for i in new[len(old):])):
                raise ValueError("Unexpected GSUB feature change")
        return dict(source_sha256=sha256(source).hexdigest(), derived_sha256=sha256(derived).hexdigest(),
                    family=after["name"].getDebugName(1), mapped=len(cmap),
                    source_glyphs=len(order), derived_glyphs=len(after.getGlyphOrder()),
                    source_lookups=n, appended_lookups=len(two.LookupList.Lookup)-n,
                    original_order_preserved=True, license_and_metrics_preserved=True)


@contextmanager
def renderer(game):
    sdl, ttf = native.bind_game(game)
    if ttf.TTF_Init() != 0:
        raise RuntimeError("SDL_ttf initialization failed")
    try:
        yield sdl, ttf, native.renderer(sdl, ttf)
    finally:
        ttf.TTF_Quit()


def _stock(font, text, px):
    width, height, data = font.mask(text, px)
    return [data[i*width:(i+1)*width] for i in range(height)]


def _bearing(ttf, handle, ch):
    left, advance = ct.c_int(), ct.c_int()
    if ttf.TTF_GlyphMetrics(handle, ord(ch), ct.byref(left), None, None, None, ct.byref(advance)):
        raise ValueError("Unknown initial character " + ch)
    return left.value, advance.value


def _stats(rows):
    data = native.metrics(rows)
    x1, y1, x2, y2 = data["ink_bounds"]
    return dict(width=data["width"], ink_height=y2-y1, ink_width=x2-x1, top=y1, bottom=y2,
                strong_rows=sum(max(line) >= 128 for line in rows), sha256=data["pixels_sha256"])


def _compare(game, font, ctx, source, derived, scale, counts, targets, controls, masks):
    from a2_geometry import _Sizes

    sdl, ttf, draw = ctx
    px = scale * 20 // 100
    summary, padded, originals = {}, [], {}
    ttf.TTF_GlyphMetrics.argtypes = (ct.c_void_p, ct.c_uint16, *([ct.POINTER(ct.c_int)]*5))
    ttf.TTF_GlyphMetrics.restype = ct.c_int
    titles = carriers._corpus(list(counts))
    with (native.font_handle(sdl, ttf, source, px) as old,
          native.font_handle(sdl, ttf, derived, px) as new):
        def raster(handle, text):
            return native.measured(ttf, draw, handle, text)

        for ch in sorted({n[0] for n in titles} | {" "}):
            if font.glyph_metrics(ch, px) != _bearing(ttf, new, ch):
                raise ValueError(f"First bearing changed at {scale}% {ch!r}")
        for title in titles:
            frame = layout(game, font, scale, title=title)
            text = frame["paint_text"][TITLE]
            if text != title:
                if text != " " + title or title in targets:
                    raise ValueError("A target now requires a guarded space alias")
                padded.append(title)
                if raster(new, title) != _stock(font, title, px):
                    raise ValueError("Changed unpadded control")
            original, current = _stock(font, text, px), raster(new, text)
            if (raster(old, text) != original or len(current) != len(original)
                    or (original != current) != (title in targets)):
                raise ValueError(f"Shared raster drift at {scale}% {title}")
            originals[title] = frame, original
            masks[scale, title] = current
        for text in controls:
            if raster(old, text) != raster(new, text):
                raise ValueError(f"Unexpected partial match at {scale}% {text!r}")

        # Alternate long and ordinary strings on one live SDL font handle.
        normal = sorted(set(counts).difference(targets))
        for i, target in enumerate(sorted(targets)):
            for title in (target, normal[i], "VII US", target):
                if raster(new, originals[title][0]["paint_text"][TITLE]) != masks[scale, title]:
                    raise ValueError("A prior title affected the next draw")

    adapter = _Sizes(font, scale, masks)
    digest = sha256()
    for name in titles:
        frame, original = originals[name]
        current = masks[scale, name]
        proof = layout(game, adapter, scale, title=name)
        if frame["rects"] != proof["rects"] or frame["placeholders"] != proof["placeholders"]:
            raise ValueError("Changing a title moved its controls")
        if name not in targets:
            check.same_frame(frame, original, proof, current)
            digest.update(sha256(name.encode() + b"\0" + b"".join(current)).digest())
        x, y = proof["ink_origins"][TITLE]
        l, t, w, h = proof["visible"][TITLE]
        left, top, right, bottom = native.metrics(current)["ink_bounds"]
        if not (l <= x+left < x+right <= l+w and t <= y+top < y+bottom <= t+h):
            raise ValueError(f"Clipped HQ ink at {scale}% {name}")
        if name in counts:
            summary[name] = dict(original_width=frame["sprites"][TITLE][2],
                                 width=proof["sprites"][TITLE][2],
                                 spare=proof["title_width"] - proof["sprites"][TITLE][2],
                                 original=_stats(original), current=_stats(current))
    if min(r["spare"] for r in summary.values()) < 0:
        raise ValueError("A title surface still overflows")
    return summary, dict(title_width=proof["title_width"], font_px=px, normal_equal=len(normal),
                         normal_and_placeholder_sha256=digest.hexdigest(), new_clips=0, padded=padded,
                         placeholder="VII US", controls_equal=len(controls), switch_draws=len(targets)*4,
                         min_spare=min(summary[t]["spare"] for t in targets),
                         min_ink_height=min(summary[t]["current"]["ink_height"] for t in targets),
                         max_width=max(summary[t]["width"] for t in targets))


def verify(game, base, font, source, derived, counts, targets, ref):
    labels = {(r["name"], r["strike"]) for r in d2_cases.cases(game, d2_cases.load_dictionary(base))
              if r["panel"] == "bonus"}
    bonus = {text for text, _ in labels}
    contained = check.collision_check(targets, bonus)
    shared = sorted(bonus.intersection(counts))
    controls = check.controls(targets)
    results, data, masks = {}, {}, {}
    with renderer(game) as ctx:
        replay = carriers._bonus_replay(native, *ctx, source, derived, labels)
        if replay != ref["carriers"]["replacement_experiment"]["bonus_replay"]:
            raise ValueError("Shared D2 count or ordered mask digest changed")
        for scale in SCALES:
            data[scale], results[str(scale)] = _compare(game, font, ctx, source, derived, scale,
                                                       counts, targets, controls, masks)
    d2 = dict(names=len(bonus), same_normal_names=shared, same_target_names=[], containing_target=contained,
              replay=replay, name_states=sum(d["name_states"] for d in replay.values()),
              extra_padded=sum(d["extra_padded"] for d in replay.values()))
    return dict(scales=results, bonus=d2, targets=len(targets),
                affected_rows=sum(counts[t] for t in targets)), data, masks


def table(counts, rows, data, designs):
    out = StringIO(newline="")
    csv = writer(out, lineterminator="\n")
    columns = ["名称", "出场记录", "示例关卡", "示例来源", "匹配", "步进‰", "横向‰", "纵向‰"]
    for s in SCALES:
        columns.extend(f"{s}%{key}" for key in ("原宽", "现宽", "余宽", "原墨高", "现墨高", "原字模SHA256", "现字模SHA256"))
    csv.writerow(columns)
    for name in sorted(counts, key=lambda n: (-data[150][n]["original_width"], n)):
        sample = next(r for r in rows if r["name"] == name)
        design = designs.get(name, {})
        row = [name, counts[name], sample["scene"], sample["source"], "整名" if design else "原样",
               *(design.get(k, 1000) for k in ("advance", "x", "y"))]
        for scale in SCALES:
            r = data[scale][name]
            row.extend([r["original_width"], r["width"], r["spare"], r["original"]["ink_height"],
                        r["current"]["ink_height"], r["original"]["sha256"], r["current"]["sha256"]])
        csv.writerow(row)
    return out.getvalue().encode("utf-8-sig")
