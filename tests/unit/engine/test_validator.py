"""校验器测试：各硬约束的违规检测。"""

from datetime import date, time

from app.engine.models import (
    DayPlan,
    Itinerary,
    PlanningRequest,
    Preferences,
    Segment,
    Travelers,
)
from app.engine.validator import validate
from tests.unit.engine.helpers import make_attraction


def _request(attractions, must_see=None, budget=20000, unavailable=None):
    return PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 1),
        travelers=Travelers(adults=2),
        budget_cents=budget,
        preferences=Preferences(must_see=must_see or []),
        candidate_attractions=attractions,
        distance_matrix={},
        unavailable_attractions=unavailable or [],
    )


def _seg(st: str, et: str, aid: str) -> Segment:
    return Segment(
        start_time=time(int(st[:2]), int(st[3:])),
        end_time=time(int(et[:2]), int(et[3:])),
        type="attraction",
        attraction_id=aid,
    )


def test_valid_itinerary():
    a = make_attraction("a1", "鼓浪屿", duration=120, ticket=3000)
    req = _request([a], must_see=["a1"])
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[_seg("09:00", "11:00", "a1")])],
        total_cost_cents=6000,
    )
    result = validate(itin, req)
    assert result.is_valid, [i.message for i in result.issues]


def test_overlap_detected():
    req = _request([make_attraction("a1", "A"), make_attraction("a2", "B")])
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[
            _seg("09:00", "11:00", "a1"),
            _seg("10:00", "12:00", "a2"),  # 与 a1 重叠
        ])]
    )
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H2_no_overlap" for i in result.issues)


def test_closed_detected():
    a = make_attraction("a1", "A", special_closed_dates=[date(2026, 8, 1)])
    req = _request([a])
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[_seg("09:00", "11:00", "a1")])]
    )
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H4_closed" for i in result.issues)


def test_budget_exceeded():
    a = make_attraction("a1", "A", ticket=10000)
    req = _request([a], budget=100)  # 花费 20000 超预算 100
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[_seg("09:00", "11:00", "a1")])],
        total_cost_cents=20000,
    )
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H10_budget" for i in result.issues)


def test_must_see_missing():
    a = make_attraction("a1", "A")
    req = _request([a], must_see=["a1"])
    itin = Itinerary(days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[])])
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H13_must_see" for i in result.issues)


def test_meal_window_violation():
    """H9：景点覆盖用餐时段。"""
    a = make_attraction("a1", "A", open="12:00", close="13:00")
    req = _request([a])
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[_seg("12:00", "13:00", "a1")])]
    )
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H9_meal" for i in result.issues)


def test_unavailable_detected():
    a = make_attraction("a1", "A")
    req = _request([a], unavailable=["a1"])
    itin = Itinerary(
        days=[DayPlan(day_index=1, date=date(2026, 8, 1), segments=[_seg("09:00", "11:00", "a1")])]
    )
    result = validate(itin, req)
    assert not result.is_valid
    assert any(i.constraint == "H11_unavailable" for i in result.issues)
