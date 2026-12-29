"""目标/计分的行内净宽，按来源、难度和条件取样。禁止把样本当作战斗结果。

width 是整段名称（含程序加的前后缀）的物理像素上限。只量邻项，不量名称。
同键同控件同状态取最窄，width_max 留存另一端。每条保留最窄档的输入实例。
"""
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from math import ceil
from types import SimpleNamespace as NS
from typing import NamedTuple

from p2_shared import SCALES, require
from e1_sheets_data import _entries, _load
from p2_panel_replay import (
    DEPS, PRIMARY, BONUS, DESCRIPTION, DEADLINE, SCORE, VALUE, RESULT, TOTAL, CAMPAIGN,
    OBJECTIVE, SCORING, Presenter, inputs,
)


LEVELS = ("classic", "normal", "easy", "hard")
MODES = ("未完成", "完成", "失败")
RESULT_KEYS = ("enemy_kia", "prisoners", "casualties", "destruction")


class Event(NamedTuple):
    primary: bool
    kind: str
    turns: int
    hold: int
    num: int
    deadline: int | None
    reward: str | None
    turn: int
    status: str
    prestige: int
    points: int
    total: int

    def view(self):
        captured, failed = self.status == "完成", self.status == "失败"
        # 同一状态只需一个计数：它只进入第二行说明，不影响相邻字段的占位。
        count = self.num if ((captured and self.kind == "prisoners") or
                             (failed and self.kind in ("loss_max_spec", "loss_max_step", "destroy_max"))) else 0
        return NS(id=1, primary=self.primary, captured=captured, failed=failed, name_brief="NAME",
                  model=NS(type=self.kind, turns=self.turns, hold=self.hold, num=self.num, _count=count),
                  reward=NS(type=self.reward, token="B"), take_by_turn=lambda: self.deadline,
                  prestige_value_now=lambda: self.prestige, score_value_now=lambda: self.points,
                  earned_prestige=lambda: self.prestige if captured else 0 if failed else None,
                  earned_score=lambda: self.points if captured else 0 if failed else None,
                  total_available_score=lambda: self.total)


def _events(constants, native, entry, length):
    """状态代表点覆盖所有不同相邻串。逾期后仅主要目标继续走未完成路径。"""
    source, row, model, turns, deadline = entry
    primary = row["primary"]
    reward = row.get("reward") or {}
    context = NS(primary=primary, turns=turns, _model=NS(MODEL_TYPE=model.type),
                 _reward=NS(REWARD_TYPE=reward.get("type"), prestige=reward.get("prestige", 0)),
                 _gamelike=NS(_constants=constants, turn=1))
    total = native["total_score"](context)
    points = {1}
    if deadline is not None and 1 <= deadline <= length:
        points.add(deadline)
    if primary and turns > 0:
        points.update(range(turns+1, min(length, turns+len(constants.primary_prestige_table))+1))
    captured = set()
    for turn in sorted(points):
        context._gamelike.turn = turn
        award = native["_earned_prestige_score"](context)
        statuses = [MODES[0]]
        if award not in captured:
            captured.add(award)
            statuses.append(MODES[1])
        if turn == 1 and not primary:
            statuses.append(MODES[2])
        for status in statuses:
            yield Event(primary, model.type, getattr(model, "turns", 0), getattr(model, "hold", 0),
                        getattr(model, "num", 0), deadline, reward.get("type"), turn, status, *award, total)


def _rows(env, data, stats):
    """E1 变体覆盖/删除与 D2 的模型转换和稳定排序，连同没有专用目标表的变体。"""
    packages = env.game / "_packages"
    d2, cfg = data.d2, data.constants
    native = d2.presenters(env.game, env.values["text"])
    scenes = variants = effective = 0
    raw, retained, literals, samples = set(), set(), {}, Counter()
    events = {}
    per_level = Counter()
    for doc in sorted(packages.glob("*/data/*/*.usc")):
        for scenario, variant, folder, tables in _entries(doc):
            scenes += 1
            variants += int(bool(variant))
            name = f"{doc.stem}/{scenario}" + ("/"+variant if variant else "")
            main = _load(doc/"scenarios"/scenario/"main.yml")
            if variant:
                main.update(_load(folder/"main.yml", {}))
            adjustable = "no_length_modification" not in main.get("flags", [])
            groups = defaultdict(list)
            for source, row in tables["objectives.yml"]:
                raw.add((source, row["id"]))
                groups[row["player_faction"]].append((source, row))
                require(row.get("earned") is None and row["state"] == 0, "初始目标状态变化")
                effective += 1
            for level, (faction, rows) in product(LEVELS, sorted(groups.items())):
                extra = cfg.extra_turns_on_objectives.get(level, 0) if adjustable else 0
                length = main["base_num_turns"] + (cfg.extra_turns_on_scenario_length.get(level, 0)
                                                    if adjustable else 0)
                for rank, entry in enumerate(d2.visible_models(rows, extra, length), 1):
                    path, row = entry[:2]
                    retained.add((path, row["id"]))
                    key = row["name_brief"]
                    ref = path.relative_to(packages).as_posix() + "#" + str(row["id"])
                    if key not in env.rows:
                        require(not key.startswith("id_"), "目标键未进入 E1 "+key)
                        literals[key] = ref
                    per_level[level] += 1
                    for event in _events(cfg, native, entry, length):
                        samples[event.status] += 1
                        code = key, event
                        if code not in events:
                            events[code] = NS(key=key, source=ref, scene=name, faction=faction,
                                              rank=rank, level=level, levels=set(), count=0)
                        examples = events[code]
                        examples.count += 1
                        examples.levels.add(level)
    require(len(raw) == 2093 and len({k[0] for k in raw}) == 337, "目标资源计数变化")
    stats.update(scenes=scenes, variants=variants, source_rows=len(raw), effective_rows=effective,
                 visible_sources=len(retained), visible_by_level=dict(per_level), literals=literals,
                 excluded_sources=sorted(f"{p.relative_to(packages).as_posix()}#{n}" for p, n in raw-retained),
                 conditional_samples=dict(samples), distinct_key_events=len(events))
    return events


def _phase(event):
    if event.status != MODES[0]:
        return event.status
    if event.deadline is None:
        return "未完成·无期限栏"
    if event.turn < event.deadline:
        return "未完成·期限前"
    return "未完成·到期" if event.turn == event.deadline else "未完成·逾期"


def _profile(env, data, events, scale, enhanced):
    """逐种绘制输入调用原生程序，按键、状态保留最窄/最宽净宽和最窄实例。"""
    presenter = Presenter(env, data, scale, enhanced)
    row, rail = presenter.row_width, presenter.rail
    by_group = {}
    min_clearance, max_number, seen = rail, 0, set()
    deadline_widths = defaultdict(dict)
    score_pairs = defaultdict(set)
    reward_values = defaultdict(set)

    @lru_cache(None)
    def width(control, text):
        return env.width(control, scale, enhanced, text)

    @lru_cache(None)
    def trace(event):
        nonlocal min_clearance, max_number
        result = presenter.trace(event.view(), event.turn)
        # token 的实际字符按战役会议和路线取值。A 的图更窄，其他 25 种相同。
        images = set(result.images)
        if "obj_token_B" in images:
            images.update(k for k in data.icons if k.startswith("obj_token_"))
        icon = ceil(max(data.icons[k] for k in images)*scale/200)
        number = width(PRIMARY, result.award)
        edges = [icon, presenter.number_x + number if number else 0,
                 0 if event.primary else presenter.rect]
        require(max(edges) <= rail, "奖励图或数字进入目标文本区")
        min_clearance = min(min_clearance, rail-max(edges))
        max_number = max(max_number, number)
        seen.update(images)
        due = width(DEADLINE, result.due)
        suffix = width(VALUE, result.suffix)
        value = width(VALUE, result.value)
        if result.due:
            deadline_widths[DEADLINE][event.deadline] = due
        if result.suffix and event.deadline and event.turn < event.deadline:
            deadline_widths[VALUE][event.deadline] = suffix
        phase = _phase(event)
        if event.primary and phase == "未完成·无期限栏":
            raise ValueError("主要目标出现非领土模型")
        reward_values[("主要" if event.primary else "额外") + phase].add(result.award or "无")
        score_pairs[phase].add((result.suffix, suffix, result.value, value))
        return result, icon, number, due, suffix, value

    def add(key, control, state, occupied, event, example, extra):
        if key not in env.rows:
            return
        group = key, control, state
        net = row-occupied
        if group not in by_group:
            by_group[group] = NS(width=None, largest=net, levels=set(), count=0)
        merged = by_group[group]
        merged.levels.update(example.levels)
        merged.count += example.count
        merged.largest = max(merged.largest, net)
        if merged.width is not None and merged.width <= net:
            return
        merged.width = net
        merged.output = dict(key=key, control=control, scale=scale, enhanced=enhanced, state=state,
                             width=net, row_width=row, reserved=occupied, source=example.source,
                             scene=example.scene, faction=example.faction, rank=example.rank,
                             level=example.level, turn=event.turn, deadline=event.deadline,
                             strike=event.status != MODES[0],
                             evidence="replay" if event.status == MODES[0] else "model", **extra)

    for (key, event), example in events.items():
        phase = _phase(event)
        result, icon, number, due, suffix, value = trace(event)
        control = PRIMARY if event.primary else BONUS
        shared = dict(rail=rail, icon_px=icon, award=result.award, award_px=number,
                      reward="primary" if event.primary else event.reward)
        if event.primary:
            add(key, control, phase, rail+due, event, example,
                dict(shared, side=result.due, deadline_px=due, detail="左栏含图标和威望，右对齐期限另扣。"))
        else:
            # 额外目标没有独立期限栏。两行均只扣固定左栏，计分仍可有期限。
            add(key, control, event.status, rail, event, example,
                dict(shared, detail="图标、底板与威望共用左栏，期限写在下一行说明。"))
            desc, args = result.desc
            add(desc, DESCRIPTION, event.status, rail, event, example,
                dict(shared, args=list(args), objective_key=key,
                     detail="第二行另绘。计数仅为状态样例，不参与第一行净宽计算。"))
        prefix = "" if result.score_name == "NAME" else result.score_name.replace("NAME", "〔短名〕")
        add(key, SCORE, phase + ("·"+prefix if prefix else ""), suffix+value, event, example,
            dict(side=result.suffix, suffix_px=suffix, value=result.value, value_px=value,
                 detail=("净宽含程序拼接的 "+prefix+"。" if prefix else "扣同行后缀与右对齐的得分/满分。")))

    records = [g.output | dict(occurrences=g.count, width_max=g.largest, levels=sorted(g.levels))
               for g in by_group.values()]
    for control, values in deadline_widths.items():
        records.append(dict(key="id_sheet_turn", control=control, scale=scale, enhanced=enhanced,
                            state="期限前·占位", width=None, row_width=row, evidence="replay",
                            source=(OBJECTIVE+":185–192" if control == DEADLINE else SCORING+":137–158"),
                            detail="保留前导空格。具体净宽还需同排名称实宽，本阶段只测期限自身占位。",
                            occupied_by_turn={str(n): values[n] for n in sorted(values)}))
    # 两个空名回退分支都存在于 E1，但本批静态短名没有空译文。
    require(all(env.lookup(key) for key in {k for k, _ in events if k in env.rows}),
            "空目标名需单独纳入实际回放")
    for control, line in ((PRIMARY, "181"), (BONUS, "339")):
        records.append(dict(key="id_sheet_not_defined", control=control, scale=scale, enhanced=enhanced,
                            state="空名回退·无右期限", width=row-rail, row_width=row, reserved=rail,
                            rail=rail, evidence="model", source=OBJECTIVE+":"+line,
                            detail="模板回退，本批无空译目标；主要目标若另有期限，还需扣其占位。"))
    label = "id_sheet_bonus_objectives"
    bonus = next(e for _, e in events if not e.primary).view()
    for n in (7, 8):
        presenter.render(presenter.objective, bonus, 1, count=n)
        require(((label, ()) in presenter.canvas.calls) == (n == 7), "额外目标分组标题条件变化")
    records.append(dict(key=label, control="sheet:objective#bonus_font", scale=scale, enhanced=enhanced,
                        state="有额外目标且合计不足八条", width=row, row_width=row, reserved=0,
                        evidence="replay", source=OBJECTIVE+":202–207,311–331",
                        detail="分组标题独占一行。七项与八项分界用重复条目回放。"))
    records.extend(_totals(env, data, presenter, scale, enhanced, width))
    stats = dict(row_width=row, rail=rail, objective_area=row-rail, award_x=presenter.number_x,
                 bonus_rect=presenter.rect, widest_award=max_number, min_rail_gap=min_clearance,
                 icon_count=len(seen), distinct_replays=trace.cache_info().misses,
                 award_samples={k: sorted(v) for k,v in sorted(reward_values.items())},
                 score_samples={k: [list(t) for t in sorted(v)] for k,v in sorted(score_pairs.items())})
    trace.cache_clear()
    width.cache_clear()
    return records, stats


def _totals(env, data, presenter, scale, enhanced, width):
    """总计行只需正倍率占位。分类分值随对局变化，示例并非全局上界。"""
    row = presenter.row_width
    cfg = data.constants
    tracks = sorted({0, *(_load(p)["level"] for p in
                     (env.game/"_packages").glob("*/data/campaigns/*.usc/fronts/*/segments/*/data.yml"))})
    rates = defaultdict(list)
    for level, track in product(LEVELS, tracks):
        value = cfg.score_modifier_for_play_level.get(level, 0) + cfg.score_modifier_for_track_level.get(track, 0)
        rates[value].append(f"{level}/{track}")
    for rate in sorted(rates):
        rows = presenter.render(presenter.score, None, 1, campaign=True, multiplier=rate)
        total = rows[-1]
        extra = total.texts[1] if rate else ""
        require(total.justify == "right" and total.gaps == ([4] if rate else [])
                and rows[-2].texts == [env.lookup("id_sheet_campaign_total", 0)], "总计行结构变化")
        occupied = sum(total.gaps) + width(SCORE, extra)
        yield dict(key="id_sheet_total", control=TOTAL, scale=scale, enhanced=enhanced,
                   state=f"倍率 +{rate}%" if rate else "无倍率", row_width=row, reserved=occupied,
                   width=row-occupied, side=extra, scenarios=rates[rate], source=SCORING+":232–247",
                   detail="难度/战役段等级组合举例。正倍率额外扣 4 个物理像素与倍率文字，独立关卡段等级为 0。",
                   evidence="replay")
    yield dict(key="id_sheet_campaign_total", control=CAMPAIGN, scale=scale, enhanced=enhanced,
               state="战役", row_width=row, reserved=0, width=row, evidence="replay",
               source=SCORING+":218–228", detail="右对齐整行，累计数值为模板参数。")
    # 此处点数是已结算的分类分值，不是单位数或士兵数。
    for magnitude in (0, 1, 99, 9999):
        for sign in (1, -1):
            rows = presenter.render(presenter.score, None, 1, points=sign*magnitude)
            for i, key in enumerate(RESULT_KEYS):
                if (i < 2) != (sign == 1):
                    continue
                category = "id_sheet_result_"+key
                label, value = rows[2*i:2*i+2]
                require(label.texts == [env.lookup(category)] and value.justify == "right",
                        "统计项的标题或数值顺序改变")
                right, = value.texts
                occupied = width(VALUE, right)
                yield dict(key=category, control=RESULT, scale=scale, enhanced=enhanced,
                           state="初始零分" if not magnitude else "示例 "+right, row_width=row,
                           reserved=occupied, width=row-occupied, side=right, source=SCORING+":175–200",
                           detail="空分值显示短横。" if not magnitude else "合成位数边界，不保证可达，也不是最大分值。",
                           evidence="model" if magnitude else "replay")


def collect(env):
    data = inputs(env)
    stats = dict(research_dependencies=list(DEPS), profiles={},
                 algorithm="目标行宽减固定左栏和右期限。计分行宽减名称后缀、已得/满分。取同组最窄，不留人为安全边。",
                 conditions=[
                     "按玩家阵营、模型、期限排序后共取前八项。场景含变体继承、删除与覆盖；难度不是四次实玩。",
                     "replay 对应原生绘制调用记录和真实字体测得的相邻串。坐标以 D2 几何记录及 E1 实参核对。",
                     "未完成只是一种面板输入。完成及失败是合成状态，按模型记录值回放，不主张可达。只计常规回合。",
                     "到期及以后主要目标隐藏期限；计分栏改显示括号内分值。逾期只取主要目标各计分档的首个回合。",
                     "token 图按 A–Z 资源的最大外框预留，不推断当前会议实选字母。固定左栏中图标和数字不可叠加扣除。",
                     "occurrences 为条件样本数，含难度和各计分档，非唯一场次数。source 和 scene 对应最窄样本。",
                     "目标名净宽按显示串整体计算，含程序拼接。无词典键的原文另列，名称和说明不做超宽扫描。"],
                 methods=[OBJECTIVE+":45–88,125–308,337–402", SCORING+":110–158,175–262",
                          "lib/uoc2/state/entities/objective.pyc:175–214",
                          "lib/uoc2/state/entities/objective_models.pyc:162–182",
                          "lib/uoc2/state/entities_view/objective.pyc:33–70",
                          "lib/uoc2/state/game/game.pyc:227–239,824–826",
                          "lib/uoc2/state/campaign/campaign.pyc:914–920,2048–2056",
                          "lib/uoc2/state/proxy/gamelike_proxy.pyc:216–232"])
    events = _rows(env, data, stats)
    records = []
    for scale, enhanced in product(SCALES, (False, True)):
        result, summary = _profile(env, data, events, scale, enhanced)
        stats["profiles"][f"{scale}-"+("enhanced" if enhanced else "base")] = summary
        records.extend(result)
    records.sort(key=lambda r: (r["key"], r["control"], r["state"], r["scale"], r["enhanced"]))
    stats.update(records=len(records), keys=len({r["key"] for r in records}),
                 by_control=dict(sorted(Counter(r["control"] for r in records).items())))
    return records, stats
