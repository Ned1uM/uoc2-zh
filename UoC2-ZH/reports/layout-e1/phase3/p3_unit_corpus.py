"""Recover the name and type for each actual unit slot in the stock scenarios."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from e1_sheets_data import _entries, _kind, _load, _segments, _source


@dataclass(frozen=True)
class Reference:
    source: str
    condition: str
    direct: bool = True


@dataclass
class Units:
    definitions: dict
    names: dict = field(default_factory=lambda: defaultdict(dict))
    kinds: dict = field(default_factory=lambda: defaultdict(dict))
    xp: dict = field(default_factory=lambda: defaultdict(dict))
    supply: dict = field(default_factory=lambda: defaultdict(dict))
    movements: dict = field(default_factory=lambda: defaultdict(dict))
    modifiers: dict = field(default_factory=lambda: defaultdict(dict))
    counts: Counter = field(default_factory=Counter)


def keep(table, key, ref):
    previous = table.get(key)
    if previous is None or (ref.direct and not previous.direct):
        table[key] = ref


def _pairs(item, original, options, chains, source, uncertain):
    if item.get("type"):
        return {original["type"]:Reference(source, "关卡槽显式指定兵种")}
    pairs = {}
    for rule_file, start, rules in options:
        kind = _kind(original, start, rules, chains)
        if kind is None:
            continue
        direct = kind == original["type"] and not uncertain
        evidence = source+f" + {rule_file.as_posix()}#段开始日期与单位类型规则"
        keep(pairs, kind, Reference(evidence, "该战役段保留编制" if direct else "按战役段、开始日期或变体成立", direct))
    if not pairs:
        pairs[original["type"]] = Reference(source, "从关卡名册继承默认兵种", not options and not uncertain)
    return pairs


def collect(env):
    root = env.game/"_packages"
    definitions = {p.stem: (p.relative_to(root).as_posix(), _load(p))
                   for p in sorted(root.glob("*/data/entity_types/unit_types/*.yml"))}
    chains = {kind: chain for path in sorted(root.glob("*/data/entity_types/unit_type_upgrades.yml"))
              for chain in _load(path, []) for kind, _ in chain}
    data = Units(definitions)
    for doc in sorted(root.glob("*/data/*/*.usc")):
        roster_file = doc/"units.yml"
        roster = {item["id"]:item for item in _load(roster_file, [])}
        segments = _segments(doc)
        by_scenario = defaultdict(list)
        for (tag, _), options in segments.items():
            by_scenario[tag].extend(options)
        for tag, variant, folder, tables in _entries(doc):
            exact = segments.get((tag, variant))
            options = [(path.relative_to(root),day,rules) for path,day,rules in (exact or by_scenario[tag])]
            uncertain = bool(options and not exact)
            main = _load(doc/"scenarios"/tag/"main.yml")
            if variant:
                main.update(_load(folder/"main.yml", {}))
            motor = main.get("motor_pooled_units") or {}
            for filename in ("units.yml","enroute_units.yml","prepositioned_assets.yml"):
                channel = "enroute_unit" if filename == "enroute_units.yml" else "unit"
                for path, outer in tables[filename]:
                    item = outer if filename == "units.yml" else outer.get("unit")
                    if not item:
                        continue
                    uid = item["id"]
                    original = item if item.get("type") else roster[uid]
                    key = original["name_brief"]
                    source = _source(root, path, outer.get("id",uid))
                    if not item.get("type"):
                        source += " + "+_source(root, roster_file, uid)
                    if channel == "enroute_unit":
                        source += f"（在途回合 {outer.get('on_turn')}）"
                    data.counts[filename] += 1
                    for kind, ref in _pairs(item,original,options,chains,source,uncertain).items():
                        kind_file, definition = definitions[kind]
                        keep(data.names[channel,key],kind,ref)
                        keep(data.kinds[channel],kind,ref)
                        move = definition["movement"]
                        ref = Reference(f"{ref.source} + {kind_file}#movement",ref.condition,ref.direct)
                        keep(data.movements[channel],move,ref)
                        if filename == "prepositioned_assets.yml" and outer["type"] in ("lci","para_plane"):
                            keep(data.modifiers[channel],(outer["type"],move,move),ref)
                        if filename == "units.yml" and uid in motor:
                            keep(data.modifiers[channel],("motor_pool",move,"mobile"),
                                 Reference(f"{ref.source} + {_source(root,folder/'main.yml')}#motor_pooled_units",ref.condition,ref.direct))
                    for field_name in ("xp","supply"):
                        if type(item.get(field_name)) is int:
                            getattr(data,field_name)[channel].setdefault(item[field_name],source)
    return data
