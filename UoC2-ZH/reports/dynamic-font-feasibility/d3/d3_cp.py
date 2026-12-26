"""Replay the HQ title arguments in memory. No game import, UI, saves or rendering."""
from collections import Counter
import importlib.util
import marshal
from pathlib import Path
from types import FunctionType, SimpleNamespace as NS

from d3_roster import CODE, collect, pinned
from d2_cases import descendants


def _replay(game):
    # Build 25892462, state/constants:43–44 and entities/data_validation/hq:41–47.
    pinned(game / "lib/uoc2/state/constants.pyc",
           "e2349648ec7009018746a33ee96b74df17d1eaa5c1c3395b9c5f1337c4723fff")
    values = {}
    total = NS(set_value=lambda text: values.update(total=text),
               set_text_css_state=lambda state: values.update(css=state))
    app = NS(sys=NS(get_widget_by_name=lambda key: total if key == "hq_sheet.cp_total" else None,
                    get_window_by_name=lambda key: None),
             settings=NS(gameplay=NS(show_super_tooltips=True)),
             tooltips=NS(set_full_name=lambda key: values.update(tooltip=key)))
    env = dict(__builtins__=dict(str=str, bool=bool, dict=dict, vars=vars), app=app, SimpleNamespace=NS)
    functions = {}
    for part in ("state/entities/hq", "state/entities_view/hq", "game_world/hq_ctrl"):
        key = f"uoc2/{part}.pyc"
        blob = pinned(game / "lib" / key, CODE[key])
        if blob[:4] != importlib.util.MAGIC_NUMBER:
            raise ValueError("请使用匹配原版字节码的 Python 3.14")
        for code in descendants(marshal.loads(blob[16:])):
            functions[code.co_qualname, code.co_firstlineno] = code

    def bind(name, line):
        return FunctionType(functions[name, line], env)

    class State(NS):
        supp_max_cp = property(bind("HQState.supp_max_cp", 146))
        current_max_cp = property(bind("HQState.<lambda>", 140))

    class View:
        __init__ = bind("HQ.__init__", 36)

    class Controller(NS):
        brass = property(bind("HQCtrl.brass", 93))
        init = bind("HQCtrl._init_sheet", 135)
        tooltip = bind("HQCtrl.slot_tooltip_hq_sheet", 1070)

        def set_widget_value(self, key, value):
            values[key] = value

        def enable_disable_widget(self, *args):
            pass

        def set_widget_stub_value(self, *args):
            pass

    ctrl = Controller(game_proxy=NS(hq_prisoner_target=lambda ident: 5))
    # Only the title and CP tooltip calls are captured. Unrelated gameplay data are stubs.
    state = State(_gamelike=NS(IS_GAME=True), _template=NS(faction=None, nationality=None, fp_max_steps=0),
                  uv=None, xp=0, name_super_brief=None, _number_of_xs=3, branch_levels={}, branch_actions={},
                  prisoners=0, loss_count=0, overrun=False, moved=False, xp_target=0, motor_pool_flag=False,
                  intels_revealed=0, branches={}, trucks=0, fixed_movement=0, fixed_range=0,
                  mp_movement=0, mp_rail=0, mp_range=0)

    def run(row, base, supply, cp, unit, tips=True):
        values.clear()
        state.id, state.template, state.persistent = row["hq_id"], row["template"], row["persistent"]
        state.name_full, state.name_brief = row["full_key"] or None, row["brief_key"]
        state.general = row["general_id"]
        state._general = NS(name_brief=row["general_key"], name_full=None) if state.general else None
        state.max_cp, state.supply, state.cp = base, supply, cp
        ctrl.hq, ctrl.unit = View(state, False, None), unit
        ctrl.init(True)
        app.settings.gameplay.show_super_tooltips = tips
        ctrl.tooltip("hq_sheet.cp_total")
        if (values["hq_sheet.hq_name"], values["hq_sheet.general_name"]) != (row["name_key"], row["general_key"]):
            raise ValueError("指挥点状态切换改变了司令部或将领名称键")
        return values["hq_sheet.cp_remaining"], values["total"], values["css"], values.get("tooltip")

    return run


def _cases():
    # 3–9 are nominal limits, not a guarantee about arbitrary live or saved states.
    for base in range(3, 10):
        for supply, limit in ((3, base), (2, base - 2), (1, 0), (0, 0)):
            for cp in range(limit + 1):
                for unit in (True, False):
                    css = None if unit else "brass"
                    if supply == 2:
                        css = "suppressed" if unit else "brass_suppressed"
                    tip = f"hq_sheet.cp_total_{supply}" if supply < 3 else None
                    yield (base, supply, cp, unit), (str(cp), f"/{limit or '-'}", css, tip)


def verify(game: Path, base_zip: Path) -> dict:
    """Check each distinct deployment source, then vary its CP inputs independently."""
    rows, summary = collect(game, base_zip)
    sources = {r["source"]: r for r in rows if r["kind"] != "catalogue" and not r["inherited"]}
    run = _replay(Path(game))
    cases = list(_cases())
    titles, tips = set(), set()
    initial = synthetic = 0
    for row in sources.values():
        for unit in (True, False):
            got = run(row, row["nominal_max_cp"], row["supply"], row["cp"], unit)
            if got != (row["cp_remaining_text"], row["cp_total_text"], None if unit else "brass", None):
                raise ValueError(f"原版部署的指挥点与语料不符 {row['source']}")
            initial += 1
        for args, expected in cases:
            got = run(row, *args)
            if got != expected:
                raise ValueError(f"指挥点重放不符 {row['source']} {args} {got} != {expected}")
            titles.add(got[:3])
            tips.add(got)
            synthetic += 1

    examples = []
    for scenario, supply, cp, unit in (
            ("leningrad_novgorod", 3, 3, False), ("leningrad_novgorod", 3, 0, True),
            ("leningrad_novgorod", 2, 1, False), ("leningrad_novgorod", 2, 0, True),
            ("leningrad_novgorod", 1, 0, True), ("leningrad_novgorod", 0, 0, False),
            ("kurland_pocket", 3, 9, False), ("kurland_pocket", 2, 7, True)):
        row = next(r for r in sources.values() if r["scenario"] == scenario and r["hq_id"] == 27)
        args = row["nominal_max_cp"], supply, cp, unit
        rem, total, css, tip = run(row, *args)
        if run(row, *args, tips=False) != (rem, total, css, None):
            raise ValueError("关闭超级提示后仍改写提示或改变标题")
        examples.append(dict(scenario=scenario, hq_id=27, name=row["name"], general=row["general"],
                             nominal_max_cp=args[0], supply=supply, unit_selected=unit, cp_remaining=rem,
                             cp_total=total, css=css, tooltip_override=tip))

    counts = Counter(str(r["nominal_max_cp"]) for r in sources.values())
    return dict(build=summary["build"], live_game_tested=False, source_rows=len(sources),
                source_tables=len({s.rsplit("#", 1)[0] for s in sources}),
                key_general_pairs=len({(r["name_key"], r["general_id"]) for r in sources.values()}),
                translated_pairs=len({(r["name"], r["general"]) for r in sources.values()}),
                initial_limits=dict(sorted(counts.items())), initial_supply=sorted({r["supply"] for r in sources.values()}),
                initial_replays=initial, synthetic_replays=synthetic, cases_per_source=len(cases),
                title_states=len(titles), tooltip_states=len(tips), examples=examples,
                scope="只重放视图和控件传值。按每份部署原值对照，再合成上限 3–9、补给 0–3、余点 0 至当前上限。"
                      "不推断战役继承、实机可达性、布局或绘制。")
