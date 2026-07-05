"""OR-Tools CP-SAT 求解器主类。

引擎是纯函数式：plan(request) -> Itinerary | NoSolution。
不依赖 LLM/DB/API，可独立单测。
"""

from ortools.sat.python import cp_model

from app.core.config import get_settings
from app.core.logging import get_logger
from app.engine.constraints import ConstraintBuilder
from app.engine.itinerary_builder import build_itinerary
from app.engine.models import (
    ChangeEvent,
    Itinerary,
    NoSolution,
    PlanningRequest,
    ValidationResult,
)
from app.engine.objective import DEFAULT_WEIGHTS, build_objective

logger = get_logger("engine")


class PlanningEngine:
    """约束求解引擎。"""

    def __init__(
        self,
        weights: tuple[int, int, int, int] = DEFAULT_WEIGHTS,
        time_limit: float | None = None,
    ):
        self.weights = weights
        self.time_limit = time_limit or get_settings().solver_time_limit_seconds

    def plan(self, request: PlanningRequest) -> Itinerary | NoSolution:
        """规划行程：建模 -> 求解 -> 构建 Itinerary。"""
        logger.info(
            f"开始求解：{request.num_days} 天，{len(request.candidate_attractions)} 候选景点，"
            f"预算 {request.budget_cents} 分"
        )

        model = cp_model.CpModel()
        builder = ConstraintBuilder(model, request)
        builder.build_variables()
        builder.build_constraints()
        build_objective(model, builder, request, self.weights)

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = self.time_limit
        status = solver.Solve(model)

        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            itinerary = build_itinerary(solver, builder, request)
            logger.info(
                f"求解成功：安排 {sum(len(d.segments) for d in itinerary.days)} 个时段，"
                f"花费 {itinerary.total_cost_cents} 分"
            )
            return itinerary

        logger.warning(f"求解无解，status={solver.StatusName(status)}")
        return NoSolution(
            reason="在当前约束下无可行行程",
            suggestions=[
                "减少 must_see 必去景点",
                "放宽预算",
                "增加行程天数",
                "放宽每日景点数上限",
            ],
        )

    def reschedule(self, itinerary: Itinerary, event: ChangeEvent) -> Itinerary | NoSolution:
        """动态重排：M4 实现。"""
        raise NotImplementedError("reschedule 将在 M4 实现")

    def validate(self, itinerary: Itinerary, request: PlanningRequest) -> ValidationResult:
        """可行性校验（委托给 validator）。"""
        from app.engine.validator import validate

        return validate(itinerary, request)
