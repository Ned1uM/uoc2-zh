#!/usr/bin/env python3
"""G2-FIT offline reference implementation and unittest suite (stdlib only).

Project baseline:
    Unity of Command II (Windows), Steam App 809230, Build 25892462,
    base localization v1.5.1, reference doc e0eb5f7.

No game process, external API, or font library is accessed.
Missing font sizes are never interpolated or scaled linearly.
"""

from __future__ import annotations

from dataclasses import dataclass
import sys
import json
from pathlib import Path
from types import MappingProxyType
from typing import Dict, Mapping, Optional, Sequence, Tuple
import unittest


@dataclass(frozen=True)
class AvailableRect:
    """Simulated available region in physical pixels.

    safe_width is already trimmed for margins and must not be shrunk again.
    Vertical pass condition: y >= y_min and (y + height) <= y_max.
    Left edge for a right-aligned text box: right_anchor - width.
    """

    safe_width: int
    y_min: int
    y_max: int
    right_anchor: int

    def __post_init__(self) -> None:
        if self.safe_width < 0:
            raise ValueError(f"safe_width must be >= 0, got {self.safe_width}")
        if self.y_min > self.y_max:
            raise ValueError(
                f"y_min ({self.y_min}) must be <= y_max ({self.y_max})"
            )

    @property
    def safe_left(self) -> int:
        return self.right_anchor - self.safe_width

    @property
    def safe_height(self) -> int:
        return self.y_max - self.y_min


@dataclass(frozen=True)
class MeasuredSize:
    """One measured SDL_ttf bounding rectangle preserving logical vs physical size."""

    logical_size: int
    physical_size: int
    width: int
    y: int
    height: int

    def __post_init__(self) -> None:
        if self.width < 0 or self.height < 0:
            raise ValueError("Measured width and height must be >= 0")

    @property
    def bottom(self) -> int:
        return self.y + self.height


@dataclass(frozen=True)
class UnitRecord:
    """Archived offline measurement record for one localization key."""

    key: str
    text: str
    measurements: Tuple[MeasuredSize, ...]


@dataclass(frozen=True)
class FitResult:
    """Pure decision result.

    status:
        - "fit": selected holds the provably largest fitting logical size.
        - "overflow": every logical size in [min_logical, max_logical] was
          measured and none fit.
        - "unknown": missing measurements prevent proving either the maximum
          fitting size or complete overflow.
    """

    status: str
    rect: AvailableRect
    min_logical_size: int
    max_logical_size: int
    selected: Optional[MeasuredSize]
    reference_measurement: Optional[MeasuredSize]
    width_margin: Optional[int]
    width_deficit: Optional[int]
    top_margin: Optional[int]
    top_deficit: Optional[int]
    bottom_margin: Optional[int]
    bottom_deficit: Optional[int]
    left_edge: Optional[int]
    missing_logical_sizes: Tuple[int, ...]
    reason: str

    @property
    def selected_logical(self) -> Optional[int]:
        return self.selected.logical_size if self.selected is not None else None

    @property
    def selected_physical(self) -> Optional[int]:
        return self.selected.physical_size if self.selected is not None else None


def _parse_tuples(raw: str) -> Tuple[MeasuredSize, ...]:
    items = []
    for token in raw.split():
        parts = token.split("/")
        if len(parts) != 5:
            raise ValueError(f"Malformed tuple: {token!r}")
        logical, physical, width, y, height = (int(p) for p in parts)
        items.append(MeasuredSize(logical, physical, width, y, height))
    return tuple(items)


def load_samples():
    """Use the original probe measurements, including missing smaller sizes."""
    path = Path(__file__).resolve().parents[1] / "probe-evidence.json"
    probe = json.loads(path.read_text(encoding="utf8"))["text_probe"]
    rects, dataset = {}, {}
    for scale in (100, 150):
        sample = probe[f"unit_{scale}"]
        rects[scale] = AvailableRect(
            sample["synthetic_safe_width"], *sample["synthetic_vertical_bounds"],
            sample["optimistic_anchor_px"],
        )
        records = []
        for case in sample["extra_samples"]:
            sizes = tuple(
                MeasuredSize(a["logical_size"], a["physical_size"],
                             a["rect"]["w"], a["rect"]["y"], a["rect"]["h"])
                for a in case["attempts"]
            )
            records.append(UnitRecord(str(case["n"]), case["text"], sizes))
        dataset[scale] = tuple(records)
    return MappingProxyType(rects), MappingProxyType(dataset)


DEFAULT_RECTS, DATASET = load_samples()


def _record_map(scale: int) -> Mapping[str, UnitRecord]:
    return MappingProxyType({rec.key: rec for rec in DATASET[scale]})


def fits_rect(measurement: MeasuredSize, rect: AvailableRect) -> bool:
    """Return True iff measurement fits both width and vertical interval."""
    return (
        measurement.width <= rect.safe_width
        and measurement.y >= rect.y_min
        and measurement.bottom <= rect.y_max
    )


def _metrics(
    measurement: MeasuredSize, rect: AvailableRect
) -> Tuple[int, int, int, int, int, int, int]:
    width_margin = rect.safe_width - measurement.width
    top_margin = measurement.y - rect.y_min
    bottom_margin = rect.y_max - measurement.bottom
    return (
        width_margin,
        max(0, -width_margin),
        top_margin,
        max(0, -top_margin),
        bottom_margin,
        max(0, -bottom_margin),
        rect.right_anchor - measurement.width,
    )


def select_best_font_size(
    rect: AvailableRect,
    min_logical_size: int,
    max_logical_size: int,
    measurements: Sequence[MeasuredSize],
) -> FitResult:
    """Select the provably largest fitting logical font size with no side effects.

    Only measurements inside [min_logical_size, max_logical_size] are considered.
    - If a fitting size S exists and every logical size in (S, max_logical_size]
      is measured and fails -> status="fit", selected=S.
    - Else if any required logical size is missing -> status="unknown".
      Missing sizes strictly below a proven S do not block "fit".
    - Else all sizes in [min_logical_size, max_logical_size] are measured and fail
      -> status="overflow", reporting gaps relative to min_logical_size.
    """
    if min_logical_size > max_logical_size:
        raise ValueError(
            f"min_logical_size ({min_logical_size}) must be <= "
            f"max_logical_size ({max_logical_size})"
        )

    by_logical: Dict[int, MeasuredSize] = {}
    for item in measurements:
        if not (min_logical_size <= item.logical_size <= max_logical_size):
            continue
        prev = by_logical.get(item.logical_size)
        if prev is not None and prev != item:
            raise ValueError(
                f"Conflicting measurements for logical_size {item.logical_size}: "
                f"{prev} vs {item}"
            )
        by_logical[item.logical_size] = item

    highest_fit: Optional[int] = None
    for size in range(max_logical_size, min_logical_size - 1, -1):
        item = by_logical.get(size)
        if item is not None and fits_rect(item, rect):
            highest_fit = size
            break

    check_floor = highest_fit + 1 if highest_fit is not None else min_logical_size
    blocking_missing = tuple(
        size
        for size in range(max_logical_size, check_floor - 1, -1)
        if size not in by_logical
    )

    if blocking_missing:
        reason = (
            "missing_above_fitting_candidate"
            if highest_fit is not None
            else "incomplete_coverage_no_fit"
        )
        return FitResult(
            status="unknown",
            rect=rect,
            min_logical_size=min_logical_size,
            max_logical_size=max_logical_size,
            selected=None,
            reference_measurement=None,
            width_margin=None,
            width_deficit=None,
            top_margin=None,
            top_deficit=None,
            bottom_margin=None,
            bottom_deficit=None,
            left_edge=None,
            missing_logical_sizes=blocking_missing,
            reason=reason,
        )

    if highest_fit is not None:
        chosen = by_logical[highest_fit]
        wm, wd, tm, td, bm, bd, left = _metrics(chosen, rect)
        reason = (
            "original_size_fit" if highest_fit == max_logical_size else "shrunk_fit"
        )
        return FitResult(
            status="fit",
            rect=rect,
            min_logical_size=min_logical_size,
            max_logical_size=max_logical_size,
            selected=chosen,
            reference_measurement=chosen,
            width_margin=wm,
            width_deficit=wd,
            top_margin=tm,
            top_deficit=td,
            bottom_margin=bm,
            bottom_deficit=bd,
            left_edge=left,
            missing_logical_sizes=(),
            reason=reason,
        )

    floor_item = by_logical[min_logical_size]
    wm, wd, tm, td, bm, bd, left = _metrics(floor_item, rect)
    return FitResult(
        status="overflow",
        rect=rect,
        min_logical_size=min_logical_size,
        max_logical_size=max_logical_size,
        selected=None,
        reference_measurement=floor_item,
        width_margin=wm,
        width_deficit=wd,
        top_margin=tm,
        top_deficit=td,
        bottom_margin=bm,
        bottom_deficit=bd,
        left_edge=left,
        missing_logical_sizes=(),
        reason="all_sizes_overflow",
    )


def evaluate_scale(
    scale: int,
    width_delta: int = 0,
    min_logical: int = 16,
    max_logical: int = 22,
) -> Tuple[Tuple[UnitRecord, FitResult], ...]:
    base = DEFAULT_RECTS[scale]
    rect = AvailableRect(
        safe_width=base.safe_width + width_delta,
        y_min=base.y_min,
        y_max=base.y_max,
        right_anchor=base.right_anchor,
    )
    return tuple(
        (rec, select_best_font_size(rect, min_logical, max_logical, rec.measurements))
        for rec in DATASET[scale]
    )


def summarize(rows: Sequence[Tuple[UnitRecord, FitResult]]) -> Mapping[str, int]:
    counts = {
        "original_fit": 0,
        "shrunk_fit": 0,
        "overflow": 0,
        "unknown": 0,
    }
    for _, res in rows:
        if res.status == "fit":
            if res.selected_logical == res.max_logical_size:
                counts["original_fit"] += 1
            else:
                counts["shrunk_fit"] += 1
        elif res.status == "overflow":
            counts["overflow"] += 1
        else:
            counts["unknown"] += 1
    return MappingProxyType(counts)


def print_report() -> None:
    for scale in (100, 150):
        for delta, label in ((0, "基准"), (-10, "预算减10物理像素")):
            rows = evaluate_scale(scale, width_delta=delta)
            rect = rows[0][1].rect
            print(
                f"=== 缩放 {scale}%｜{label}｜safe_width={rect.safe_width}, "
                f"y=[{rect.y_min},{rect.y_max}], right_anchor={rect.right_anchor} ==="
            )
            for rec, res in rows:
                if res.status == "fit" and res.selected is not None:
                    print(
                        f"  {rec.key} | fit | L/P={res.selected_logical}/"
                        f"{res.selected_physical} | w={res.selected.width} "
                        f"margin=+{res.width_margin} left={res.left_edge} "
                        f"v_margin=({res.top_margin},{res.bottom_margin})"
                    )
                elif res.status == "overflow" and res.reference_measurement is not None:
                    m = res.reference_measurement
                    print(
                        f"  {rec.key} | overflow | min L/P={m.logical_size}/"
                        f"{m.physical_size} | w={m.width} "
                        f"w_deficit={res.width_deficit} left={res.left_edge} "
                        f"v_deficit=({res.top_deficit},{res.bottom_deficit})"
                    )
                else:
                    print(
                        f"  {rec.key} | unknown | missing={res.missing_logical_sizes} "
                        f"| reason={res.reason}"
                    )
            print(f"  汇总: {dict(summarize(rows))}")


class TestG2Fit(unittest.TestCase):
    def test_archived_data_integrity(self) -> None:
        self.assertEqual(len(DATASET[100]), 7)
        self.assertEqual(len(DATASET[150]), 7)
        self.assertEqual(sum(len(r.measurements) for r in DATASET[100]), 40)
        self.assertEqual(sum(len(r.measurements) for r in DATASET[150]), 40)
        for scale in (100, 150):
            rmap = _record_map(scale)
            self.assertEqual(rmap["12409"].measurements, rmap["14018"].measurements)

    def test_scale_100_all_records_and_summary(self) -> None:
        rows = evaluate_scale(100)
        by_key = {rec.key: res for rec, res in rows}
        self.assertEqual(
            (by_key["13211"].status, by_key["13211"].selected_logical, by_key["13211"].width_margin),
            ("fit", 17, 2),
        )
        self.assertEqual(
            (by_key["12409"].status, by_key["12409"].selected_logical, by_key["12409"].width_margin),
            ("fit", 16, 6),
        )
        self.assertEqual(
            (by_key["14018"].status, by_key["14018"].selected_logical, by_key["14018"].width_margin),
            ("fit", 16, 6),
        )
        self.assertEqual(
            (by_key["10798"].status, by_key["10798"].width_deficit, by_key["10798"].left_edge),
            ("overflow", 4, 0),
        )
        self.assertEqual(
            (by_key["10379"].status, by_key["10379"].width_deficit, by_key["10379"].left_edge),
            ("overflow", 20, -16),
        )
        self.assertEqual(
            (by_key["10848"].status, by_key["10848"].selected_logical, by_key["10848"].width_margin),
            ("fit", 18, 3),
        )
        self.assertEqual(
            (by_key["14796"].status, by_key["14796"].selected_logical, by_key["14796"].width_margin),
            ("fit", 22, 18),
        )
        self.assertEqual(
            dict(summarize(rows)),
            {"original_fit": 1, "shrunk_fit": 4, "overflow": 2, "unknown": 0},
        )

    def test_scale_150_all_records_and_summary(self) -> None:
        rows = evaluate_scale(150)
        by_key = {rec.key: res for rec, res in rows}
        self.assertEqual(
            (by_key["13211"].status, by_key["13211"].selected_logical, by_key["13211"].selected_physical, by_key["13211"].width_margin),
            ("fit", 17, 25, 10),
        )
        self.assertEqual(
            (by_key["12409"].status, by_key["12409"].selected_logical, by_key["12409"].selected_physical, by_key["12409"].width_margin),
            ("fit", 16, 24, 9),
        )
        self.assertEqual(
            (by_key["14018"].status, by_key["14018"].selected_logical, by_key["14018"].selected_physical, by_key["14018"].width_margin),
            ("fit", 16, 24, 9),
        )
        self.assertEqual(
            (by_key["10798"].status, by_key["10798"].width_deficit, by_key["10798"].left_edge),
            ("overflow", 5, 1),
        )
        self.assertEqual(
            (by_key["10379"].status, by_key["10379"].width_deficit, by_key["10379"].left_edge),
            ("overflow", 29, -23),
        )
        self.assertEqual(
            (by_key["10848"].status, by_key["10848"].selected_logical, by_key["10848"].selected_physical, by_key["10848"].width_margin),
            ("fit", 18, 27, 5),
        )
        self.assertEqual(
            (by_key["14796"].status, by_key["14796"].selected_logical, by_key["14796"].selected_physical, by_key["14796"].width_margin),
            ("fit", 22, 33, 28),
        )
        self.assertEqual(
            dict(summarize(rows)),
            {"original_fit": 1, "shrunk_fit": 4, "overflow": 2, "unknown": 0},
        )

    def test_restore_sequence_14796_12409_14796(self) -> None:
        for scale, expected_14796, expected_12409 in (
            (100, (22, 22), (16, 16)),
            (150, (22, 33), (16, 24)),
        ):
            rmap = _record_map(scale)
            rect = DEFAULT_RECTS[scale]
            seq = [
                select_best_font_size(rect, 16, 22, rmap[k].measurements)
                for k in ("14796", "12409", "14796")
            ]
            self.assertEqual((seq[0].selected_logical, seq[0].selected_physical), expected_14796)
            self.assertEqual((seq[1].selected_logical, seq[1].selected_physical), expected_12409)
            self.assertEqual(seq[2], seq[0])

    def test_same_key_12409_wide_narrow_wide(self) -> None:
        r100 = _record_map(100)["12409"].measurements
        wide_100 = AvailableRect(320, 10, 42, 324)
        narrow_100 = DEFAULT_RECTS[100]
        tight_100 = AvailableRect(220, 10, 42, 236)
        seq_100 = [select_best_font_size(r, 16, 22, r100) for r in (wide_100, narrow_100, wide_100, tight_100, wide_100)]
        self.assertEqual(seq_100[0].selected_logical, 22)
        self.assertEqual(seq_100[0].width_margin, 9)
        self.assertEqual(seq_100[1].selected_logical, 16)
        self.assertEqual(seq_100[1].width_margin, 6)
        self.assertEqual(seq_100[2], seq_100[0])
        self.assertEqual((seq_100[3].status, seq_100[3].width_deficit), ("overflow", 6))
        self.assertEqual(seq_100[4], seq_100[0])

        r150 = _record_map(150)["12409"].measurements
        wide_150 = AvailableRect(470, 16, 64, 476)
        narrow_150 = DEFAULT_RECTS[150]
        seq_150 = [select_best_font_size(r, 16, 22, r150) for r in (wide_150, narrow_150, wide_150)]
        self.assertEqual((seq_150[0].selected_logical, seq_150[0].selected_physical, seq_150[0].width_margin), (22, 33, 3))
        self.assertEqual((seq_150[1].selected_logical, seq_150[1].selected_physical, seq_150[1].width_margin), (16, 24, 9))
        self.assertEqual(seq_150[2], seq_150[0])

    def test_exact_fit_and_plus_one_px_overflow(self) -> None:
        r100 = _record_map(100)["12409"].measurements
        fit_100 = select_best_font_size(AvailableRect(226, 10, 42, 236), 16, 22, r100)
        over_100 = select_best_font_size(AvailableRect(225, 10, 42, 236), 16, 22, r100)
        self.assertEqual((fit_100.status, fit_100.selected_logical, fit_100.width_margin), ("fit", 16, 0))
        self.assertEqual((over_100.status, over_100.width_deficit), ("overflow", 1))

        r150 = _record_map(150)["12409"].measurements
        fit_150 = select_best_font_size(AvailableRect(340, 16, 64, 355), 16, 22, r150)
        over_150 = select_best_font_size(AvailableRect(339, 16, 64, 355), 16, 22, r150)
        self.assertEqual((fit_150.status, fit_150.selected_logical, fit_150.selected_physical, fit_150.width_margin), ("fit", 16, 24, 0))
        self.assertEqual((over_150.status, over_150.width_deficit), ("overflow", 1))

        r100_14796 = _record_map(100)["14796"].measurements
        exact_14796 = select_best_font_size(AvailableRect(214, 10, 42, 236), 16, 22, r100_14796)
        self.assertEqual((exact_14796.status, exact_14796.selected_logical, exact_14796.width_margin), ("fit", 22, 0))

    def test_vertical_bounds_and_overflow(self) -> None:
        r100 = _record_map(100)["12409"].measurements
        top_fail = select_best_font_size(AvailableRect(232, 16, 42, 236), 16, 22, r100)
        self.assertEqual((top_fail.status, top_fail.width_deficit, top_fail.top_deficit), ("overflow", 0, 1))
        self.assertEqual(top_fail.top_margin, -1)

        bottom_exact = select_best_font_size(AvailableRect(232, 10, 38, 236), 16, 22, r100)
        self.assertEqual((bottom_exact.status, bottom_exact.selected_logical, bottom_exact.bottom_margin), ("fit", 16, 0))

        bottom_fail = select_best_font_size(AvailableRect(232, 10, 37, 236), 16, 22, r100)
        self.assertEqual((bottom_fail.status, bottom_fail.width_deficit, bottom_fail.bottom_deficit), ("overflow", 0, 1))
        self.assertEqual(bottom_fail.bottom_margin, -1)

        synthetic = _parse_tuples("22/22/200/9/32 21/21/190/12/31 20/20/180/12/29")
        pick = select_best_font_size(AvailableRect(232, 10, 42, 236), 20, 22, synthetic)
        self.assertEqual((pick.status, pick.selected_logical), ("fit", 20))

    def test_missing_middle_tier_blocks_or_allows_proof(self) -> None:
        r100 = _record_map(100)["12409"].measurements
        without_17 = tuple(m for m in r100 if m.logical_size != 17)
        blocked = select_best_font_size(DEFAULT_RECTS[100], 16, 22, without_17)
        self.assertEqual(blocked.status, "unknown")
        self.assertIsNone(blocked.selected)
        self.assertEqual(blocked.missing_logical_sizes, (17,))
        self.assertEqual(blocked.reason, "missing_above_fitting_candidate")

        allowed = select_best_font_size(AvailableRect(256, 10, 42, 236), 16, 22, without_17)
        self.assertEqual((allowed.status, allowed.selected_logical, allowed.width_margin), ("fit", 18, 1))

    def test_lower_bound_overflow_metrics(self) -> None:
        res_10798 = select_best_font_size(
            DEFAULT_RECTS[100], 16, 22, _record_map(100)["10798"].measurements
        )
        self.assertEqual(res_10798.status, "overflow")
        self.assertIsNone(res_10798.selected)
        self.assertEqual(res_10798.reference_measurement.logical_size, 16)
        self.assertEqual((res_10798.width_margin, res_10798.width_deficit), (-4, 4))
        self.assertEqual((res_10798.top_margin, res_10798.bottom_margin), (5, 4))

    def test_different_instances_do_not_interfere(self) -> None:
        rmap = _record_map(100)
        res_a_before = select_best_font_size(AvailableRect(320, 10, 42, 324), 16, 22, rmap["12409"].measurements)
        res_b = select_best_font_size(DEFAULT_RECTS[100], 16, 22, rmap["10379"].measurements)
        res_c = select_best_font_size(DEFAULT_RECTS[100], 16, 22, rmap["14796"].measurements)
        res_a_after = select_best_font_size(AvailableRect(320, 10, 42, 324), 16, 22, rmap["12409"].measurements)
        self.assertEqual((res_a_before.status, res_a_before.selected_logical), ("fit", 22))
        self.assertEqual((res_b.status, res_b.width_deficit), ("overflow", 20))
        self.assertEqual((res_c.status, res_c.selected_logical), ("fit", 22))
        self.assertEqual(res_a_after, res_a_before)
        self.assertIsNot(res_a_before, res_b)

    def test_incomplete_14796_narrow_is_unknown(self) -> None:
        r100 = _record_map(100)["14796"].measurements
        u100 = select_best_font_size(AvailableRect(213, 10, 42, 236), 16, 22, r100)
        self.assertEqual(u100.status, "unknown")
        self.assertEqual(u100.missing_logical_sizes, (21, 20, 19, 18, 17, 16))
        self.assertEqual(u100.reason, "incomplete_coverage_no_fit")

        r150 = _record_map(150)["14796"].measurements
        u150 = select_best_font_size(AvailableRect(320, 16, 64, 355), 16, 22, r150)
        self.assertEqual(u150.status, "unknown")
        self.assertEqual(u150.missing_logical_sizes, (21, 20, 19, 18, 17, 16))

    def test_sensitivity_minus_10_physical_pixels(self) -> None:
        rows_100 = evaluate_scale(100, width_delta=-10)
        by_100 = {rec.key: res for rec, res in rows_100}
        self.assertEqual(by_100["13211"].status, "unknown")
        self.assertEqual(by_100["13211"].missing_logical_sizes, (16,))
        self.assertEqual(by_100["10848"].status, "unknown")
        self.assertEqual(by_100["10848"].missing_logical_sizes, (17, 16))
        self.assertEqual((by_100["12409"].status, by_100["12409"].width_deficit), ("overflow", 4))
        self.assertEqual((by_100["14018"].status, by_100["14018"].width_deficit), ("overflow", 4))
        self.assertEqual((by_100["10798"].status, by_100["10798"].width_deficit), ("overflow", 14))
        self.assertEqual((by_100["10379"].status, by_100["10379"].width_deficit), ("overflow", 30))
        self.assertEqual((by_100["14796"].status, by_100["14796"].width_margin), ("fit", 8))
        self.assertEqual(
            dict(summarize(rows_100)),
            {"original_fit": 1, "shrunk_fit": 0, "overflow": 4, "unknown": 2},
        )

        rows_150 = evaluate_scale(150, width_delta=-10)
        by_150 = {rec.key: res for rec, res in rows_150}
        self.assertEqual((by_150["13211"].status, by_150["13211"].selected_logical, by_150["13211"].selected_physical, by_150["13211"].width_margin), ("fit", 17, 25, 0))
        self.assertEqual(by_150["10848"].status, "unknown")
        self.assertEqual(by_150["10848"].missing_logical_sizes, (17, 16))
        self.assertEqual((by_150["12409"].status, by_150["12409"].width_deficit), ("overflow", 1))
        self.assertEqual((by_150["14018"].status, by_150["14018"].width_deficit), ("overflow", 1))
        self.assertEqual((by_150["10798"].status, by_150["10798"].width_deficit), ("overflow", 15))
        self.assertEqual((by_150["10379"].status, by_150["10379"].width_deficit), ("overflow", 39))
        self.assertEqual((by_150["14796"].status, by_150["14796"].width_margin), ("fit", 18))
        self.assertEqual(
            dict(summarize(rows_150)),
            {"original_fit": 1, "shrunk_fit": 1, "overflow": 4, "unknown": 1},
        )

    def test_logical_and_physical_size_preserved(self) -> None:
        rmap_150 = _record_map(150)["12409"].measurements
        pairs = [(m.logical_size, m.physical_size) for m in rmap_150]
        self.assertEqual(
            pairs,
            [(22, 33), (21, 31), (20, 30), (19, 28), (18, 27), (17, 25), (16, 24)],
        )

    def test_input_validation_and_immutability(self) -> None:
        with self.assertRaises(ValueError):
            select_best_font_size(DEFAULT_RECTS[100], 22, 16, ())
        dup_conflict = _parse_tuples("22/22/214/10/32 22/22/215/10/32")
        with self.assertRaises(ValueError):
            select_best_font_size(DEFAULT_RECTS[100], 16, 22, dup_conflict)
        mutable = list(_record_map(100)["12409"].measurements)
        snapshot = list(mutable)
        _ = select_best_font_size(DEFAULT_RECTS[100], 16, 22, mutable)
        self.assertEqual(mutable, snapshot)
        with self.assertRaises(TypeError):
            DATASET[200] = ()  # type: ignore[index]


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--report-only" in args:
        print_report()
    elif "--test-only" in args:
        unittest.main(argv=[sys.argv[0], "-v"])
    else:
        print_report()
        print()
        unittest.main(argv=[sys.argv[0], "-v"])
