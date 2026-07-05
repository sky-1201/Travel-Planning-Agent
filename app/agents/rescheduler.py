"""Rescheduler Agent：处理变更事件，调重排服务。

图节点版（用于 chat 图 Router → reschedule → Rescheduler）。
也可被 REST 接口直接调 RescheduleService。
"""

from uuid import UUID

from app.agents.state import AgentState
from app.core.logging import get_logger
from app.data.db import AsyncSessionLocal
from app.services.reschedule_service import RescheduleService

logger = get_logger("rescheduler")


async def rescheduler_agent(state: AgentState) -> AgentState:
    """调 RescheduleService 重排。需 state 里有 trip_id + pending_event。"""
    trip_id = state.get("trip_id")
    event = state.get("pending_event")
    if not trip_id or not event:
        return {"reply": "未关联行程或变更事件，无法重排", "current_step": "rescheduler"}

    try:
        trip_uuid = UUID(trip_id)
    except ValueError:
        return {"reply": "行程 id 无效", "current_step": "rescheduler"}

    async with AsyncSessionLocal() as session:
        svc = RescheduleService(session)
        result = await svc.reschedule(trip_uuid, event)

    if hasattr(result, "days"):
        logger.info(f"重排成功，trip_id={trip_id}")
        return {"itinerary": result, "current_step": "rescheduler"}
    logger.warning(f"重排无解：{result.reason}")
    return {
        "no_solution_reason": result.reason,
        "reply": f"重排失败：{result.reason}",
        "current_step": "rescheduler",
    }
