"""无解处理：约束放松策略。

求解无解时，逐步放松约束重试。M2 提供策略函数（非 LLM），
M3 Agent 可调 LLM 诊断冲突 + 选择策略。
对齐《约束求解引擎设计.md》5.1 节。
"""

from app.engine.models import PlanningRequest


def relax_budget(request: PlanningRequest, factor: float = 1.1) -> PlanningRequest:
    """放宽预算 10%。"""
    return request.model_copy(update={"budget_cents": int(request.budget_cents * factor)})


def relax_max_per_day(request: PlanningRequest, delta: int = 1) -> PlanningRequest:
    """每日景点数上限 +1。"""
    new_c = request.constraints.model_copy(
        update={"max_attractions_per_day": request.constraints.max_attractions_per_day + delta}
    )
    return request.model_copy(update={"constraints": new_c})


def relax_max_duration(request: PlanningRequest, factor: float = 1.2) -> PlanningRequest:
    """每日游玩时长上限 *1.2。"""
    new_c = request.constraints.model_copy(
        update={"max_daily_duration_min": int(request.constraints.max_daily_duration_min * factor)}
    )
    return request.model_copy(update={"constraints": new_c})


def relax_must_see(request: PlanningRequest, keep_count: int = 1) -> PlanningRequest:
    """保留前 keep_count 个 must_see，其余放松。"""
    if len(request.preferences.must_see) <= keep_count:
        return request
    new_pref = request.preferences.model_copy(
        update={"must_see": request.preferences.must_see[:keep_count]}
    )
    return request.model_copy(update={"preferences": new_pref})


# 放松策略顺序：先放预算（最易接受），再放每日上限，最后放时长
RELAXATION_STRATEGIES = [relax_budget, relax_max_per_day, relax_max_duration]


def auto_relax(request: PlanningRequest, step: int) -> PlanningRequest:
    """应用第 step 步放松（0-based）。step=0 不放松，step>=1 逐步应用前 step 个策略。"""
    relaxed = request
    for i in range(min(step, len(RELAXATION_STRATEGIES))):
        relaxed = RELAXATION_STRATEGIES[i](relaxed)
    return relaxed
