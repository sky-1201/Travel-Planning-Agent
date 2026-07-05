"""重排服务：事件 → 注入约束 → engine 重排 → 存新版本。

护城河2 的核心：旅途变更（天气/闭馆/用户修改）触发重排，
生成新版本 itinerary（version+1，is_active 切换，旧版本留痕）。
"""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.engine import Itinerary, NoSolution
from app.engine.models import ChangeEvent
from app.services.attraction_service import AttractionService
from app.services.planning_service import PlanningService
from app.services.trip_service import TripService

logger = get_logger("reschedule")


class RescheduleService:
    """动态重排编排。"""

    def __init__(self, session: AsyncSession):
        self.session = session
        self.trip_svc = TripService(session)
        self.attraction_svc = AttractionService(session)
        self.planning_svc = PlanningService(self.attraction_svc)

    async def reschedule(self, trip_id: UUID, event: ChangeEvent) -> Itinerary | NoSolution:
        """重排：拉原 requirement → 注入事件约束 → engine.plan → 存新版本。"""
        requirement = await self.trip_svc.get_requirement(trip_id)
        if not requirement:
            return NoSolution(reason="行程不存在")

        logger.info(
            f"重排 trip={trip_id}，事件={event.event_type}，"
            f"unavailable={event.unavailable_attractions}，"
            f"outdoor_forbidden={event.outdoor_forbidden_dates}"
        )

        # 调 plan（注入事件约束：不可用景点 + 禁室外日期）
        result, _, _, _ = await self.planning_svc.plan(
            requirement,
            unavailable_attractions=event.unavailable_attractions,
            outdoor_forbidden_dates=event.outdoor_forbidden_dates,
        )

        if hasattr(result, "days"):
            result.trip_id = str(trip_id)
            itin_orm = await self.trip_svc.save_itinerary(trip_id, result)
            result.version = itin_orm.version
            logger.info(f"重排成功，新版本 v{result.version} 已存入 trip={trip_id}")
        else:
            logger.warning(f"重排无解：{result.reason}")

        return result
