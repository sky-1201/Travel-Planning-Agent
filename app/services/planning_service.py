"""规划服务：编排 LLM 筛选候选 + 高德距离矩阵 + 引擎求解。

Planner Agent 调用本服务完成规划。本服务是 Agent 与引擎/适配器的桥梁。
"""

from datetime import date

from langchain_core.messages import SystemMessage
from pydantic import BaseModel, Field

from app.engine import Itinerary, NoSolution, PlanningEngine, PlanningRequest, Preferences, Travelers
from app.schemas.agent import TravelRequirement
from app.services.attraction_service import AttractionService
from app.services.llm_service import LLMService
from app.tools.adapters.amap import AmapAdapter

SELECT_PROMPT = """你是旅行规划助手。根据用户需求，从候选景点中筛选最适合的：
- 覆盖用户偏好风格
- 类别多样化（不要全是同一类）
- 数量约为天数 × 4（给求解器选择空间）
- 回避用户没提的禁忌

给每个选中景点打 pref_score（0-10，越高越推荐）。"""


class CandidateItem(BaseModel):
    attraction_id: str = Field(description="景点 id（如 XM-001）")
    pref_score: float = Field(description="偏好打分 0-10")


class CandidateSelection(BaseModel):
    candidates: list[CandidateItem]


class PlanningService:
    """规划编排服务。"""

    def __init__(self, attraction_svc: AttractionService):
        self.attraction_svc = attraction_svc
        self.engine = PlanningEngine()
        self.llm = LLMService(temperature=0.3)

    async def plan(
        self, requirement: TravelRequirement
    ) -> tuple[Itinerary | NoSolution, list]:
        """端到端规划：拉景点 → LLM 筛选 → 高德矩阵 → 引擎求解。"""
        # 1. 拉景点
        city = requirement.destination or "厦门"
        all_attractions = await self.attraction_svc.list_by_city(city)
        if not all_attractions:
            return NoSolution(reason=f"未找到{city}的景点数据"), []

        # 2. LLM 筛选 + 打分
        candidates = await self._select_candidates(all_attractions, requirement)
        if not candidates:
            return NoSolution(reason="LLM 未筛出候选景点"), []

        # 3. 高德距离矩阵
        dm = await self._get_distance_matrix(candidates)

        # 4. 组装请求
        request = self._build_request(requirement, candidates, dm)

        # 5. 引擎求解
        result = self.engine.plan(request)
        return result, candidates

    async def _select_candidates(self, all_attractions, requirement: TravelRequirement):
        summary = [
            {
                "id": a.id,
                "name": a.name,
                "category": a.category,
                "tags": a.tags,
                "rating": a.rating,
                "duration_min": a.recommended_duration_min,
                "ticket_yuan": a.ticket_price_cents / 100,
                "indoor_outdoor": a.indoor_outdoor,
            }
            for a in all_attractions
        ]
        num_days = 3
        if requirement.start_date and requirement.end_date:
            try:
                num_days = (
                    date.fromisoformat(requirement.end_date)
                    - date.fromisoformat(requirement.start_date)
                ).days + 1
            except ValueError:
                num_days = 3
        target = max(6, num_days * 4)

        prompt = (
            SELECT_PROMPT
            + f"\n\n用户需求：{requirement.model_dump_json()}"
            + f"\n候选景点：{summary}"
            + f"\n请选约 {target} 个，返回 candidates 列表。"
        )
        result = await self.llm.invoke_structured(
            [SystemMessage(content=prompt)], CandidateSelection
        )
        score_map = {c.attraction_id: c.pref_score for c in result.candidates}
        selected = [a for a in all_attractions if a.id in score_map]
        for a in selected:
            a.pref_score = score_map[a.id]
        return selected

    async def _get_distance_matrix(self, candidates) -> dict:
        """高德距离矩阵：候选间驾车耗时（分钟）。

        对每个景点作 destination，查其他作 origins。N 个候选 = N 次调用。
        M3 候选少可接受，M6 加 Redis 缓存。
        """
        if len(candidates) < 2:
            return {}
        ids = [a.id for a in candidates]
        dm = {a: {} for a in ids}
        async with AmapAdapter() as amap:
            for dest in candidates:
                dest_coord = f"{dest.longitude},{dest.latitude}"
                others = [a for a in candidates if a.id != dest.id]
                origins = [f"{a.longitude},{a.latitude}" for a in others]
                if not origins:
                    continue
                try:
                    results = await amap.get_distance_matrix(origins, dest_coord, "driving")
                    for o, r in zip(others, results):
                        minutes = r["duration_s"] // 60
                        dm[o.id][dest.id] = minutes
                        dm[dest.id][o.id] = minutes
                except Exception:
                    # 高德失败降级：用 30 分钟兜底
                    for o in others:
                        dm[o.id][dest.id] = 30
                        dm[dest.id][o.id] = 30
        return dm

    def _build_request(
        self, requirement: TravelRequirement, candidates, dm
    ) -> PlanningRequest:
        must_see_ids = self._match_must_see(candidates, requirement.must_see)
        return PlanningRequest(
            destination=requirement.destination,
            start_date=date.fromisoformat(requirement.start_date),
            end_date=date.fromisoformat(requirement.end_date),
            travelers=Travelers(
                adults=requirement.adults,
                children=requirement.children,
                seniors=requirement.seniors,
            ),
            budget_cents=requirement.budget_yuan * 100,
            preferences=Preferences(
                style=requirement.style,
                pace=requirement.pace,
                must_see=must_see_ids,
            ),
            candidate_attractions=candidates,
            distance_matrix=dm,
        )

    @staticmethod
    def _match_must_see(candidates, must_see_names: list[str]) -> list[str]:
        """must_see 是景点名称，匹配到候选 id。"""
        ids = []
        for name in must_see_names:
            for a in candidates:
                if name in a.name or a.name in name:
                    ids.append(a.id)
                    break
        return ids
