"""软目标函数：偏好打分 + 同区聚集 + 交通惩罚。

对齐《约束求解引擎设计.md》4.3 节软目标：
  Maximize: w1·偏好 + w2·同区聚集 + w3·节奏 - w4·交通耗时

M2 实现：
- w1 偏好打分：安排 pref_score 高的景点（主目标）
- w2 同区聚集：同区景点同天安排加分（间接减少交通）
- w4 交通惩罚：同天景点对按距离惩罚（鼓励聚集，替代精确 H6）
- w3 节奏：M2 暂不实现（与每日景点数约束 H7 部分重叠）
"""

from ortools.sat.python import cp_model

from app.engine.constraints import ConstraintBuilder
from app.engine.models import PlanningRequest

# w1 偏好, w2 聚集, w3 节奏, w4 交通
DEFAULT_WEIGHTS = (10, 5, 3, 1)


def build_objective(
    model: cp_model.CpModel,
    builder: ConstraintBuilder,
    request: PlanningRequest,
    weights: tuple[int, int, int, int] = DEFAULT_WEIGHTS,
) -> None:
    w1, w2, _w3, w4 = weights
    terms: list[cp_model.LinearExpr] = []

    # w1 偏好打分：安排 pref_score 高的景点
    for a in request.candidate_attractions:
        # pref_score 放大 10 倍转 int 保精度（如 4.7 -> 47）
        terms.append(w1 * int(a.pref_score * 10) * builder.y[a.id])

    # w2 同区聚集 + w4 交通惩罚
    # 对每对景点 (a, a')，若同天安排：同区加分，按距离惩罚
    attrs = request.candidate_attractions
    for i in range(len(attrs)):
        for j in range(i + 1, len(attrs)):
            a, a2 = attrs[i], attrs[j]
            dist = request.distance_matrix.get(a.id, {}).get(a2.id, 0)
            dist_unit = dist // 10  # 每 10 分钟 1 惩罚单位
            same_district = 1 if a.district == a2.district else 0
            coef = w2 * same_district - w4 * dist_unit
            if coef == 0:
                continue
            for d in range(request.num_days):
                both = model.NewBoolVar(f"both_{a.id}_{a2.id}_{d}")
                # both = presence[a,d] AND presence[a',d]
                model.Add(both <= builder.presence[a.id, d])
                model.Add(both <= builder.presence[a2.id, d])
                model.Add(both >= builder.presence[a.id, d] + builder.presence[a2.id, d] - 1)
                terms.append(coef * both)

    model.Maximize(sum(terms))
