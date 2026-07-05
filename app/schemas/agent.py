"""Agent 结构化输出 schema（LLM with_structured_output 用）。"""

from typing import Literal

from pydantic import BaseModel, Field


class IntentResult(BaseModel):
    """Router 意图识别结果。"""
    intent: Literal["plan", "reschedule", "qa"]
    reason: str


class TravelRequirement(BaseModel):
    """Collector 收集的旅行需求（LLM 结构化输出）。

    LLM 输出此结构，Planner 据此组装 PlanningRequest。
    日期用字符串（LLM 友好），Planner 转 date；预算用元，Planner 转分。
    """
    destination: str = ""  # 目的地
    start_date: str = ""  # "2026-08-01"
    end_date: str = ""  # "2026-08-04"
    adults: int = 1
    children: int = 0
    seniors: int = 0
    budget_yuan: int = 0  # 预算（元）
    style: list[str] = Field(default_factory=list)  # 偏好风格：人文/自然/美食/休闲
    pace: Literal["tight", "moderate", "relaxed"] = "moderate"
    must_see: list[str] = Field(default_factory=list)  # 必去景点（名称）
    complete: bool = False  # 需求是否齐全
    missing: list[str] = Field(default_factory=list)  # 缺失字段
    reply: str = ""  # 给用户的回复（追问/确认）
