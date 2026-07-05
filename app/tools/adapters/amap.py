"""高德开放平台适配器：POI 搜索、路线规划、距离矩阵。

文档：https://lbs.amap.com/api/webservice/guide/api/webservice-service
坐标格式统一为 'lng,lat'（经度,纬度）。
"""

from app.core.config import get_settings
from app.core.exceptions import AmapAPIError, ParamError
from app.core.logging import get_logger
from .base import BaseAdapter

logger = get_logger("amap")

# 路线规划端点（v3）
ROUTE_PATHS = {
    "walking": "/direction/walking",
    "driving": "/direction/driving",
    "transit": "/direction/transit/integrated",
}

# 距离测量 type：1=驾车 3=步行 0=骑行
DISTANCE_TYPES = {"driving": "1", "walking": "3", "bicycling": "0"}


class AmapAdapter(BaseAdapter):
    def __init__(self):
        super().__init__("https://restapi.amap.com/v3")
        self.api_key = get_settings().amap_api_key

    async def search_poi(
        self, keywords: str, city: str = "厦门", page: int = 1, page_size: int = 20
    ) -> list[dict]:
        """POI 关键词搜索，返回 POI 列表（name/location/address 等）。"""
        data = await self._get(
            "/place/text",
            {
                "key": self.api_key,
                "keywords": keywords,
                "city": city,
                "offset": page_size,
                "page": page,
                "extensions": "all",
            },
            AmapAPIError,
        )
        self._check_status(data)
        return data.get("pois") or []

    async def get_route(
        self, origin: str, destination: str, mode: str = "walking"
    ) -> dict:
        """路线规划。返回 {distance_m, duration_s, mode}。

        origin/destination: 'lng,lat'
        mode: walking / driving / transit
        """
        if mode not in ROUTE_PATHS:
            raise ParamError(f"不支持的交通方式: {mode}")
        params = {"key": self.api_key, "origin": origin, "destination": destination}
        if mode == "transit":
            params["city"] = "厦门"
        data = await self._get(ROUTE_PATHS[mode], params, AmapAPIError)
        self._check_status(data)
        return self._extract_route(data, mode)

    async def get_distance_matrix(
        self, origins: list[str], destination: str, mode: str = "walking"
    ) -> list[dict]:
        """距离矩阵：多个起点到一个目的地。返回 [{distance_m, duration_s}, ...]。"""
        if mode not in DISTANCE_TYPES:
            raise ParamError(f"距离矩阵不支持交通方式: {mode}")
        data = await self._get(
            "/distance",
            {
                "key": self.api_key,
                "origins": "|".join(origins),
                "destination": destination,
                "type": DISTANCE_TYPES[mode],
            },
            AmapAPIError,
        )
        self._check_status(data)
        return [
            {"distance_m": int(r["distance"]), "duration_s": int(r["duration"])}
            for r in (data.get("results") or [])
        ]

    @staticmethod
    def _check_status(data: dict) -> None:
        if data.get("status") != "1":
            raise AmapAPIError(
                message=f"高德业务错误: {data.get('info', 'unknown')}",
                details={"infocode": data.get("infocode")},
            )

    @staticmethod
    def _extract_route(data: dict, mode: str) -> dict:
        route = data.get("route") or {}
        paths = route.get("paths") or []
        if not paths:
            return {"distance_m": 0, "duration_s": 0, "mode": mode}
        p = paths[0]
        return {
            "distance_m": int(p.get("distance", 0)),
            "duration_s": int(p.get("duration", 0)),
            "mode": mode,
        }
