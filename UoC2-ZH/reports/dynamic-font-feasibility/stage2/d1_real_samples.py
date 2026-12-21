"""Read and freeze held-out official unit.name_brief titles for D1-E."""
import argparse
from collections import Counter, defaultdict
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import d1_holdout as holdout
import d1_isolation as iso

p = iso.probe
SAMPLE_PATH = HERE / "d1-real-samples.json"
PACKAGES = ("base", *(f"dlc{i}" for i in range(1, 11)))
SALT = "d1-e-real-units-25892462-v1"


@dataclass(frozen=True)
class Title:
    n: int
    text: str
    ids: tuple[int, ...]
    source: str
    definition_source: str | None


def read_samples():
    """Return the ordered frozen list of sample dicts with n/text/category."""
    return json.loads(SAMPLE_PATH.read_text("utf8"))["samples"]


def load_title_corpus(game=None, localization=None):
    """Return (tuple[Title], stats) from the verified release assets; no writes."""
    game = p.GAME if game is None else Path(game)
    localization = p.INSTALLED / iso.LANGUAGE_FILE if localization is None else Path(localization)
    manifest = json.loads((p.ROOT / "UoC2-ZH/release/v1.5.1/manifest.json").read_text("utf8"))
    snapshot = p.ROOT / "UoC2-ZH/translation_status.json"
    iso.require(p.sha(localization) == manifest["yaml_sha256"] and p.sha(snapshot) == manifest["status_sha256"],
                "Use the v1.5.1 localization and snapshot")
    translations = p.yaml.load(localization.read_text("utf8"), Loader=p.yaml.CSafeLoader)
    keyed = defaultdict(list)
    for row in json.loads(snapshot.read_text("utf8"))["entries"]:
        if row["module"] == "units" and row["k"].startswith("id_unit_name_brief_"):
            keyed[row["k"]].append(row)

    root = game / "_packages"
    inputs = {
        path.relative_to(root).as_posix(): path
        for package in PACKAGES for section in ("campaigns", "scenarios")
        for path in (root / package / "data" / section).rglob("units.yml")
    }
    source_digest = hashlib.sha256()
    occurrences = Counter()
    sources = {}
    definition_sources = {}
    files_per_package = Counter()
    for ref, path in sorted(inputs.items()):
        contents = path.read_bytes()
        source_digest.update(ref.encode("utf8") + b"\0" + hashlib.sha256(contents).digest())
        files_per_package[ref.split("/", 1)[0]] += 1
        data = p.yaml.load(contents, Loader=p.yaml.CSafeLoader) or []
        iso.require(isinstance(data, list) and all(isinstance(item, dict) for item in data),
                    f"Unexpected units.yml structure: {ref}")
        for item in data:
            value = item.get("name_brief")
            if isinstance(value, str) and value:
                occurrences[value] += 1
                # Prefer an explicit scenario record as independently checkable provenance.
                rank = ("/scenarios/" not in ref, ref)
                if value not in sources or rank < sources[value]:
                    sources[value] = rank
                if item.get("type"):
                    definition_sources.setdefault(value, ref)

    by_text = defaultdict(list)
    excluded = Counter()
    for key in sorted(occurrences):
        if not key.startswith("id_unit_name_brief_"):
            excluded["non_unit_localization_reference"] += 1
            continue
        if key not in translations or key not in keyed:
            excluded["missing_installed_translation_or_units_snapshot"] += 1
            continue
        text = translations[key]
        if not isinstance(text, str) or not text.strip():
            excluded["blank_or_non_string_translation"] += 1
            continue
        rows = [row for row in keyed[key] if row["text"] == text]
        if not rows:
            excluded["installed_snapshot_text_differs"] += 1
            continue
        for row in rows:
            by_text[text].append((row["n"], sources[key][1], definition_sources.get(key)))
    result = []
    for text, rows in by_text.items():
        primary, source, definition = min(rows)
        result.append(Title(primary, text, tuple(sorted({n for n, _, _ in rows})), source, definition))
    result = tuple(sorted(result, key=lambda row: (row.n, row.text)))
    return result, {
        "units_files": len(inputs), "units_files_by_package": dict(sorted(files_per_package.items())),
        "input_manifest_digest_sha256": source_digest.hexdigest(),
        "explicit_name_brief_occurrences": occurrences.total(), "distinct_field_values": len(occurrences),
        "matched_distinct_field_values": len(occurrences) - excluded.total(),
        "excluded_field_values": dict(sorted(excluded.items())),
        "deduplicated_titles": len(result),
        "deduplicated_titles_with_type_definition": sum(row.definition_source is not None for row in result),
        "length_distribution": dict(sorted(Counter(len(row.text) for row in result).items())),
        "alphabet_size": len(set("".join(row.text for row in result))),
    }


def number_template(text):
    return re.sub(r"[0-9]+", "#", text)


def select_samples(corpus):
    """Select a deterministic stratified holdout before looking at fonts or widths."""
    previous, _alphabet = holdout.fixtures()
    original = json.loads((HERE.parent / "probe-evidence.json").read_text("utf8"))["text_probe"]
    old_cases = original["unit_150"]["extra_samples"]
    seen_ids = {row["n"] for row in old_cases} | set(holdout.SHORT_IDS)
    old_forms = {number_template(row["text"]) for row in old_cases}
    old_forms.update(number_template(text) for _source, text in previous)
    eligible = [row for row in corpus
                if not seen_ids.intersection(row.ids) and number_template(row.text) not in old_forms]

    def rank(row):
        return hashlib.sha256(f"{SALT}\0{row.n}\0{row.text}".encode("utf8")).digest(), row.n

    ordered = sorted(eligible, key=rank)
    chosen = {}
    buckets = {}

    def take(category, candidates, limit):
        buckets[category] = {"eligible_titles": len(candidates), "target": limit}
        picks = [row for row in candidates if row.n not in chosen][:limit]
        buckets[category]["selected"] = len(picks)
        for row in picks:
            chosen[row.n] = {"n": row.n, "text": row.text, "category": category, "length": len(row.text),
                             "same_title_ids": list(row.ids), "source": row.source,
                             "definition_source": row.definition_source}

    short = [row for row in ordered if len(row.text) <= 6]
    normal = [row for row in ordered if 7 <= len(row.text) <= 12]
    take("extreme", sorted(ordered, key=lambda row: (-len(row.text), rank(row))), 6)
    for length in range(13, 19):
        take(f"length_{length}", [row for row in ordered if len(row.text) == length], 5)
    take("understrength", [row for row in ordered if "缺编" in row.text], 6)
    take("ascii_mix", [row for row in ordered if re.search(r"[A-Za-z]", row.text)
                       and re.search(r"[\u3400-\u9fff]", row.text)], 6)
    take("whitespace", [row for row in ordered if any(ch.isspace() for ch in row.text)], 6)
    take("number_punctuation", [row for row in ordered if re.search(r"[0-9]", row.text)
                                and re.search(r"[（）()“”‘’·—-]", row.text)], 5)
    take("normal", normal, 8)
    take("short", short, 6)
    return list(chosen.values()), {
        "seed": SALT, "previously_used_ids": sorted(seen_ids),
        "excluded_previously_used_or_number_variants": len(corpus) - len(eligible),
        "eligible_unique_titles": len(eligible), "selection": buckets,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    before, _manifest = iso.check_baseline()
    corpus, stats = load_title_corpus()
    samples, selection = select_samples(corpus)
    output = {"build": 25892462, "localization": "v1.5.1", "corpus": stats, **selection, "samples": samples}
    data = (json.dumps(output, ensure_ascii=False, indent=2) + "\n").encode("utf8")
    iso.require(iso.check_baseline()[0] == before and not SAMPLE_PATH.is_symlink(), "Unsafe baseline/output")
    if args.record:
        SAMPLE_PATH.write_bytes(data)
    else:
        iso.require(data == SAMPLE_PATH.read_bytes(), "Frozen sample manifest differs")
    print(len(corpus), "deduplicated corpus titles;", len(samples), "held-out samples")


if __name__ == "__main__":
    main()
