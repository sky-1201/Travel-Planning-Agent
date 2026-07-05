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

    async with AsyncSessionLocal() as session:
        attraction_svc = AttractionService(session)
        planning_svc = PlanningService(attraction_svc)
        result, candidates, weather_info, accommodations = await planning_svc.plan(requirement)

    if hasattr(result, "days"):  # Itinerary
        logger.info(f"规划成功，{len(result.days)} 天行程")
        return {
            "itinerary": result,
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
