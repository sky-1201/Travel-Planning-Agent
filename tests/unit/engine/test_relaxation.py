"""放松策略测试。"""

from datetime import date

from app.engine.models import PlanningConstraints, PlanningRequest, Preferences, Travelers
from app.engine.relaxation import (
    auto_relax,
    relax_budget,
    relax_max_duration,
    relax_max_per_day,
)


def _request(budget: int = 10000, max_per_day: int = 4, max_dur: int = 480) -> PlanningRequest:
    return PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 1),
        travelers=Travelers(adults=1),
        budget_cents=budget,
        preferences=Preferences(),
        candidate_attractions=[],
        distance_matrix={},
        constraints=PlanningConstraints(
            max_attractions_per_day=max_per_day,
            max_daily_duration_min=max_dur,
        ),
    )


def test_relax_budget():
    r = _request(budget=10000)
    relaxed = relax_budget(r)
    assert relaxed.budget_cents == 11000
    assert r.budget_cents == 10000  # 原始不变（model_copy 不可变副本）


def test_relax_max_per_day():
    r = _request(max_per_day=4)
    relaxed = relax_max_per_day(r)
    assert relaxed.constraints.max_attractions_per_day == 5


def test_relax_max_duration():
    r = _request(max_dur=480)
    relaxed = relax_max_duration(r)
    assert relaxed.constraints.max_daily_duration_min == 576  # 480 * 1.2


def test_auto_relax_step2():
    r = _request(budget=10000, max_per_day=4)
    relaxed = auto_relax(r, step=2)
    assert relaxed.budget_cents == 11000  # relax_budget 已应用
    assert relaxed.constraints.max_attractions_per_day == 5  # relax_max_per_day 已应用


def test_auto_relax_step0_no_change():
    r = _request(budget=10000)
    relaxed = auto_relax(r, step=0)
    assert relaxed.budget_cents == 10000
