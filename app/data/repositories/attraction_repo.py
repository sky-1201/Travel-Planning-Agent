"""景点仓储：封装景点数据的查询与幂等入库。"""

from datetime import date, time
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.models import Attraction, AttractionOpenHour, AttractionSpecialDate


def _parse_time(value: str | None) -> time | None:
    """'HH:MM' 字符串转 time 对象；None/空返回 None。

    JSON 种子里的时间是字符串，但 asyncpg 的 TIME 类型需要 datetime.time，
    直接传字符串会报 'str' object has no attribute 'hour'。
    """
    if not value:
        return None
    h, m = value.split(":")
    return time(int(h), int(m))


def _parse_date(value: str | None) -> date | None:
    """'YYYY-MM-DD' 字符串转 date 对象；None/空返回 None。"""
    if not value:
        return None
    y, m, d = value.split("-")
    return date(int(y), int(m), int(d))


class AttractionRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_by_code(self, code: str) -> Attraction | None:
        result = await self.session.execute(
            select(Attraction).where(Attraction.code == code)
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, attraction_id: UUID) -> Attraction | None:
        return await self.session.get(Attraction, attraction_id)

    async def list_by_city(
        self,
        city: str,
        category: str | None = None,
        active_only: bool = True,
    ) -> list[Attraction]:
        stmt = select(Attraction).where(Attraction.city == city)
        if active_only:
            stmt = stmt.where(Attraction.is_active.is_(True))
        if category:
            stmt = stmt.where(Attraction.category == category)
        result = await self.session.execute(stmt.order_by(Attraction.rating.desc()))
        return list(result.scalars().all())

    async def upsert(self, data: dict) -> Attraction:
        """按 code 幂等 upsert 景点（含开放时间、特殊日期），可重复执行。"""
        open_hours_data = data.get("open_hours", [])
        special_dates_data = data.get("special_dates", [])
        attr_fields = {
            k: v
            for k, v in data.items()
            if k not in ("open_hours", "special_dates")
        }

        existing = await self.get_by_code(data["code"])
        if existing:
            for k, v in attr_fields.items():
                setattr(existing, k, v)
            # 重建子表
            await self.session.execute(
                delete(AttractionOpenHour).where(
                    AttractionOpenHour.attraction_id == existing.id
                )
            )
            await self.session.execute(
                delete(AttractionSpecialDate).where(
                    AttractionSpecialDate.attraction_id == existing.id
                )
            )
            attraction = existing
        else:
            attraction = Attraction(**attr_fields)
            self.session.add(attraction)
            await self.session.flush()  # 拿到 id

        for oh in open_hours_data:
            self.session.add(
                AttractionOpenHour(
                    attraction_id=attraction.id,
                    day_of_week=oh["day_of_week"],
                    open_time=_parse_time(oh.get("open_time")),
                    close_time=_parse_time(oh.get("close_time")),
                    is_closed=oh.get("is_closed", False),
                )
            )
        for sd in special_dates_data:
            self.session.add(
                AttractionSpecialDate(
                    attraction_id=attraction.id,
                    date=_parse_date(sd["date"]),
                    is_closed=sd.get("is_closed", False),
                    open_time=_parse_time(sd.get("open_time")),
                    close_time=_parse_time(sd.get("close_time")),
                    note=sd.get("note"),
                )
            )

        return attraction
