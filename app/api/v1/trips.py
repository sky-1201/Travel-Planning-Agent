"""Trip 接口：查询行程 + 重排 + 事件上报。

对齐 API接口文档.md 第五、六节。
"""

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.data.db import get_session
from app.engine.models import ChangeEvent
from app.services.reschedule_service import RescheduleService
from app.services.trip_service import TripService

router = APIRouter()

DEFAULT_USER = "00000000-0000-0000-0000-000000000001"


@router.get("/trips")
async def list_trips(
    user_id: str = DEFAULT_USER,
    session: AsyncSession = Depends(get_session),
):
    """列出用户行程。"""
    svc = TripService(session)
    trips = await svc.list_trips(UUID(user_id))
    return {
        "items": [
            {
                "id": str(t.id),
                "destination": t.destination,
                "start_date": str(t.start_date),
                "end_date": str(t.end_date),
                "status": t.status,
            }
            for t in trips
        ],
        "total": len(trips),
    }


@router.get("/trips/{trip_id}")
async def get_trip(trip_id: str, session: AsyncSession = Depends(get_session)):
    """行程详情 + 当前生效行程版本。"""
    svc = TripService(session)
    trip = await svc.get_trip(UUID(trip_id))
    if not trip:
        raise HTTPException(status_code=404, detail="行程不存在")
    itin = await svc.get_active_itinerary(UUID(trip_id))
    return {
        "trip": {
            "id": str(trip.id),
            "destination": trip.destination,
            "travelers": trip.travelers,
            "budget_cents": trip.budget_cents,
        },
        "active_itinerary": itin.model_dump(mode="json") if itin else None,
    }


@router.get("/trips/{trip_id}/itineraries")
async def list_itineraries(trip_id: str, session: AsyncSession = Depends(get_session)):
    """行程版本历史（重排留痕）。"""
    svc = TripService(session)
    versions = await svc.list_itinerary_versions(UUID(trip_id))
    return {
        "items": [
            {
                "version": v.version,
                "is_active": v.is_active,
                "total_cost_cents": v.total_cost_cents,
                "feasibility_score": v.feasibility_score,
                "created_at": str(v.created_at),
            }
            for v in versions
        ]
    }


@router.post("/trips/{trip_id}/reschedule")
async def reschedule(
    trip_id: str, event: ChangeEvent, session: AsyncSession = Depends(get_session)
):
    """手动触发重排。"""
    svc = RescheduleService(session)
    result = await svc.reschedule(UUID(trip_id), event)
    if hasattr(result, "days"):
        return {"status": "ok", "itinerary": result.model_dump(mode="json")}
    return {
        "status": "no_solution",
        "reason": result.reason,
        "suggestions": result.suggestions,
    }


@router.post("/trips/{trip_id}/events")
async def report_event(
    trip_id: str, event: ChangeEvent, session: AsyncSession = Depends(get_session)
):
    """外部事件上报（天气预警等），触发重排。"""
    svc = RescheduleService(session)
    result = await svc.reschedule(UUID(trip_id), event)
    if hasattr(result, "days"):
        return {"status": "ok", "itinerary": result.model_dump(mode="json")}
    return {"status": "no_solution", "reason": result.reason}
