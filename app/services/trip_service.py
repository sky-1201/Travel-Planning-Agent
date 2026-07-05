"""行程服务：创建/查询行程 + 版本管理 + 持久化。

Planner 成功后调本服务存 trip + itinerary；Rescheduler 调本服务存新版本。
"""

from datetime import date
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Trip, TripItinerary
from app.data.repositories.itinerary_repo import ItineraryRepository
from app.data.repositories.trip_repo import TripRepository
from app.engine.models import DayPlan, Itinerary
from app.schemas.agent import TravelRequirement


def _orm_itinerary_to_pydantic(itin: TripItinerary, trip_id: UUID) -> Itinerary:
    """ORM TripItinerary → Pydantic Itinerary。"""
    return Itinerary(
        trip_id=str(trip_id),
        version=itin.version,
        days=[DayPlan(**d) for d in itin.days],
        total_cost_cents=itin.total_cost_cents,
        feasibility_score=itin.feasibility_score,
        constraints_satisfied=itin.constraints_satisfied or [],
        warnings=itin.warnings or [],
    )


class TripService:
    def __init__(self, session: AsyncSession):
        self.session = session
        self.trip_repo = TripRepository(session)
        self.itin_repo = ItineraryRepository(session)

    async def _ensure_user(self, user_id: UUID) -> None:
        """确保 user 存在（不存在则创建默认 user）。"""
        from app.data.models import User

        user = await self.session.get(User, user_id)
        if not user:
            self.session.add(User(id=user_id, nickname="default"))
            await self.session.flush()

    async def create_trip(self, user_id: UUID, requirement: TravelRequirement) -> Trip:
        """根据 requirement 创建 trip（status=planning）。"""
        await self._ensure_user(user_id)
        trip = await self.trip_repo.create(
            user_id=user_id,
            destination=requirement.destination,
            start_date=date.fromisoformat(requirement.start_date),
            end_date=date.fromisoformat(requirement.end_date),
            travelers={
                "adults": requirement.adults,
                "children": requirement.children,
                "seniors": requirement.seniors,
            },
            budget_cents=requirement.budget_yuan * 100,
            requirement=requirement.model_dump(mode="json"),
        )
        await self.session.commit()
        return trip

    async def save_itinerary(self, trip_id: UUID, itinerary: Itinerary) -> TripItinerary:
        """存行程新版本（自动 version+1，旧版本 is_active=false）。"""
        max_v = await self.itin_repo.get_max_version(trip_id)
        days_data = [d.model_dump(mode="json") for d in itinerary.days]
        itin = await self.itin_repo.create(
            trip_id=trip_id,
            version=max_v + 1,
            days=days_data,
            total_cost_cents=itinerary.total_cost_cents,
            feasibility_score=itinerary.feasibility_score,
            constraints_satisfied=itinerary.constraints_satisfied,
            warnings=itinerary.warnings,
            is_active=True,
        )
        await self.session.commit()
        return itin

    async def get_trip(self, trip_id: UUID) -> Trip | None:
        return await self.trip_repo.get_by_id(trip_id)

    async def get_active_itinerary(self, trip_id: UUID) -> Itinerary | None:
        itin = await self.itin_repo.get_active(trip_id)
        if not itin:
            return None
        return _orm_itinerary_to_pydantic(itin, trip_id)

    async def list_trips(self, user_id: UUID) -> list[Trip]:
        return await self.trip_repo.list_by_user(user_id)

    async def list_itinerary_versions(self, trip_id: UUID) -> list[TripItinerary]:
        return await self.itin_repo.list_versions(trip_id)

    async def get_requirement(self, trip_id: UUID) -> TravelRequirement | None:
        """从 trip 取原 requirement（重排用）。"""
        trip = await self.trip_repo.get_by_id(trip_id)
        if not trip:
            return None
        return TravelRequirement(**trip.requirement)
