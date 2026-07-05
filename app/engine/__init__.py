"""约束求解引擎（护城河1）。

纯函数式：plan(request) -> Itinerary | NoSolution。
不依赖 LLM/DB/API，可独立单测。
"""

from app.engine.models import (
    Attraction,
    ChangeEvent,
    DayPlan,
    Itinerary,
    NoSolution,
    OpenHour,
    PlanningConstraints,
    PlanningRequest,
    Preferences,
    Segment,
    SpecialDate,
    Travelers,
    ValidationIssue,
    ValidationResult,
    WeatherInfo,
)
from app.engine.solver import PlanningEngine

__all__ = [
    "PlanningEngine",
    "PlanningRequest",
    "Itinerary",
    "DayPlan",
    "Segment",
    "NoSolution",
    "ChangeEvent",
    "Attraction",
    "OpenHour",
    "SpecialDate",
    "WeatherInfo",
    "Travelers",
    "Preferences",
    "PlanningConstraints",
    "ValidationResult",
    "ValidationIssue",
]
