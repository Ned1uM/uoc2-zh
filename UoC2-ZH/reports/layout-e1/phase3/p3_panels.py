"""E1-3 目标与计分十个控件。所有版本在同一视角、目标、回合和状态下对照。"""
from collections import Counter, defaultdict
from itertools import product

from p3_shared import PROFILES, SCALES, require
from p2_panel_replay import (PRIMARY, BONUS, DESCRIPTION, DEADLINE, SCORE, VALUE, RESULT, TOTAL,
                             CAMPAIGN, OBJECTIVE, SCORING, DEPS, inputs)
from p2_panels import _rows, _phase, RESULT_KEYS
from p3_panel_runs import Runs, field, inverse

GROUP = "sheet:objective#bonus_font"
NAME_NOTE = "名称净宽只扣一次图标与威望共用栏。主要目标有右期限时再扣期限。"
SCORE_NOTE = "名称含程序前后缀。净宽扣同行期限或括号内分数，再扣右侧得分/满分。"
DUE_NOTE = "反查同一行的期限。已扣名称和其他同行字段，与名称共享同一处余量。"
DESC_NOTE = "说明独占第二行。按原模型传入期限、坚守回合或阈值和当前计数。"


class Samples:
    """等价输入按出现次数计。每个代表都是一组完整的同条件四版，禁止逐列取最小拼成新行。"""
    def __init__(self, scale):
        self.scale = scale
        self.groups = {}
        self.checked = Counter()
        self.occurrences = 0
        self.ranges = {}

    def add(self, key, cid, state, metrics, origin, *, note, evidence=None, **extra):
        require(tuple(metrics) == PROFILES, "不同版本未对齐")
        if not evidence:
            evidence = origin["evidence"]
        group = key, cid, state, evidence
        if group not in self.groups:
            self.groups[group] = [dict(), 0, 0]
        bucket = self.groups[group]
        n = origin.get("duplicates", 1)
        self.checked[cid] += 1
        self.occurrences += n
        bucket[1] += n
        bucket[2] += 1
        gaps = tuple(m["limit"]-m["used"] for m in metrics.values())
        # 既保留每套文本最紧的一次，也保留同条件下不同的越界组合。
        # 例如原版越界而精校正常，或增强后新增的越界，不能被另一场次覆盖。
        official, base = gaps[1:3]
        # 官方简中和精校都越界时，还要保留超出量变大、相等、变小三种关系。
        order = (base > official) - (base < official) if max(base, official) < 0 else 0
        pattern = tuple(x < 0 for x in gaps), order
        criteria = [(i, gap) for i, gap in enumerate(gaps)]
        criteria.append((pattern, min(gaps)))
        choices = bucket[0]
        sample = None
        for test, gap in criteria:
            if test in choices and choices[test][0] <= gap:
                continue
            if sample is None:
                sample = dict(origin, key=key, control=cid, state=state, scale=self.scale,
                              evidence=evidence, metrics=metrics, detail=note, **extra)
            choices[test] = gap, sample
        # 记录未经聚合的简中净宽边界，供和 E1-2 输入逐组交叉校验。
        if cid in (DEADLINE, VALUE):
            return
        for profile in ("base", "enhanced"):
            target = key, cid, profile
            available = metrics[profile]["limit"]
            if target not in self.ranges:
                self.ranges[target] = [available, available]
            bounds = self.ranges[target]
            if available < bounds[0]:
                bounds[0] = available
            if available > bounds[1]:
                bounds[1] = available

    def final(self):
        records = []
        for group, (choices, n, checks) in sorted(self.groups.items()):
            kept = {}
            for criterion, (_, row) in choices.items():
                markers = kept.setdefault(id(row), (row, []))[1]
                if type(criterion) is int:
                    markers.append(PROFILES[criterion])
            for row, markers in kept.values():
                row.update(worst_for=markers, group_occurrences=n, group_checks=checks,
                           group_witnesses=len(kept))
                records.append(row)
        return records


def _origin(example, event):
    return dict(source=example.source, scene=example.scene, rank=example.rank,
                faction=example.faction, level=example.level, turn=event.turn, deadline=event.deadline,
                strike=event.status != "未完成", model=event.kind, duplicates=example.count,
                evidence="replay" if event.status == "未完成" else "model")


def _counts(event):
    """计数只影响额外说明。达到失败阈值与达到俘虏目标的判定方向相反。"""
    yield "", None
    if event.num <= 0:
        return
    goal = event.kind == "prisoners"
    if event.status == "未完成" or (event.status == "失败" if goal else event.status == "完成"):
        if event.num > 1:
            yield "·阈值前一项", event.num-1
    else:
        yield "·超过阈值一项", event.num+1


def _objectives(out, events, runs, literals):
    for (key, event), example in events.items():
        origin = _origin(example, event)
        role = "主要" if event.primary else "额外"
        phase = _phase(event)
        tab, score = {}, {}
        for profile, p in runs.items():
            tab[profile], score[profile] = p.objective(key, event)
        if key in literals:
            # 一处无本地化 ID 的原始名称仍参与同排占位以及下方词典说明的判断。
            item = literals[key]
            item["samples"] += example.count
            for field, measurements in (("score_min", score), ("objective_min", tab)):
                for profile, metric in measurements.items():
                    gaps = item[field]
                    gap = metric["limit"] - metric["used"]
                    gaps[profile] = min(gap, gaps.get(profile, gap))
        else:
            out.add(key, PRIMARY if event.primary else BONUS,
                    phase if event.primary else event.status, tab, origin, note=NAME_NOTE,
                    reward="primary" if event.primary else event.reward)
            out.add(key, SCORE, role+"·"+phase, score, origin, note=SCORE_NOTE)
        if phase == "未完成·期限前":
            if event.primary:
                out.add("id_sheet_turn", DEADLINE, phase, inverse(tab), origin,
                        note=DUE_NOTE, objective_key=key, shared_with=PRIMARY)
            out.add("id_sheet_turn", VALUE, role+"·"+phase, inverse(score), origin,
                    note=DUE_NOTE, objective_key=key, shared_with=SCORE)
        if event.primary:
            continue
        for suffix, count in _counts(event):
            labels, text = set(), {}
            for profile, p in runs.items():
                k, args, text[profile] = p.description(event, count)
                labels.add((k, args))
            require(len(labels)==1, "说明分支或实参随语言变化")
            (k, args), = labels
            out.add(k, DESCRIPTION, event.status+suffix, text, origin,
                    evidence="model" if suffix else origin["evidence"], note=DESC_NOTE,
                    objective_key=key, args=list(args))


def _labels(out, events, runs):
    bonus = next(e for _, e in events if not e.primary).view()
    labels = {}
    for profile, p in runs.items():
        for n in (7, 8):
            presenter = p.presenter
            presenter.render(presenter.objective, bonus, 1, count=n)
            visible = ("id_sheet_bonus_objectives", ()) in presenter.canvas.calls
            require(visible == (n == 7), "额外目标分组标题条件变化")
        caption = p.tr("id_sheet_bonus_objectives")
        labels[profile] = field(caption, p.width(GROUP, caption), p.row)
    out.add("id_sheet_bonus_objectives", GROUP, "有额外目标且不足八项", labels,
            dict(source=OBJECTIVE+":202–207,311–331"), evidence="replay",
            note="原生绘制以七、八项核对分界。分组标题独占一行。")
    for cid, line in ((PRIMARY, "181"), (BONUS, "339")):
        fallback = {}
        for profile, p in runs.items():
            text = p.tr("id_sheet_not_defined")
            fallback[profile] = field(text, p.width(cid, text), p.row-p.rail, rail=p.rail)
        out.add("id_sheet_not_defined", cid, "空名回退·无右期限", fallback,
                dict(source=OBJECTIVE+":"+line), evidence="model", template_only=True,
                note="本批没有空名目标。仅检查程序回退字串，不代表观察到该分支。")


def _totals(out, runs, totals, cases):
    # 倍率来自第二阶段对四档难度和实际战役段等级的枚举。这里只复用输入，重新测所有旁项。
    for rate, scenarios in totals.items():
        for number in cases["id_sheet_total"]:
            metrics = {}
            for profile, p in runs.items():
                a = p.presenter
                result = a.render(a.score, None, 1, campaign=True, points=number, multiplier=rate)[-1]
                title, *extra = result.texts
                require(title == p.tr("id_sheet_total", number) and result.gaps == ([4] if rate else []),
                        "总分倍率布局变化")
                side = extra[0] if extra else ""
                side_px = p.width(SCORE, side) if side else 0
                gap = sum(result.gaps)
                metrics[profile] = field(title, p.width(TOTAL, title), p.row-gap-side_px,
                                         side=side, side_px=side_px, gap=gap)
            out.add("id_sheet_total", TOTAL, (f"倍率 +{rate}%" if rate else "无倍率")
                    +("·分值样例" if number else "·零分"), metrics, dict(source=SCORING+":232–247"),
                    evidence="model" if number else "replay", args=[number], level_tracks=scenarios,
                    note="总数在模板内，另扣程序绘制的倍率和固定 4 个物理像素间隔。")
    for number in cases["id_sheet_campaign_total"]:
        metrics = {}
        for profile, p in runs.items():
            a = p.presenter
            text, = a.render(a.score, None, 1, campaign=True, points=number)[-2].texts
            require(text == p.tr("id_sheet_campaign_total", number), "战役分值分支变化")
            metrics[profile] = field(text, p.width(CAMPAIGN, text), p.row)
        out.add("id_sheet_campaign_total", CAMPAIGN, "战役累计分值样例", metrics,
                dict(source=SCORING+":218–228"), evidence="model", args=[number],
                note="累计分值包含在模板内，战役模式独占一行。")


def _results(out, runs):
    for n, sign in product((0, 1, 99, 9999), (1, -1)):
        values = [dict() for _ in RESULT_KEYS]
        for profile, p in runs.items():
            a = p.presenter
            rows = a.render(a.score, None, 1, points=sign*n)
            for i, category in enumerate(RESULT_KEYS):
                if (i < 2) != (sign == 1):
                    continue
                label, value = rows[2*i:2*i+2]
                name, = label.texts
                right, = value.texts
                require(name == p.tr("id_sheet_result_"+category) and value.justify == "right",
                        "计分统计名称或右侧栏变化")
                occupied = p.width(VALUE, right)
                values[i][profile] = field(name, p.width(RESULT, name), p.row-occupied,
                                            value=right, value_px=occupied)
        for category, metrics in zip(RESULT_KEYS, values, strict=True):
            if metrics:
                out.add("id_sheet_result_"+category, RESULT, "分类分值边界" if n else "初始零分",
                        metrics, dict(source=SCORING+":175–200"), evidence="model" if n else "replay",
                        points=sign*n, note="初始零值为横线。非零样本只验证位数边界，不是上限。")


def _inputs(env):
    """锁定第二阶段的输入范围及简中净宽端点，绝不用其最窄宽度替代同场景计算。"""
    rows = [r for r in env.layouts if r["group"] == "panels"]
    ranges = {s: {} for s in SCALES}
    rates, pairs = {}, set()
    for r in rows:
        key, control = r["key"], r["control"]
        pairs.add((key, control))
        if control == TOTAL:
            rate = int(r["side"][1:-1]) if r["side"] else 0
            rates[rate] = r["scenarios"]
        if r["width"] is None:
            require(key == "id_sheet_turn", "本轮需补充核实未知净宽")
            continue
        index = key, control, "enhanced" if r["enhanced"] else "base"
        bound = ranges[r["scale"]].setdefault(index, [r["width"], r["width"]])
        bound[0] = min(bound[0], r["width"])
        bound[1] = max(bound[1], r.get("width_max", r["width"]))
    cases = {k: sorted({r["args"][0] for r in env.cases if r["key"] == k and r["args"]
                        and r["evidence"] != "probe"}) for k in ("id_sheet_total", "id_sheet_campaign_total")}
    require(len(rows)==65124 and len(rates)==9 and all(cases.values()), "第二阶段输入范围变化")
    return ranges, pairs, dict(sorted(rates.items())), cases


def collect(env):
    data = inputs(env)
    expected, pairs, rates, totals = _inputs(env)
    stats = dict(research_dependencies=list(DEPS), profiles={}, conditional_inputs={},
                 methods=["phase2/p2_panels.py · _rows/_events", "phase2/p2_panel_replay.py · Presenter",
                          OBJECTIVE+":125–331,337–402", SCORING+":110–158,175–262",
                          "lib/uoc2/state/entities/objective_models.pyc:185–216,422–429,472–492",
                          "lib/tools/draw.pyc:291–309,312–370", "lib/engine/gl/scratch.pyc:219–230"],
                 semantics=[
                     "四套同场景同条件测量。可用宽减实际字串进宽为余量，未附加人工留白。",
                     "呈现逻辑及算分使用第二阶段原生命令与状态代表点。只涵盖常规回合，未重放游戏进度。",
                     "完成、失败、阈值邻域与非零分值样例为条件模型。计数时按原生说明模板取值，未穷举对局。",
                     "token 图的实选字母未知，按 A–Z 图中最宽外框验证。图标与威望都在同一固定左栏内。",
                     "期限行反向引用同排名，不可将二者作为两次独立碰撞。余量是字串进宽指标，未判断像素遮挡。",
                     "保留各版本最紧样本、越界组合与同时超宽时的增减关系。各组次数在组内代表行重复给出。",
                     "同语种的基础、增强净宽端点与第二阶段逐键逐控件对照，英文和官方简中独立取相邻串。"])
    events = _rows(env, data, stats["conditional_inputs"])
    rows, checks = [], Counter()
    count = groups = 0
    for scale in SCALES:
        out = Samples(scale)
        runs = {v: Runs(env, data, scale, v) for v in PROFILES}
        literals = {k: dict(source=ref, samples=0, score_min={}, objective_min={})
                    for k,ref in stats["conditional_inputs"]["literals"].items()}
        try:
            _objectives(out, events, runs, literals)
            _labels(out, events, runs)
            _results(out, runs)
            _totals(out, runs, rates, totals)
            require(out.ranges == expected[scale], f"{scale}% 同口径简中净宽端点与第二阶段不一致")
            kept = out.final()
            require({(r["key"],r["control"]) for r in kept} == pairs, "位置覆盖与第二阶段不一致")
            stats["profiles"][str(scale)] = dict(versions={k: v.summary() for k,v in runs.items()},
                                                  witnesses=len(kept), ranges_checked=len(out.ranges),
                                                  literals=literals)
            checks.update(out.checked)
            groups += len(out.groups)
            count += out.occurrences
            rows.extend(kept)
        finally:
            for p in runs.values():
                p.close()
    stats.update(keys=len({k for k,_ in pairs}), controls=len({c for _,c in pairs}),
                 pairs=len(pairs), records=len(rows), groups=groups, equivalent_occurrences=count,
                 checks_before_grouping=checks.total(), profile_checks=checks.total()*len(PROFILES),
                 checks_by_control=dict(sorted(checks.items())),
                 records_by_control=dict(sorted(Counter(r["control"] for r in rows).items())))
    return rows, stats
