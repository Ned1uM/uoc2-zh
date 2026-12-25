"""Resolve the official D1 corpus from fingerprinted base-package dictionaries."""
from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import ZipFile

import d1_a3_reinforcement as menu
import d1_a5_roster as legacy
import d1_candidates as native
import d1_fallback as fallback
import d1_paint as paint
import d1_position as position
import d1_profiles as profiles
import d1_serif as serif
import d1_serif_fit as fit
import d1_serif_package as package
from d1_paint import require


HERE = Path(__file__).resolve().parent
STABLE = "v1.5.2"
TARGET = "v1.5.3-rc.1"
BASELINE = {
    "version": "v1.5.1",
    "zip_sha256": "6c43c358ae52573bd2002ac7cf1bb03489ac33c60726bd2953a8ba8c6c892a43",
    "yaml_sha256": "9173ed7716e7509e8e4bc8ba2b8d0e208f0b406f4f79e2c8651c2aa2704b5883",
}
PREVIOUS = {
    "version": STABLE,
    "zip_sha256": "10083ee7c801efbf455fd3fd1da929015cc058301f1e279254df233bf18358de",
    "yaml_sha256": "78d3fb16abf996afb7d1dacb5b7d3e70dcd263709a3ac1ba59b7e35d8ae29979",
}
DICT = f"{package.BASE_PACKAGE}/{native.iso.LANGUAGE_FILE}"


@dataclass(frozen=True)
class Dictionary:
    version: str
    zip_sha256: str
    yaml_sha256: str
    raw: bytes

    def fingerprint(self):
        return dict(version=self.version, zip_sha256=self.zip_sha256,
                    yaml_sha256=self.yaml_sha256)


def read_dictionary(path, *, version, zip_sha256, yaml_sha256):
    archive = path.read_bytes()
    require(path.name == f"{package.BASE_PACKAGE}-{version}.zip"
            and serif.sha(archive) == zip_sha256, f"Unexpected base package {version}")
    with ZipFile(BytesIO(archive)) as bundle:
        require(bundle.namelist() == [DICT], f"Unexpected {version} base-package members")
        raw = bundle.read(DICT)
    require(serif.sha(raw) == yaml_sha256, f"Unexpected {version} dictionary")
    return Dictionary(version, zip_sha256, yaml_sha256, raw)


def historical():
    release = HERE.parents[2] / "release/v1.5.1"
    return read_dictionary(release / f"{package.BASE_PACKAGE}-v1.5.1.zip", **BASELINE)


def dictionaries(args):
    return (historical(), read_dictionary(args.previous, **PREVIOUS),
            read_dictionary(args.candidate, version=TARGET, zip_sha256=args.zip_sha256,
                            yaml_sha256=args.yaml_sha256))


def add_arguments(parser):
    parser.add_argument("--previous", type=Path, required=True, help=f"Verified {STABLE} base ZIP")
    parser.add_argument("--candidate", type=Path, required=True, help=f"Frozen {TARGET} base ZIP")
    parser.add_argument("--zip-sha256", required=True, help=f"Expected {TARGET} ZIP SHA-256")
    parser.add_argument("--yaml-sha256", required=True, help=f"Expected {TARGET} dictionary SHA-256")


def localizer(rt, dictionary):
    words = rt.p.yaml.load(dictionary.raw, Loader=rt.p.yaml.CSafeLoader)
    require(isinstance(words, dict), "Base dictionary is not a mapping")
    get, errors = fallback.native_locale(words, {})

    @cache
    def resolve(key):
        value = get(key)
        require(not errors and isinstance(value, str) and value.strip() and value == words.get(key)
                and value != key and not set(value) & {"\r", "\n"},
                f"Unexpected {dictionary.version} label at {key}")
        return value

    return resolve, words


def title_keys(data):
    snapshot = (HERE.parents[2] / legacy.STATUS).read_bytes()
    report = json.loads((HERE / "d1-a6.json").read_bytes())
    require(serif.sha(snapshot) == report["review"]["sources"]["v151_status_sha256"],
            "Frozen v1.5.1 registry changed")
    entries = {row["n"]: row for row in json.loads(snapshot)["entries"]}
    keys = {n: entries[n]["k"] for n in data.aliases}
    require(len(keys) == len(set(keys.values())) == 6399
            and all(key.startswith("id_unit_name_brief_") for key in keys.values()),
            "Frozen title-key inventory changed")
    return entries, keys


def tutorial_names(rt, versions, editions):
    """Record the catalog's full-name key separately from the rendered short name."""
    snapshot = json.loads((HERE.parents[2] / legacy.STATUS).read_bytes())["entries"]
    full, = (record["k"] for record in snapshot if record["n"] == 16800)
    before, current = editions[-2:]
    short = current[15397]
    require(full != short["key"] and 16800 not in current, "Full-name key leaked into white-title scope")
    return dict(short_n=15397, short_key=short["key"], short_before=before[15397]["title"],
                short_candidate=short["title"], full_n=16800, full_key=full,
                full_before=localizer(rt, versions[-2])[0](full),
                full_candidate=localizer(rt, versions[-1])[0](full))


def subtitle_profiles(rt, work, data, resolves):
    """Measure the blue-text envelope for the actual dictionary variants."""
    paths, unit = paint.isolated(rt, work)
    require(unit == data.unit, "Unexpected unmodified subtitle style")
    portraits = dict(data.portraits)
    labels = {}
    with paint.painter(rt, paths) as draw:
        for kind, resources in sorted(data.resources.items()):
            definition, = resources["definitions"]
            key = definition["subtitle_key"]
            values = tuple(get(key) for get in resolves)
            require(values[0] == definition["zh_subtitle"], f"Stale subtitle definition for {kind}")
            labels[kind] = values
            variants = set(values[1:]) - {values[0]}
            if not variants:
                continue
            desc = rt.p.yaml.safe_load((rt.p.GAME / "_packages" / definition["source"]).read_bytes())
            require(desc["name_brief"] == key, f"Unexpected subtitle key for {kind}")
            color = unit["unit_type_colors"][desc["faction"]]
            for scale, layout in data.layouts.items():
                at = (layout["title_anchor_after_shadow"][0], position.anchor_for(unit["unit_type_h"], scale))
                prior = portraits[kind, scale]
                top = dict(prior.top)
                for text in sorted(variants):
                    rec, surface = draw(unit["unit_type_font"], text, scale, at, color)
                    require(not rec["missing"], f"Missing blue-text glyph for {kind}/{scale}")
                    for x, y in profiles.profile(surface, True).items():
                        top[x] = min(y, top.get(x, y))
                portraits[kind, scale] = profiles.Obstacle(prior.right, top)

    @cache
    def get(types, scale, marker=False):
        selected = [portraits[kind, scale] for kind in types]
        if marker:
            selected.append(profiles.Obstacle(data.markers[scale], {}))
        return profiles.combine(selected)

    return portraits, get, labels


def load(rt, work, titles, versions):
    """Keep all historical drawings reproducible while fitting actual full strings."""
    data = fit.load(rt, work, titles, layouts=menu.layouts(rt))
    entries, keys = title_keys(data)
    localized = tuple(localizer(rt, edition) for edition in versions)
    resolves, dictionaries_raw = zip(*localized, strict=True)
    new_short_keys = {key for key in dictionaries_raw[-1].keys() - dictionaries_raw[-2].keys()
                      if isinstance(key, str) and key.startswith("id_unit_name_brief_")}
    require(not new_short_keys, f"New candidate short-name keys require source evidence: {sorted(new_short_keys)}")
    names = {n: tuple(get(key) for get in resolves) for n, key in keys.items()}
    require(all(values[0] == titles[data.aliases[n]] for n, values in names.items()),
            "Frozen title spelling differs from the historical dictionary")
    rows = {n: {"key": key} for n, key in keys.items()}
    exact, checks = legacy._key_types(rt, data, entries, rows)

    by_text = {text: n for n, text in titles.items()}
    for n, row in json.loads((HERE / "d1-a6.json").read_bytes())["review"]["white"].items():
        require(names[int(n)][1] == row["text"], "v1.5.2 archive differs from Alpha 6")
        require(by_text.setdefault(row["text"], row["test_n"]) == row["test_n"],
                "Alpha 6 reused a conflicting identifier")

    direct, conditional = defaultdict(set), defaultdict(set)
    dictionaries = [dict() for _ in versions]
    for n, key in sorted(keys.items()):
        types, alternatives = exact[key]
        all_types = types | alternatives
        require(all_types and all_types <= data.resources.keys(),
                f"Unprofiled title context for {n}: {sorted(all_types - data.resources.keys())}")
        for values, text in zip(dictionaries, names[n], strict=True):
            test_n = by_text.setdefault(text, 40000 + n)
            direct[test_n].update(types)
            conditional[test_n].update(alternatives)
            values[n] = dict(key=key, title=text, test_n=test_n,
                             direct=sorted(types), conditional=sorted(alternatives))
    current = {n: text for text, n in by_text.items()}
    require(len(current) == len(by_text) and set(current) == direct.keys()
            and all(direct.values()), "Competing IDs or orphaned names in D1")
    alternatives = {n: kinds - direct[n] for n, kinds in conditional.items() if kinds - direct[n]}
    portraits, get, subtitles = subtitle_profiles(rt, work, data, resolves)
    expanded = SimpleNamespace(**(vars(data) | dict(titles=current, direct=dict(direct),
                                                    conditional=alternatives, portraits=portraits, get=get)))
    return expanded, dictionaries, subtitles, checks


def isolated_runtime(work, dictionary):
    """Supply the engine probe with its archived reference, independent of installed Mods."""
    reference = work / "reference"
    language = reference / native.iso.LANGUAGE_FILE
    language.parent.mkdir(parents=True)
    language.write_bytes(dictionary.raw)
    return patch.object(native.p, "INSTALLED", reference)
