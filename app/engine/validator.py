"""可行性校验：求解后二次检查所有硬约束，不信任求解器结果。

校验失败 → 调用方应回退重求或返回错误。
"""

from app.engine.constraints import _get_open_window
from app.engine.models import (
    Itinerary,
    PlanningRequest,
    ValidationIssue,
    ValidationResult,
)


def validate(itinerary: Itinerary, request: PlanningRequest) -> ValidationResult:
    """对生成的行程做全量约束校验。"""
    issues: list[ValidationIssue] = []
    attr_map = {a.id: a for a in request.candidate_attractions}
    scheduled_ids: list[str] = []

    for day in itinerary.days:
        attr_segs = [s for s in day.segments if s.type == "attraction"]
        for seg in attr_segs:
            scheduled_ids.append(seg.attraction_id)

        # H2 不重叠
        sorted_segs = sorted(attr_segs, key=lambda s: s.start_time)
        for i in range(len(sorted_segs) - 1):
            if sorted_segs[i].end_time > sorted_segs[i + 1].start_time:
                issues.append(ValidationIssue(
                    constraint="H2_no_overlap",
                    message=f"时段重叠：{sorted_segs[i].attraction_id} 与 {sorted_segs[i+1].attraction_id}",
                    day_index=day.day_index,
                ))

        # H3 开放时间 + H4 闭馆
        for seg in attr_segs:
            a = attr_map.get(seg.attraction_id)
            if a is None:
                issues.append(ValidationIssue(
                    constraint="unknown_attraction",
                    message=f"未知景点 {seg.attraction_id}",
                    day_index=day.day_index,
                ))
                continue
            window = _get_open_window(a, day.date)
            if window is None:
                issues.append(ValidationIssue(
                    constraint="H4_closed",
                    message=f"{a.name} 在 {day.date} 闭馆",
                    day_index=day.day_index,
                    attraction_id=a.id,
                ))
            else:
                open_t, close_t = window
                if seg.start_time < open_t or seg.end_time > close_t:
                    issues.append(ValidationIssue(
                        constraint="H3_open_time",
                        message=f"{a.name} {seg.start_time}-{seg.end_time} 不在开放 {open_t}-{close_t}",
                        day_index=day.day_index,
                        attraction_id=a.id,
                    ))

        # H7 每日景点数
        if len(attr_segs) > request.constraints.max_attractions_per_day:
            issues.append(ValidationIssue(
                constraint="H7_max_per_day",
                message=f"第{day.day_index}天景点数 {len(attr_segs)} 超上限 {request.constraints.max_attractions_per_day}",
                day_index=day.day_index,
            ))

        # H9 用餐时段不安排景点
        for seg in attr_segs:
            for ms, me_t in request.constraints.meal_windows:
                if seg.start_time < me_t and seg.end_time > ms:
                    issues.append(ValidationIssue(
                        constraint="H9_meal",
                        message=f"{seg.attraction_id} 覆盖用餐时段 {ms}-{me_t}",
                        day_index=day.day_index,
                    ))

    # H1 每景点最多一次
    if len(scheduled_ids) != len(set(scheduled_ids)):
        issues.append(ValidationIssue(
            constraint="H1_max_once", message="有景点被安排多次"
        ))

    # H10 预算
    if itinerary.total_cost_cents > request.budget_cents:
        issues.append(ValidationIssue(
            constraint="H10_budget",
            message=f"花费 {itinerary.total_cost_cents} 超预算 {request.budget_cents}",
        ))

    # H11 不可用景点
    for uid in request.unavailable_attractions:
        if uid in scheduled_ids:
            issues.append(ValidationIssue(
                constraint="H11_unavailable", message=f"不可用景点 {uid} 被安排"
            ))

    # H13 must_see 必安排
    for ms in request.preferences.must_see:
        if ms not in scheduled_ids:
            issues.append(ValidationIssue(
                constraint="H13_must_see", message=f"必去景点 {ms} 未安排"
            ))

    is_valid = len(issues) == 0
    feasibility_score = max(0.0, 100.0 - len(issues) * 10.0)
    return ValidationResult(
        is_valid=is_valid, issues=issues, feasibility_score=feasibility_score
    )
