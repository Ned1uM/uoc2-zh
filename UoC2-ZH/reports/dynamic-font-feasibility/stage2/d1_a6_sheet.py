"""Compare exact-size Alpha 5 and Alpha 6 samples against their own review text."""

import json

import d1_a5_sheet as sheet
import d1_serif as ab
import d1_serif_package as package
from d1_paint import require


CASES = (14335, 16389, 16401, 16719, 16437, 16396, 16721, 16422, 13243, 12409, 11236, 13806, 11423)
PREFERRED = {16401: "ss_pz_dlc8", 11236: "ss_pzgr_42", 13806: "ger_vg_44"}


def _previous_review():
    release = package.A5.release
    manifest = json.loads((release / "manifest.json").read_bytes())
    report = (release / manifest["report"]).read_bytes()
    require(ab.sha(report) == manifest["report_sha256"], "Changed Alpha 5 review report")
    return json.loads(report)["review"]


def _subtitle(review, desc, kind):
    row = next((item for item in review["blue"].values() if item["key"] == desc["subtitle_key"]), None)
    if row is None:
        return desc["zh_subtitle"]
    require(kind in row["types"], f"Unverified reviewed subtitle for {kind}")
    return row["text"]


def _records(data, review, previous):
    for n in CASES:
        base = data.aliases.get(n, n)
        old_row = previous["white"].get(str(n))
        new_row = review["white"].get(str(n))
        before = old_row["test_n"] if old_row else base
        after = new_row["test_n"] if new_row else base
        old_types = set(old_row["direct"]) if old_row else data.direct[base]
        new_types = set(new_row["direct"]) if new_row else data.direct[base]
        common = old_types & new_types & data.direct[after]
        require(common and (new_row is None or data.titles[after] == new_row["text"]), f"Unmatched sample {n}")
        preferred = PREFERRED.get(n)
        kind = preferred if preferred in common else min(common)
        desc, = data.resources[kind]["definitions"]
        yield n, before, after, kind, _subtitle(previous, desc, kind), _subtitle(review, desc, kind)


def records(data, review):
    return _records(data, review, _previous_review())


def compare(rt, work, data, active, chosen, review):
    previous = _previous_review()
    pairs = []
    for n, a, b, kind, old, new in _records(data, review, previous):
        entry = previous["white"].get(str(n))
        old_title = entry["text"] if entry else data.titles[a]
        pairs.append((n, b, kind, old_title, data.titles[b], old, new))
    return sheet.compare_rows(rt, work, data, active, chosen, pairs,
                              previous_edition=package.A5, current_edition=package.A6, stem="d1-a6",
                              headings=("Alpha 5 / 复核稿 888df9d", "Alpha 6 / v1.5.2 修订稿"), before_bounds=True)
