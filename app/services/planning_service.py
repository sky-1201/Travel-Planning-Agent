"""规划服务：编排 LLM 筛选候选 + 高德距离矩阵 + 天气 + 住宿 + 引擎求解。

Planner Agent 调用本服务完成规划。本服务是 Agent 与引擎/适配器的桥梁。
"""

from datetime import date

from langchain_core.messages import SystemMessage
from pydantic import BaseModel, Field

from app.engine import Itinerary, NoSolution, PlanningEngine, PlanningRequest, Preferences, Travelers
from app.engine.models import WeatherInfo
from app.schemas.agent import TravelRequirement
from app.services.attraction_service import AttractionService
from app.services.llm_service import LLMService
from app.tools.adapters.amap import AmapAdapter
from app.tools.adapters.qweather import QweatherAdapter

SELECT_PROMPT = """你是旅行规划助手。根据用户需求，从候选景点中筛选最适合的：
- 覆盖用户偏好风格
- 类别多样化（不要全是同一类）
- 数量约为天数 × 4（给求解器选择空间）
- 回避用户没提的禁忌

给每个选中景点打 pref_score（0-10，越高越推荐）。"""

# 不适合室外的天气关键词
BAD_WEATHER = ["暴雨", "大雨", "雷阵雨", "冰雹", "大风", "雪"]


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
        self,
        requirement: TravelRequirement,
        unavailable_attractions: list[str] | None = None,
        outdoor_forbidden_dates: list | None = None,
    ) -> tuple[Itinerary | NoSolution, list, list, list]:
        """端到端规划：拉景点 → 天气 → 住宿 → LLM 筛选 → 高德矩阵 → 引擎求解。

        重排时传入 unavailable_attractions / outdoor_forbidden_dates 注入约束。
        返回 (result, candidates, weather_list, accommodations)。
        """
        city = requirement.destination or "厦门"
        all_attractions = await self.attraction_svc.list_by_city(city)
        if not all_attractions:
            return NoSolution(reason=f"未找到{city}的景点数据"), [], [], []

        # 天气（影响引擎 H12 禁室外）
        weather_list, weather_outdoor_forbidden = await self._get_weather(requirement)
        # 合并天气 + 事件注入的 outdoor_forbidden
        outdoor_forbidden = list(set(weather_outdoor_forbidden + (outdoor_forbidden_dates or [])))
        # 住宿（配套，给 Explainer 推荐）
        accommodations = await self._get_accommodations(city)
        # LLM 筛选 + 打分
        candidates = await self._select_candidates(all_attractions, requirement)
        if not candidates:
            return NoSolution(reason="LLM 未筛出候选景点"), [], weather_list, accommodations
        # 高德距离矩阵
        dm = await self._get_distance_matrix(candidates)
        # 组装请求
        request = self._build_request(requirement, candidates, dm, weather_list, outdoor_forbidden)
        request.unavailable_attractions = unavailable_attractions or []
        # 引擎求解
        result = self.engine.plan(request)
        return result, candidates, weather_list, accommodations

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
        """高德距离矩阵：候选间驾车耗时（分钟）。"""
        if len(candidates) < 2:
            return {}
        # Redis 缓存（key=候选 id 排序，TTL 1 天）
        from app.core.cache import Cache

        cache = Cache()
        ids_sorted = sorted([a.id for a in candidates])
        cache_key = f"dm:{':'.join(ids_sorted)}"
        cached = await cache.get(cache_key)
        if cached:
            return cached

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
                    for o in others:
                        dm[o.id][dest.id] = 30
                        dm[dest.id][o.id] = 30
        await cache.set(cache_key, dm, ttl=86400)  # 缓存 1 天
        return dm

    async def _get_weather(self, requirement: TravelRequirement) -> tuple[list, list]:
        """查和风天气，返回 (weather_list, outdoor_forbidden_dates)。

        weather_list: [{date, text, temp_max, temp_min, is_outdoor_friendly}]
        outdoor_forbidden_dates: [date] 极端天气日期（引擎 H12 用）
        """
        city = requirement.destination or "厦门"
        if not requirement.start_date or not requirement.end_date:
            return [], []
        try:
            async with QweatherAdapter() as qw:
                loc_id = await qw.get_location_id(city)
                if not loc_id:
                    return [], []
                daily = await qw.get_weather_30d(loc_id)
        except Exception:
            return [], []

        weather_list = []
        outdoor_forbidden = []
        try:
            start = date.fromisoformat(requirement.start_date)
            end = date.fromisoformat(requirement.end_date)
        except ValueError:
            return [], []

        for d in daily:
            try:
                d_date = date.fromisoformat(d["fxDate"])
            except (KeyError, ValueError):
                continue
            if not (start <= d_date <= end):
                continue
            text = d.get("textDay", "")
            is_outdoor_friendly = not any(w in text for w in BAD_WEATHER)
            weather_list.append({
                "date": d["fxDate"],
                "text": text,
                "temp_max": int(d.get("tempMax", 0)),
                "temp_min": int(d.get("tempMin", 0)),
                "is_outdoor_friendly": is_outdoor_friendly,
            })
            if not is_outdoor_friendly:
                outdoor_forbidden.append(d_date)
        return weather_list, outdoor_forbidden

    async def _get_accommodations(self, city: str) -> list:
        """高德 POI 搜住宿，返回 top 5。"""
        try:
            async with AmapAdapter() as amap:
                pois = await amap.search_poi("酒店", city, page_size=10)
        except Exception:
            return []
        return [
            {
                "name": p.get("name"),
                "address": p.get("address"),
                "rating": p.get("rating"),
            }
            for p in pois[:5]
            if p.get("name")
        ]

    def _build_request(
        self,
        requirement: TravelRequirement,
        candidates,
        dm,
        weather_list: list,
        outdoor_forbidden: list,
    ) -> PlanningRequest:
        must_see_ids = self._match_must_see(candidates, requirement.must_see)
        weather = None
        if weather_list:
            weather = {}
            for w in weather_list:
                w_date = date.fromisoformat(w["date"])
                weather[w_date] = WeatherInfo(
                    date=w_date,
                    text=w["text"],
                    temp_max=w["temp_max"],
                    temp_min=w["temp_min"],
                    is_outdoor_friendly=w["is_outdoor_friendly"],
                )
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
            weather=weather,
            outdoor_forbidden_dates=outdoor_forbidden,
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
