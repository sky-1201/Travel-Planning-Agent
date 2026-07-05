"""引擎测试 fixtures。"""

from datetime import date

import pytest

from app.engine.models import PlanningRequest, Preferences, Travelers
from tests.unit.engine.helpers import make_attraction


@pytest.fixture
def sample_attractions():
    return [
        make_attraction("a1", "鼓浪屿", duration=180, ticket=3500, pref=8.0),
        make_attraction("a2", "南普陀", duration=120, ticket=0, pref=6.0),
        make_attraction("a3", "厦大", duration=120, ticket=0, pref=7.0),
        make_attraction("a4", "植物园", duration=120, ticket=3000, pref=5.0),
        make_attraction("a5", "科技馆", duration=180, ticket=4000, indoor="indoor", pref=6.0),
    ]


@pytest.fixture
def sample_distance_matrix():
    ids = ["a1", "a2", "a3", "a4", "a5"]
    return {a: {b: (30 if a != b else 0) for b in ids} for a in ids}


@pytest.fixture
def basic_request(sample_attractions, sample_distance_matrix):
    """3 天 5 景点，预算充足，must_see=a1。应有解。"""
    return PlanningRequest(
        destination="厦门",
        start_date=date(2026, 8, 1),
        end_date=date(2026, 8, 3),
        travelers=Travelers(adults=2),
        budget_cents=20000,
        preferences=Preferences(must_see=["a1"], style=["人文"]),
        candidate_attractions=sample_attractions,
        distance_matrix=sample_distance_matrix,
    )
