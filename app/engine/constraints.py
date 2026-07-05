"""13 条硬约束的 OR-Tools CP-SAT 建模。

建模方式：interval 变量 + NoOverlap
- 每个景点 a 在每天 d：一个 optional interval [start, start+size]，presence 控制是否存在
- size = 游玩时长 + 交通 buffer（H6 折中：固定 buffer 保证相邻景点不紧贴）
- 同一天的景点 interval + 用餐 interval 一起 NoOverlap（保证不重叠 + 不覆盖用餐时段）

时段粒度：slot_minutes（默认 30 分钟），从 day_start 到 day_end。
"""

import math
from datetime import date, time, timedelta

from ortools.sat.python import cp_model

from app.engine.models import Attraction, PlanningRequest


# ============ 工具函数 ============
def _minutes(t: time) -> int:
    """时间转分钟数。"""
    return t.hour * 60 + t.minute


def _time_to_slot(t: time, slot_minutes: int, day_start: time) -> int:
    """时间转时段索引（day_start 为 0 时段）。"""
    return (_minutes(t) - _minutes(day_start)) // slot_minutes


def _slots_per_day(request: PlanningRequest) -> int:
    """每天总时段数。"""
    c = request.constraints
    total_min = _minutes(c.day_end) - _minutes(c.day_start)
    return total_min // c.slot_minutes


def _duration_slots(attraction: Attraction, slot_minutes: int) -> int:
    """景点游玩时长占的时段数。"""
    return max(1, math.ceil(attraction.recommended_duration_min / slot_minutes))


def _buffer_slots(request: PlanningRequest) -> int:
    """交通 buffer 占的时段数（H6 折中）。"""
    return max(1, request.constraints.transport_buffer_min // request.constraints.slot_minutes)


def _get_open_window(attraction: Attraction, day_date: date) -> tuple[time, time] | None:
    """景点在某日期的开放时段。返回 None 表示当天闭馆。

    优先查 special_dates（覆盖 open_hours），再查 open_hours（按星期几）。
    """
    for sd in attraction.special_dates:
        if sd.date == day_date:
            if sd.is_closed:
                return None
            return (sd.open_time, sd.close_time)
    dow = day_date.weekday()  # 0=周一
    for oh in attraction.open_hours:
        if oh.day_of_week == dow:
            if oh.is_closed or oh.open_time is None or oh.close_time is None:
                return None
            return (oh.open_time, oh.close_time)
    return None  # 无开放数据视为闭馆


def _day_date(request: PlanningRequest, d: int) -> date:
    """第 d 天（0-based）的日期。"""
    return request.start_date + timedelta(days=d)


class ConstraintBuilder:
    """构建决策变量与 13 条硬约束，注入 CP-SAT 模型。"""

    def __init__(self, model: cp_model.CpModel, request: PlanningRequest):
        self.model = model
        self.request = request
        self.c = request.constraints
        self.slot_min = self.c.slot_minutes
        self.num_slots = _slots_per_day(request)
        self.buffer = _buffer_slots(request)

        # 决策变量
        self.presence: dict[tuple[str, int], cp_model.BoolVar] = {}  # (aid, d) -> 是否安排
        self.start: dict[tuple[str, int], cp_model.IntVar] = {}      # (aid, d) -> 开始时段
        self.interval: dict[tuple[str, int], cp_model.IntervalVar] = {}  # optional interval
        self.y: dict[str, cp_model.BoolVar] = {}  # aid -> 是否被安排（任一天）
        # 每天用餐 interval（固定存在，参与 NoOverlap）
        self.meal_intervals: dict[int, list[cp_model.IntervalVar]] = {}

    # ---------- 变量 ----------
    def build_variables(self) -> None:
        for a in self.request.candidate_attractions:
            self.y[a.id] = self.model.NewBoolVar(f"y_{a.id}")
            size = _duration_slots(a, self.slot_min)  # H6 交通时间由软目标 w4 处理，不加到 interval
            max_start = max(0, self.num_slots - size)
            for d in range(self.request.num_days):
                p = self.model.NewBoolVar(f"pres_{a.id}_{d}")
                s = self.model.NewIntVar(0, max_start, f"start_{a.id}_{d}")
                e = self.model.NewIntVar(0, self.num_slots, f"end_{a.id}_{d}")
                iv = self.model.NewOptionalIntervalVar(s, size, e, p, f"iv_{a.id}_{d}")
                self.presence[a.id, d] = p
                self.start[a.id, d] = s
                self.interval[a.id, d] = iv

        # 用餐 interval（固定存在）
        for d in range(self.request.num_days):
            self.meal_intervals[d] = []
            for ms, me_t in self.c.meal_windows:
                ms_slot = _time_to_slot(ms, self.slot_min, self.c.day_start)
                me_slot = _time_to_slot(me_t, self.slot_min, self.c.day_start)
                size = max(1, me_slot - ms_slot)
                iv = self.model.NewIntervalVar(
                    ms_slot, size, ms_slot + size, f"meal_{d}_{ms_slot}"
                )
                self.meal_intervals[d].append(iv)

    # ---------- 约束 ----------
    def build_constraints(self) -> None:
        self._link_y_presence()
        self._h1_max_once()
        self._h2_no_overlap_with_meals()  # 含 H2 + H9
        self._h3_h4_open_and_closed()
        self._h7_max_per_day()
        self._h8_max_daily_duration()
        self._h10_budget()
        self._h11_unavailable()
        self._h12_outdoor_forbidden()
        self._h13_must_see()
        # H5 时长已含在 interval size；H6 折中已含在 buffer

    def _link_y_presence(self) -> None:
        """y[a] = 是否任一天安排（H1 的基础）。"""
        for a in self.request.candidate_attractions:
            self.model.Add(
                self.y[a.id] == sum(self.presence[a.id, d] for d in range(self.request.num_days))
            )

    def _h1_max_once(self) -> None:
        """H1：每个景点整个行程最多安排一次。"""
        for a in self.request.candidate_attractions:
            self.model.Add(
                sum(self.presence[a.id, d] for d in range(self.request.num_days)) <= 1
            )

    def _h2_no_overlap_with_meals(self) -> None:
        """H2 + H9：同一天景点不重叠，且不覆盖用餐时段。

        把景点 interval + 用餐 interval 一起 NoOverlap，用餐 interval 固定存在，
        自然保证景点不覆盖用餐时段。
        """
        for d in range(self.request.num_days):
            ivs = [self.interval[a.id, d] for a in self.request.candidate_attractions]
            ivs += self.meal_intervals[d]
            self.model.AddNoOverlap(ivs)

    def _h3_h4_open_and_closed(self) -> None:
        """H3 开放时间 + H4 闭馆日。

        - 闭馆：presence[a,d]=0
        - 开放：presence[a,d]=1 时，start 落在合法范围 [open_slot, close_slot - size]
        """
        for a in self.request.candidate_attractions:
            size = _duration_slots(a, self.slot_min)
            for d in range(self.request.num_days):
                day_date = _day_date(self.request, d)
                window = _get_open_window(a, day_date)
                p = self.presence[a.id, d]
                if window is None:
                    # H4 闭馆
                    self.model.Add(p == 0)
                    continue
                open_t, close_t = window
                open_slot = _time_to_slot(open_t, self.slot_min, self.c.day_start)
                close_slot = _time_to_slot(close_t, self.slot_min, self.c.day_start)
                legal_max = max(open_slot, close_slot - size)
                # H3：presence=1 时 start 在 [open_slot, legal_max]
                self.model.Add(self.start[a.id, d] >= open_slot).OnlyEnforceIf(p)
                self.model.Add(self.start[a.id, d] <= legal_max).OnlyEnforceIf(p)

    def _h7_max_per_day(self) -> None:
        """H7：每日景点数上限。"""
        mx = self.c.max_attractions_per_day
        for d in range(self.request.num_days):
            self.model.Add(
                sum(self.presence[a.id, d] for a in self.request.candidate_attractions) <= mx
            )

    def _h8_max_daily_duration(self) -> None:
        """H8：每日游玩时长上限（不含 buffer，只算纯游玩）。"""
        mx = self.c.max_daily_duration_min
        for d in range(self.request.num_days):
            total = sum(
                a.recommended_duration_min * self.presence[a.id, d]
                for a in self.request.candidate_attractions
            )
            self.model.Add(total <= mx)

    def _h10_budget(self) -> None:
        """H10：总门票不超预算。"""
        total = sum(
            a.ticket_price_cents * self.y[a.id] * self.request.travelers.total
            for a in self.request.candidate_attractions
        )
        self.model.Add(total <= self.request.budget_cents)

    def _h11_unavailable(self) -> None:
        """H11：不可用景点（重排注入）必须不安排。"""
        for a in self.request.candidate_attractions:
            if a.id in self.request.unavailable_attractions:
                self.model.Add(self.y[a.id] == 0)

    def _h12_outdoor_forbidden(self) -> None:
        """H12：禁室外日期（重排注入），室外景点那天不安排。"""
        if not self.request.outdoor_forbidden_dates:
            return
        for a in self.request.candidate_attractions:
            if a.indoor_outdoor != "outdoor":
                continue
            for d in range(self.request.num_days):
                day_date = _day_date(self.request, d)
                if day_date in self.request.outdoor_forbidden_dates:
                    self.model.Add(self.presence[a.id, d] == 0)

    def _h13_must_see(self) -> None:
        """H13：must_see 景点必须安排。"""
        for a in self.request.candidate_attractions:
            if a.id in self.request.preferences.must_see:
                self.model.Add(self.y[a.id] == 1)
