"""E1-3 直接绘制面板。记录同一条原生调用在四套字典与字体下的占位。"""
from functools import lru_cache
from math import ceil

from p3_shared import require
from p2_panel_replay import PRIMARY, BONUS, DESCRIPTION, DEADLINE, SCORE, VALUE, Presenter


def field(text, used, available, **parts):
    # 宽度为负代表同行其它项已经占满。保留符号，便于按整行复核。
    return dict(text=text, used=used, limit=available, **parts)


class Runs:
    def __init__(self, env, data, scale, profile):
        self.profile, self.scale = profile, scale
        self.presenter = p = Presenter(env, data, scale, profile == "enhanced")
        self.row, self.rail = p.row_width, p.rail
        self.min_gap = p.rail
        self.max_number = 0
        self.icons = data.icons
        self.token_max = max(w for k, w in data.icons.items() if k.startswith("obj_token_"))
        self.view = lru_cache(None)(self._view)
        self.width = lru_cache(None)(lambda control, text, strike=False:
                                     env.pxwidth(control, scale, profile, text, strike))

        @lru_cache(None)
        def translate(key, *args):
            result = env.tr(key, profile, *args)
            require(result and not result.startswith("ERR:") and "\n" not in result and "\r" not in result,
                    f"{profile} 的面板单行查词条件改变 {key} {args!r}")
            return result

        # 同一回放对象的原生函数通过 self.lookup 查当前调用的字典。
        self.tr = p.lookup = translate

    def _view(self, event, count=None):
        obj = event.view()
        if count is not None:
            obj.model._count = count
        result = self.presenter.trace(obj, event.turn)
        require(result.score_name.count("NAME") == 1, "计分名称不再是单个占位")
        due = event.deadline and event.turn < event.deadline and event.status == "未完成"
        if due:
            text = self.tr("id_sheet_turn", event.deadline)
            require(result.suffix == text and result.due == (text if event.primary else ""),
                    "右期限或随名期限的条件改变")
        # token 实字取决于战役进度。按 26 张真实图的外框上界检查，未假定一定选择 B。
        icon = max(self.token_max if k == "obj_token_B" else self.icons[k] for k in result.images)
        result.icon = ceil(icon*self.scale/200)
        result.number = self.width(PRIMARY, result.award) if result.award else 0
        edge = max(result.icon, self.presenter.number_x + result.number if result.number else 0,
                   0 if event.primary else self.presenter.rect)
        self.min_gap = min(self.min_gap, self.rail-edge)
        self.max_number = max(self.max_number, result.number)
        require(edge <= self.rail, "图标或威望数字进入名称区，不能继续按原净宽计算")
        return result

    def objective(self, key, event):
        x = self.view(event)
        strike = event.status != "未完成"
        name = self.tr(key) if key.startswith("id_") else key
        cid = PRIMARY if event.primary else BONUS
        used = self.width(cid, name, strike)
        deadline = self.width(DEADLINE, x.due) if x.due else 0
        # 图、数字、底板重叠于同一固定栏里，均不再从净宽扣第二次。
        tab = field(name, used, self.row-self.rail-deadline, rail=self.rail,
                    icon_px=x.icon, award=x.award, award_px=x.number, side=x.due, side_px=deadline)
        # 计分名称的 Keep … Alive 和 Destroy … 属于原生名称串，一次性测量。
        title = x.score_name.replace("NAME", name)
        title_px = self.width(SCORE, title, strike)
        suffix = self.width(VALUE, x.suffix) if x.suffix else 0
        value = self.width(VALUE, x.value)
        score = field(title, title_px, self.row-suffix-value, side=x.suffix,
                      side_px=suffix, value=x.value, value_px=value)
        return tab, score

    def description(self, event, count):
        x = self.view(event) if count is None else self.view(event, count)
        key, args = x.desc
        text = self.tr(key, *args)
        occupied = self.width(DESCRIPTION, text, event.status != "未完成")
        return key, args, field(text, occupied, self.row-self.rail, rail=self.rail)

    def summary(self):
        p = self.presenter
        return dict(row=self.row, rail=self.rail, icon_gap_min=self.min_gap, award_x=p.number_x,
                    award_max_px=self.max_number, bonus_rect=p.rect, native_traces=self.view.cache_info().misses)

    def close(self):
        self.view.cache_clear()
        self.tr.cache_clear()
        self.width.cache_clear()


def inverse(metrics):
    """反查 id_sheet_turn 本身。名称已经含程序前后缀，分值已在名称净宽内扣过。"""
    sides = {}
    for profile, m in metrics.items():
        side_px = m["side_px"]
        require(m["side"] and side_px, "没有实际期限")
        sides[profile] = field(m["side"], side_px, m["limit"] + side_px - m["used"],
                               name=m["text"], name_px=m["used"], rail=m.get("rail", 0),
                               value=m.get("value", ""), value_px=m.get("value_px", 0))
    return sides
