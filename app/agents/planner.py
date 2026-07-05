"""Planner Agent：调 PlanningService 规划，处理结果。"""

from app.agents.state import AgentState
from app.core.logging import get_logger
from app.data.db import AsyncSessionLocal
from app.services.attraction_service import AttractionService
from app.services.planning_service import PlanningService

logger = get_logger("planner")


async def planner_agent(state: AgentState) -> AgentState:
    """调引擎规划。需求完整才规划，否则返回提示。"""
    requirement = state.get("requirement")
    if not requirement or not requirement.complete:
        return {"reply": "需求信息还不完整，请补充后再规划。", "current_step": "planner"}

    logger.info(
        f"开始规划：{requirement.destination} {requirement.start_date}~{requirement.end_date} "
        f"{requirement.adults}人 预算{requirement.budget_yuan}元"
    )

    from uuid import UUID

    from app.services.trip_service import TripService

    user_id_str = state.get("user_id", "00000000-0000-0000-0000-000000000001")
    try:
        user_id = UUID(user_id_str)
    except ValueError:
        user_id = UUID("00000000-0000-0000-0000-000000000001")

    async with AsyncSessionLocal() as session:
        attraction_svc = AttractionService(session)
        planning_svc = PlanningService(attraction_svc)
        result, candidates, weather_info, accommodations = await planning_svc.plan(requirement)

        # 持久化：成功才存 trip + itinerary
        trip_id = ""
        if hasattr(result, "days"):
            trip_svc = TripService(session)
            trip = await trip_svc.create_trip(user_id, requirement)
            itin_orm = await trip_svc.save_itinerary(trip.id, result)
            result.version = itin_orm.version
            trip_id = str(trip.id)

    if hasattr(result, "days"):  # Itinerary
        result.trip_id = trip_id
        logger.info(f"规划成功，{len(result.days)} 天行程，trip_id={trip_id}")
        return {
            "itinerary": result,
            "trip_id": trip_id,
            "candidate_attractions": candidates,
            "weather_info": weather_info,
            "accommodations": accommodations,
            "current_step": "planner",
        }
    # NoSolution
    logger.warning(f"规划无解：{result.reason}")
    suggestions = "；".join(result.suggestions) if result.suggestions else ""
    return {
        "no_solution_reason": result.reason,
        "reply": f"抱歉，{result.reason}。建议：{suggestions}" if suggestions else f"抱歉，{result.reason}",
        "weather_info": weather_info,
        "accommodations": accommodations,
        "current_step": "planner",
    }
