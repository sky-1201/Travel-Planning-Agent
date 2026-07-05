"""定时天气监测：查和风预警 → 检测到 → 触发重排。

护城河2 的"实时监测"：celery beat 每小时查所有进行中行程的天气预警，
检测到预警 → 创建 ChangeEvent → 调 RescheduleService 重排（禁室外）。
"""

import asyncio
from datetime import date as date_type

from sqlalchemy import select

from app.core.logging import get_logger
from app.data.db import AsyncSessionLocal
from app.data.models import Trip
from app.engine.models import ChangeEvent
from app.services.reschedule_service import RescheduleService
from app.tasks.celery_app import celery_app
from app.tools.adapters.qweather import QweatherAdapter

logger = get_logger("weather_monitor")


@celery_app.task(name="app.tasks.weather_monitor.check_weather_alerts")
def check_weather_alerts():
    """定时任务入口（Celery 同步，内部跑 async）。"""
    asyncio.run(_check_alerts_async())


async def _check_alerts_async():
    """查所有进行中行程的天气预警，检测到则触发重排。"""
    today = date_type.today()
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Trip).where(Trip.status.in_(["planning", "active"]))
        )
        trips = result.scalars().all()
        logger.info(f"天气监测：检查 {len(trips)} 个行程（{today}）")

        for trip in trips:
            # 只监测行程期间内的行程
            if not (trip.start_date <= today <= trip.end_date):
                continue
            await _check_trip_alert(trip, today, session)


async def _check_trip_alert(trip: Trip, today: date_type, session) -> None:
    """查某 trip 的天气预警，检测到则重排（禁室外）。"""
    try:
        async with QweatherAdapter() as qw:
            loc_id = await qw.get_location_id(trip.destination)
            if not loc_id:
                return
            alerts = await qw.get_weather_alert(loc_id)
    except Exception as e:
        logger.warning(f"查预警失败 trip={trip.id} city={trip.destination}: {e}")
        return

    if not alerts:
        return

    alert_titles = [a.get("title", "") for a in alerts]
    logger.info(f"trip={trip.id} 检测到天气预警: {alert_titles}")

    event = ChangeEvent(
        trip_id=str(trip.id),
        event_type="weather",
        payload={"alerts": alert_titles, "date": str(today)},
        unavailable_attractions=[],
        outdoor_forbidden_dates=[today],
    )
    svc = RescheduleService(session)
    result = await svc.reschedule(trip.id, event)
    if hasattr(result, "days"):
        logger.info(f"trip={trip.id} 因天气预警重排成功，新版本 v{result.version}")
    else:
        logger.warning(f"trip={trip.id} 天气重排无解: {result.reason}")
