"""从 CP-SAT 求解解构建 Itinerary。"""

from datetime import time, timedelta

from ortools.sat.python import cp_model

from app.engine.constraints import ConstraintBuilder, _duration_slots, _minutes
from app.engine.models import DayPlan, Itinerary, PlanningRequest, Segment


def _slot_to_time(slot: int, slot_min: int, day_start: time) -> time:
    """时段索引转 time（day_start 为 0 时段）。"""
    total = _minutes(day_start) + slot * slot_min
    return time(total // 60 % 24, total % 60)


def build_itinerary(
    solver: cp_model.CpSolver,
    builder: ConstraintBuilder,
    request: PlanningRequest,
    trip_id: str = "",
    version: int = 1,
) -> Itinerary:
    """遍历求解解，构建结构化行程。"""
    days: list[DayPlan] = []
    total_cost = 0
    slot_min = request.constraints.slot_minutes
    day_start = request.constraints.day_start
    scheduled_ids: list[str] = []

    for d in range(request.num_days):
        day_date = request.start_date + timedelta(days=d)
        segs: list[Segment] = []

        # 收集当天安排的景点
        for a in request.candidate_attractions:
            if solver.Value(builder.presence[a.id, d]) == 1:
                start_slot = solver.Value(builder.start[a.id, d])
                dur = _duration_slots(a, slot_min)
                st = _slot_to_time(start_slot, slot_min, day_start)
                et = _slot_to_time(start_slot + dur, slot_min, day_start)
                segs.append(
                    Segment(
                        start_time=st,
                        end_time=et,
                        type="attraction",
                        attraction_id=a.id,
                        note=a.name,
                    )
                )
                total_cost += a.ticket_price_cents * request.travelers.total
                if a.id not in scheduled_ids:
                    scheduled_ids.append(a.id)

        # 用餐 segment（固定时段）
        for ms, me_t in request.constraints.meal_windows:
            segs.append(Segment(start_time=ms, end_time=me_t, type="meal"))

        # 按时间排序
        segs.sort(key=lambda s: s.start_time)
        days.append(DayPlan(day_index=d + 1, date=day_date, segments=segs))

    return Itinerary(
        trip_id=trip_id,
        version=version,
        days=days,
        total_cost_cents=total_cost,
        feasibility_score=100.0,  # 求解成功即 100，validator 会重算
        constraints_satisfied=["H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8", "H9", "H10", "H11", "H12", "H13"],
        warnings=[],
    )
