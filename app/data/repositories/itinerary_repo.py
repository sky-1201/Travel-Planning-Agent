"""Itinerary 版本仓储：版本管理（is_active 切换、留痕）。"""

from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import TripItinerary


class ItineraryRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        trip_id: UUID,
        version: int,
        days: list,
        total_cost_cents: int,
        feasibility_score: float,
        constraints_satisfied: list | None = None,
        warnings: list | None = None,
        is_active: bool = True,
    ) -> TripItinerary:
        """创建新版本。is_active=True 时自动取消该 trip 其他 active 版本。"""
        if is_active:
            await self.session.execute(
                update(TripItinerary)
                .where(TripItinerary.trip_id == trip_id, TripItinerary.is_active.is_(True))
                .values(is_active=False)
            )
        itin = TripItinerary(
            trip_id=trip_id,
            version=version,
            days=days,
            total_cost_cents=total_cost_cents,
            feasibility_score=feasibility_score,
            constraints_satisfied=constraints_satisfied or [],
            warnings=warnings or [],
            is_active=is_active,
        )
        self.session.add(itin)
        await self.session.flush()
        return itin

    async def get_active(self, trip_id: UUID) -> TripItinerary | None:
        result = await self.session.execute(
            select(TripItinerary).where(
                TripItinerary.trip_id == trip_id, TripItinerary.is_active.is_(True)
            )
        )
        return result.scalar_one_or_none()

    async def list_versions(self, trip_id: UUID) -> list[TripItinerary]:
        result = await self.session.execute(
            select(TripItinerary)
            .where(TripItinerary.trip_id == trip_id)
            .order_by(TripItinerary.version.desc())
        )
        return list(result.scalars().all())

    async def get_max_version(self, trip_id: UUID) -> int:
        result = await self.session.execute(
            select(TripItinerary.version)
            .where(TripItinerary.trip_id == trip_id)
            .order_by(TripItinerary.version.desc())
            .limit(1)
        )
        return result.scalar_one_or_none() or 0
