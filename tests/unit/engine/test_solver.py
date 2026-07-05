"""求解器测试：基础可行 / 闭馆冲突 / 预算紧张 / 不可用景点。"""

from datetime import date

import pytest

from app.engine import Itinerary, NoSolution, PlanningEngine, PlanningRequest, Preferences, Travelers
from tests.unit.engine.helpers import make_attraction


def _scheduled_ids(itin: Itinerary) -> list[str]:
    return [
        s.attraction_id
        for d in itin.days
        for s in d.segments
        if s.type == "attraction"
    ]


def test_basic_plan(basic_request):
    """基础可行：3 天 5 景点应有解。"""
    result = PlanningEngine().plan(basic_request)
    assert isinstance(result, Itinerary)
    assert len(result.days) == 3
    assert "a1" in _scheduled_ids(result)  # must_see 必安排


def test_must_see_scheduled(basic_request):
    """H13：must_see 景点必须安排。"""
    result = PlanningEngine().plan(basic_request)
    assert isinstance(result, Itinerary)
    for ms in basic_request.preferences.must_see:
        assert ms in _scheduled_ids(result)


def test_budget_too_low(sample_attractions, sample_distance_matrix):
    """预算紧张：预算不够 must_see 门票 → 无解。"""
    request = PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 3),
        travelers=Travelers(adults=2),
        budget_cents=100,  # a1 门票 3500*2=7000 远超
        preferences=Preferences(must_see=["a1"]),
        candidate_attractions=sample_attractions,
        distance_matrix=sample_distance_matrix,
    )
    result = PlanningEngine().plan(request)
    assert isinstance(result, NoSolution)


def test_unavailable_conflicts_must_see(basic_request):
    """H11 vs H13：不可用 + 必去 → 矛盾，无解。"""
    basic_request.unavailable_attractions = ["a1"]  # a1 既不可用又是 must_see
    result = PlanningEngine().plan(basic_request)
    assert isinstance(result, NoSolution)


def test_unavailable_not_scheduled(sample_attractions, sample_distance_matrix):
    """H11：不可用景点（非 must_see）不被安排。"""
    request = PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 3),
        travelers=Travelers(adults=2),
        budget_cents=20000,
        preferences=Preferences(must_see=["a2"]),
        candidate_attractions=sample_attractions,
        distance_matrix=sample_distance_matrix,
        unavailable_attractions=["a1"],
    )
    result = PlanningEngine().plan(request)
    assert isinstance(result, Itinerary)
    scheduled = _scheduled_ids(result)
    assert "a1" not in scheduled
    assert "a2" in scheduled


def test_closed_day_no_solution():
    """H4：must_see 景点当天闭馆 → 无解。"""
    a1 = make_attraction(
        "a1", "鼓浪屿", duration=180, ticket=3500, pref=8.0,
        special_closed_dates=[date(2026, 8, 1)],
    )
    request = PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 1),  # 仅 1 天，且 a1 当天闭馆
        travelers=Travelers(adults=2),
        budget_cents=20000,
        preferences=Preferences(must_see=["a1"]),
        candidate_attractions=[a1],
        distance_matrix={"a1": {"a1": 0}},
    )
    result = PlanningEngine().plan(request)
    assert isinstance(result, NoSolution)


def test_reschedule_not_implemented(basic_request):
    """reschedule 留给 M4。"""
    with pytest.raises(NotImplementedError):
        PlanningEngine().reschedule(Itinerary(days=[]), None)
