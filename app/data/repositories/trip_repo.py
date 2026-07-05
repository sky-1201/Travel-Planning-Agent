"""Trip 仓储：行程 CRUD。"""

from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Trip


class TripRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create(
        self,
        user_id: UUID,
        destination: str,
        start_date: date,
        end_date: date,
        travelers: dict,
        budget_cents: int,
        requirement: dict,
        status: str = "planning",
    ) -> Trip:
        trip = Trip(
            user_id=user_id,
            destination=destination,
            start_date=start_date,
            end_date=end_date,
            travelers=travelers,
            budget_cents=budget_cents,
            requirement=requirement,
            status=status,
        )
        self.session.add(trip)
        await self.session.flush()
        return trip

    async def get_by_id(self, trip_id: UUID) -> Trip | None:
        return await self.session.get(Trip, trip_id)

    async def list_by_user(self, user_id: UUID) -> list[Trip]:
        result = await self.session.execute(
            select(Trip).where(Trip.user_id == user_id).order_by(Trip.created_at.desc())
        )
        return list(result.scalars().all())

    async def update_status(self, trip_id: UUID, status: str) -> None:
        trip = await self.get_by_id(trip_id)
        if trip:
            trip.status = status
            await self.session.flush()
