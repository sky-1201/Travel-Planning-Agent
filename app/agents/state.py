"""Agent 状态定义（LangGraph AgentState）。

对齐《Agent详细设计.md》第一节。各 Agent 通过返回 dict 更新状态。
"""

from typing import Literal, TypedDict

from langchain_core.messages import BaseMessage

from app.engine.models import Attraction, ChangeEvent, Itinerary
from app.schemas.agent import TravelRequirement


class AgentState(TypedDict, total=False):
    messages: list[BaseMessage]
    intent: Literal["plan", "reschedule", "qa"]
    requirement: TravelRequirement | None  # Collector 产出
    itinerary: Itinerary | None  # 当前行程
    no_solution_reason: str  # 无解原因（给用户）
    pending_event: ChangeEvent | None  # 待处理变更（M4）
    candidate_attractions: list[Attraction]  # LLM 筛选的候选
    distance_matrix: dict  # {aid: {aid: minutes}}
    iteration: int  # 无解重试次数
    current_step: str  # 当前步骤（日志/调试用）
    reply: str  # 给用户的回复（追问/确认/无解建议）
    weather_info: list  # 行程天气（dict list：date/text/temp/is_outdoor_friendly）
    accommodations: list  # 住宿 POI 候选（dict list）
    user_id: str  # 用户 id（UUID 字符串）
    trip_id: str  # 行程 id（持久化后，重排用）
