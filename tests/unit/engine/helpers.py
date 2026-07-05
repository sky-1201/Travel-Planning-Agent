"""引擎测试辅助：构造测试景点。"""

from datetime import date, time

from app.engine.models import Attraction, OpenHour, SpecialDate


def make_attraction(
    id: str,
    name: str,
    district: str = "思明区",
    open: str = "08:00",
    close: str = "17:00",
    duration: int = 120,
    ticket: int = 3000,
    indoor: str = "outdoor",
    closed_dows: list[int] | None = None,
    special_closed_dates: list[date] | None = None,
    pref: float = 5.0,
    rating: float = 4.5,
) -> Attraction:
    """快速构造测试景点。open/close 格式 'HH:MM'。"""
    closed_dows = closed_dows or []
    oh, om = int(open[:2]), int(open[3:])
    ch, cm = int(close[:2]), int(close[3:])
    open_hours = [
        OpenHour(
            day_of_week=dow,
            open_time=None if dow in closed_dows else time(oh, om),
            close_time=None if dow in closed_dows else time(ch, cm),
            is_closed=dow in closed_dows,
        )
        for dow in range(7)
    ]
    special = [SpecialDate(date=d, is_closed=True) for d in (special_closed_dates or [])]
    return Attraction(
        id=id,
        name=name,
        city="厦门",
        district=district,
        longitude=118.0,
        latitude=24.4,
        category="景点",
        indoor_outdoor=indoor,
        ticket_price_cents=ticket,
        recommended_duration_min=duration,
        rating=rating,
        tags=[],
        description="",
        open_hours=open_hours,
        special_dates=special,
        pref_score=pref,
    )
