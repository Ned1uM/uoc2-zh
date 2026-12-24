"""Bounded supplemental checks for generated guard names. No scenario reachability claim."""
from copy import copy
from types import SimpleNamespace

import d1_serif_fit as fit
from d1_paint import require
from d1_serif import Y

# Test both infantry portraits in the installed type inventory, including alternate DLC art.
TYPES = {"rsi": ("rsi_inf_43", "rsi_inf_dlc10"),
         "czechoslovak_s": ("cz_s_inf2_dlc9", "cz_s_inf_dlc9")}
NATIONS = {"rsi": "意大利社会共和国", "czechoslovak_s": "捷克斯洛伐克"}
LIMIT = 99  # Test interval, not an upper bound in game code.


def plan(code, i):
    country = NATIONS[code]
    if code == "rsi":
        # Place the country first. Preserve the ordinal when there is room.
        display = f"{country}第{i}警卫队" if i < 10 else f"{country}警卫{i}队"
        return 14, False, display
    return (16 if i < 10 else 15), False, f"第{i}{country}警卫队"


def generated(rt, data):
    language = rt.p.yaml.load((rt.p.INSTALLED / rt.iso.LANGUAGE_FILE).read_bytes(), Loader=rt.p.yaml.CSafeLoader)
    nationalities = rt.p.yaml.safe_load((rt.p.BASE/"data/entity_types/nationalities.yml").read_bytes())
    template = language["id_security_unit_name_brief"]
    require(template == "第{}{}警卫队", "Security naming template changed")
    proxy = rt.p.native("uoc2/state/proxy/game_proxy.pyc", "GameProxy.get_security_unit_next_names", {})
    require({"id_", "_name_brief", "id_security_unit_name_brief"} <= set(proxy.__code__.co_consts),
            "Security nationality lookup changed")
    counter = rt.p.native("uoc2/state/game/game.pyc", "Game.get_security_unit_next_number", {})
    rules = {}
    for code, types in TYPES.items():
        country = language[f"id_{code}_name_brief"]
        prefix = nationalities[code]["short"] + "_inf"
        require(country == NATIONS[code] and set(types) == {k for k in data.resources if k.startswith(prefix)},
                f"Review auxiliary portraits for {code}")
        pool = SimpleNamespace(security_units={code: []})
        for i in range(1, LIMIT+1):
            require(counter(pool, code) == i, "Guard numbering changed")
            title = template.format(i, country)
            rules[title] = plan(code, i)
            pool.security_units[code].append(None)
        require(counter(pool, code) == LIMIT+1, "Review next index outside test interval")
    require(len(rules) == len(TYPES)*LIMIT and not rules.keys() & set(data.titles.values()),
            "Duplicate or registered generated title")
    return rules


def check(render, data, style, filename, *, scales=fit.SCALES, anchor_y=Y, single_limit=fit.LIMIT, model_limit=None):
    # Keep all synthetic pairs outside both official roster counts.
    aux = copy(data)
    aux.conditional = {}
    aux.direct = {code: set(types) for code, types in TYPES.items()}
    report = {}
    for code, country in NATIONS.items():
        metrics = {}
        for scale in scales:
            coverage = []
            def audit(n, s, kind, model, subgap, count, pixels):
                if model_limit is not None:
                    area = data.areas[kind, s]
                    require(count*100 <= model_limit*area, f"Guard model coverage {n}/{kind}/{s}")
                    coverage.append(count/area)
            rows = [fit.measure(render, aux, code, f"第{i}{country}警卫队", style, filename, scale, audit,
                                anchor_y=anchor_y)
                    for i in range(1, LIMIT+1)]
            require(all(r.ok(scale, single_limit) and not r.prefix for r in rows), f"Guard geometry conflict {code}/{scale}")
            metrics[str(scale)] = dict(titles=len(rows), types=TYPES[code], max_width=max(r.width for r in rows),
                                       min_frame=min(r.margin for r in rows), min_subtitle=min(r.subtitle for r in rows),
                                       min_marker=min(r.marker for r in rows),
                                       max_model_fraction=max(r.hits/r.pixels for r in rows))
            if coverage:
                metrics[str(scale)]["max_single_model_coverage"] = max(coverage)
        report[code] = metrics
    return dict(start=1, end=LIMIT, actual_deployment_verified=False, bounds=report)
