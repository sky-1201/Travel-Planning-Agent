"""约束求解引擎数据模型（Pydantic）。

注意：这些是引擎领域模型，与 app/data/models.py 的 ORM 模型不同。
ORM → Pydantic 转换在 service 层完成（M3）。
对齐《约束求解引擎设计.md》第三章。
"""

from datetime import date, time
from typing import Literal

from pydantic import BaseModel, Field


# ============ 景点数据 ============
class OpenHour(BaseModel):
    day_of_week: int  # 0=周一 ... 6=周日
    open_time: time | None  # None 表示当天闭馆
    close_time: time | None
    is_closed: bool


class SpecialDate(BaseModel):
    """节假日/特殊日期的开放安排。"""
    date: date
    is_closed: bool
    open_time: time | None = None
    close_time: time | None = None
    note: str | None = None


class Attraction(BaseModel):
    id: str
    name: str
    city: str
    district: str
    address: str | None = None
    longitude: float
    latitude: float
    category: str  # 景点/博物馆/公园/海滩/寺庙/商圈/纪念馆
    indoor_outdoor: Literal["indoor", "outdoor", "mixed"]
    ticket_price_cents: int = 0
    reservation_required: bool = False
    reservation_url: str | None = None
    recommended_duration_min: int
    rating: float = 0.0
    tags: list[str] = Field(default_factory=list)
    description: str | None = None
    open_hours: list[OpenHour]  # 7 条，按星期
    special_dates: list[SpecialDate] = Field(default_factory=list)
    pref_score: float = 0.0  # 偏好打分（LLM 给，M3 填；M2 单测手动给）


# ============ 天气 ============
class WeatherInfo(BaseModel):
    """某日天气，影响室外景点（重排触发源之一）。"""
    date: date
    text: str  # 多云/小雨/暴雨
    temp_max: int | None = None
    temp_min: int | None = None
    is_outdoor_friendly: bool = True  # 是否适合室外活动
    alert: str | None = None  # 预警信息


# ============ 需求 ============
class Travelers(BaseModel):
    adults: int = 1
    children: int = 0
    seniors: int = 0

    @property
    def total(self) -> int:
        return self.adults + self.children + self.seniors


class Preferences(BaseModel):
    style: list[str] = Field(default_factory=list)  # ["人文","自然","美食","休闲"]
    pace: Literal["tight", "moderate", "relaxed"] = "moderate"
    must_see: list[str] = Field(default_factory=list)  # 景点 id，必去
    avoid: list[str] = Field(default_factory=list)  # 景点 id 或 tag，回避


class PlanningConstraints(BaseModel):
    max_attractions_per_day: int = 4
    max_daily_duration_min: int = 480  # 每日游玩上限 8h
    meal_windows: list[tuple[time, time]] = Field(
        default_factory=lambda: [(time(12, 0), time(13, 0)), (time(18, 0), time(19, 0))]
    )
    day_start: time = time(9, 0)
    day_end: time = time(21, 0)
    slot_minutes: int = 30  # 时段粒度（30 分钟一个 slot）
    transport_buffer_min: int = 30  # H6 折中：相邻景点固定 buffer


# ============ 引擎输入 ============
class PlanningRequest(BaseModel):
    destination: str
    start_date: date
    end_date: date
    travelers: Travelers
    budget_cents: int
    preferences: Preferences
    constraints: PlanningConstraints = Field(default_factory=PlanningConstraints)
    candidate_attractions: list[Attraction]  # LLM 已筛选（M3 填）
    distance_matrix: dict[str, dict[str, int]] = Field(default_factory=dict)  # {aid: {aid: minutes}}
    weather: dict[date, WeatherInfo] | None = None
    unavailable_attractions: list[str] = Field(default_factory=list)  # 重排注入
    outdoor_forbidden_dates: list[date] = Field(default_factory=list)  # 重排注入

    @property
    def num_days(self) -> int:
        return (self.end_date - self.start_date).days + 1


# ============ 引擎输出 ============
class Segment(BaseModel):
    start_time: time
    end_time: time
    type: Literal["attraction", "meal", "transport", "rest"]
    attraction_id: str | None = None
    transport_mode: Literal["walk", "bike", "bus", "taxi"] | None = None
    transport_duration_min: int | None = None
    note: str | None = None


class DayPlan(BaseModel):
    day_index: int  # 从 1 开始
    date: date
    segments: list[Segment]


class Itinerary(BaseModel):
    trip_id: str = ""
    version: int = 1
    days: list[DayPlan]
    total_cost_cents: int = 0
    feasibility_score: float = 0.0  # 0-100
    constraints_satisfied: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class NoSolution(BaseModel):
    reason: str
    suggestions: list[str] = Field(default_factory=list)
    relaxed: bool = False  # 是否经过放松重试


# ============ 变更事件（重排用，M4）============
class ChangeEvent(BaseModel):
    trip_id: str = ""
    event_type: Literal["weather", "attraction_closed", "transport", "user_modify"]
    payload: dict = Field(default_factory=dict)
    unavailable_attractions: list[str] = Field(default_factory=list)
    outdoor_forbidden_dates: list[date] = Field(default_factory=list)


# ============ 校验结果 ============
class ValidationIssue(BaseModel):
    constraint: str  # 如 "H3_open_time"
    message: str
    day_index: int | None = None
    attraction_id: str | None = None


class ValidationResult(BaseModel):
    is_valid: bool
    issues: list[ValidationIssue] = Field(default_factory=list)
    feasibility_score: float = 0.0
