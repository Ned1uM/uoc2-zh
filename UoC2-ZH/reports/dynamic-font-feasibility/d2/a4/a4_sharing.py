"""Test whole-run isolation when both headers borrow the score body's Bold face."""
from hashlib import sha256
import json
from pathlib import Path
import sys

D2 = Path(__file__).resolve().parents[1]
if str(D2) not in sys.path:
    sys.path.insert(0, str(D2))

from d2_metrics import FIELDS, SCALES, pixels


TARGET = "普罗斯库罗夫-切尔诺夫策战役"
# Sorted distinct v1.5.3 scenario names excluding the one overflowing header.
PROTECTED_SHA256 = "f485fbc4a1103c121a7642d215ff76f9a625defb95afbb7f444ca29f407bd9e6"
NEIGHBORS = ("甲" + TARGET, TARGET + "乙", " " + TARGET, TARGET + " ",
             TARGET[:-1], TARGET[1:], TARGET.replace("-", ""), TARGET.replace("-", "—"))


def _digest(names):
    raw = json.dumps(sorted(names), ensure_ascii=False, separators=(",", ":"))
    return sha256(raw.encode("utf8")).hexdigest()


def _overlap(raster, rows, names):
    """Use each body field's own size and every observed strike state of a shared name."""
    uses = {p: set() for p in FIELDS}
    for row in rows:
        panel, text = row["panel"], row["name"]
        if TARGET in (text, row.get("suffix"), row.get("value")):
            raise ValueError(f"Header rule collides with a stock {panel} run")
        uses[panel].add((text, bool(row.get("strike"))))
    result = {}
    for panel, field in FIELDS.items():
        if not uses[panel]:
            raise ValueError(f"Missing body samples: {panel}")
        shared = sorted((text, strike) for text, strike in uses[panel] if text in names)
        for scale in SCALES:
            px = pixels(field.base, scale)
            for text, strike in shared:
                expected = raster.bitmap(field.weight, px, text, strike)
                for style in ("old_" + panel, panel):
                    if raster.bitmap(style, px, text, strike) != expected:
                        raise ValueError(f"Changed homonym: {style} {px}px strike={strike} {text!r}")
        result[panel] = dict(common_names=len({n for n, _ in shared}), variants_per_scale=len(shared))
    return result


def _headings(raster, names, controls, px):
    # Test both the initial title measurement and the small-title branch even
    # for names which the native layout would render at only one of these sizes.
    missing = raster.missing("header", px, set("".join(names | controls)))
    if missing:
        raise ValueError(f"Missing header glyphs at {px}px: {missing!r}")
    preserved = set()
    for text in sorted(names | controls):
        original = raster.bitmap("Bold", px, text)
        for panel, field in FIELDS.items():
            reference = raster.bitmap(field.weight, px, text)
            if raster.bitmap("old_" + panel, px, text) != reference:
                raise ValueError(f"Alpha 3 {panel} rule hit a heading at {px}px: {text!r}")
            if panel != "score" and raster.bitmap(panel, px, text) != reference:
                raise ValueError(f"Unexpected {panel} rule at {px}px: {text!r}")
        current = raster.bitmap("header", px, text)
        if current != raster.bitmap("score", px, text):
            raise ValueError(f"Header and score differ at {px}px: {text!r}")
        if current == original:
            if text in names:
                preserved.add(text)
        elif text != TARGET or len(current[0]) >= len(original[0]):
            raise ValueError(f"Unexpected header change at {px}px: {text!r}")
    if names - preserved != {TARGET} or _digest(preserved) != PROTECTED_SHA256:
        raise ValueError(f"Wrong protected header set at {px}px")
    return dict(px=px, protected=len(preserved), controls_unchanged=len(controls))


def verify(raster, rows, titles, dictionary) -> dict:
    """Check both new title slots, the map legend and existing Alpha 3 consumers."""
    if raster.files["header"] != raster.files["score"]:
        raise ValueError("Both headers must share the mounted score font")
    names = {r["name"] for r in titles}
    if TARGET not in names or _digest(names - {TARGET}) != PROTECTED_SHA256:
        raise ValueError("Changed stock header names")
    labels = {key: dictionary.get(key) for key in ("id_sheet_map_legend", "id_sheet_no_name")}
    if any(not isinstance(text, str) or not text.strip() for text in labels.values()):
        raise ValueError("Missing map legend or fallback title")
    controls = set(NEIGHBORS) | set(labels.values())
    if controls & names or len(controls) != len(NEIGHBORS) + len(labels):
        raise ValueError("Header control collision")
    overlap = _overlap(raster, rows, names)
    scales = {}
    for scale in SCALES:
        headings = {str(base): _headings(raster, names, controls, pixels(base, scale))
                    for base in (25, 18)}
        px = pixels(FIELDS["score"].base, scale)
        for text in NEIGHBORS:
            for strike in (False, True):
                if raster.bitmap("score", px, text, strike) != raster.bitmap("Bold", px, text, strike):
                    raise ValueError(f"Header substring activated in score at {px}px: {text!r}")
        scales[str(scale)] = dict(headers=headings, score_px=px, adjacent_score_variants=2*len(NEIGHBORS))
    return dict(unique_names=len(names), changed_names=[TARGET], protected_sha256=PROTECTED_SHA256,
                labels=labels, neighbors=list(NEIGHBORS), body_overlap=overlap, scales=scales)
