"""景点服务：ORM ↔ Pydantic 转换 + 查询。

ORM 模型（app/data/models.py）是 SQLAlchemy，引擎用 Pydantic（app/engine/models.py）。
本服务负责转换 + 查询，避免引擎直接依赖 ORM。
"""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.data.models import Attraction as ORMAttraction
from app.engine.models import Attraction, OpenHour, SpecialDate


def orm_to_pydantic(a: ORMAttraction, pref_score: float = 0.0) -> Attraction:
    """ORM Attraction → Pydantic Attraction。"""
    return Attraction(
        id=a.code,  # 用 code 作 id（LLM 友好，引擎一致）
        name=a.name,
        city=a.city,
        district=a.district,
        address=a.address,
        longitude=float(a.longitude),
        latitude=float(a.latitude),
        category=a.category,
        indoor_outdoor=a.indoor_outdoor,
        ticket_price_cents=a.ticket_price_cents,
        reservation_required=a.reservation_required,
        reservation_url=a.reservation_url,
        recommended_duration_min=a.recommended_duration_min,
        rating=a.rating,
        tags=list(a.tags) if a.tags else [],
        description=a.description,
        open_hours=[
            OpenHour(
                day_of_week=oh.day_of_week,
                open_time=oh.open_time,
                close_time=oh.close_time,
                is_closed=oh.is_closed,
            )
            for oh in a.open_hours
        ],
        special_dates=[
            SpecialDate(
                date=sd.date,
                is_closed=sd.is_closed,
                open_time=sd.open_time,
                close_time=sd.close_time,
                note=sd.note,
            )
            for sd in a.special_dates
        ],
        pref_score=pref_score,
    )


class AttractionService:
    """景点查询服务。"""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_id(self, attraction_id: str) -> Attraction | None:
        try:
            uid = UUID(attraction_id)
        except ValueError:
            return None
        stmt = (
            select(ORMAttraction)
            .options(selectinload(ORMAttraction.open_hours), selectinload(ORMAttraction.special_dates))
            .where(ORMAttraction.id == uid)
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return orm_to_pydantic(orm) if orm else None

    async def get_by_code(self, code: str) -> Attraction | None:
        stmt = (
            select(ORMAttraction)
            .options(selectinload(ORMAttraction.open_hours), selectinload(ORMAttraction.special_dates))
            .where(ORMAttraction.code == code)
        )
        result = await self.session.execute(stmt)
        orm = result.scalar_one_or_none()
        return orm_to_pydantic(orm) if orm else None

    async def list_by_city(
        self,
        city: str = "厦门",
        category: str | None = None,
        active_only: bool = True,
    ) -> list[Attraction]:
        """按城市列出景点（selectinload 避免 N+1）。"""
        stmt = (
            select(ORMAttraction)
            .options(selectinload(ORMAttraction.open_hours), selectinload(ORMAttraction.special_dates))
            .where(ORMAttraction.city == city)
        )
        if active_only:
            stmt = stmt.where(ORMAttraction.is_active.is_(True))
        if category:
            stmt = stmt.where(ORMAttraction.category == category)
        result = await self.session.execute(stmt.order_by(ORMAttraction.rating.desc()))
        return [orm_to_pydantic(o) for o in result.scalars().all()]
